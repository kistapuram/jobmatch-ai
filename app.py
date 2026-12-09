import os

# One maths thread keeps memory use low on small machines and free hosting tiers.
# Must be set before numpy / scikit-learn are imported.
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')

import csv
from datetime import datetime, timedelta
from flask import Flask, render_template
from flask_login import LoginManager
from config import Config
from database.db import db
from database.models import User, UserProfile, Job, SavedJob, JobApplication
from routes import (
    main_bp, auth_bp, dashboard_bp, job_bp,
    recommendation_bp, profile_bp, saved_job_bp,
    admin_bp, tracker_bp
)
from services.recommendation_service import RecommendationService
from utils import display
from utils.text_utils import clean_mojibake, extract_skills


DEMO_RESUME_TEXT = """ALEX RIVERA
San Francisco, CA | alex.rivera@example.com | +1 (415) 555-0194 | linkedin.com/in/alexrivera | github.com/alexrivera

SUMMARY
Full-Stack Software & AI Engineer with 4+ years of experience building scalable Python/Flask APIs, React dashboards, and production machine learning pipelines on AWS and Docker.

EXPERIENCE
Senior Software Engineer — CloudPulse Solutions (2023 – Present)
• Architected a scalable job matching microservice serving 45k monthly users with 99.9% uptime.
• Reduced API p95 latency by 42% through query indexing and containerized CI/CD deployments.
• Built interactive analytics dashboards tracking conversion funnels across 12 enterprise clients.

Software Engineer — DataFlow Systems (2021 – 2023)
• Developed automated ETL pipelines processing 2M+ daily cloud events.
• Automated regression testing and release workflows, cutting deployment cycles by 60%.

PROJECTS
Enterprise Analytics Platform — End-to-end cloud workflow and scoring platform with automated diagnostics.

EDUCATION
B.S. in Computer Science, University of California

SKILLS
Python, Flask, SQL, PostgreSQL, React, TypeScript, Machine Learning, Scikit-Learn, Pandas, REST API, Docker, AWS, CI/CD, Git
"""


def seed_jobs(app):
    """Populate the initial job data once, without duplicating existing jobs."""
    csv_path = os.path.join(app.config['BASE_DIR'], 'data', 'raw', 'all_job_post.csv')
    if not os.path.exists(csv_path):
        print(f"Job dataset not found: {csv_path}")
        return 0

    count = 0
    # One query for the ids already stored, instead of one lookup per CSV row:
    # on a hosted database each lookup is a network round trip.
    existing_ids = {row[0] for row in db.session.query(Job.external_job_id).all()}
    with open(csv_path, 'r', encoding='utf-8', errors='ignore') as f:
        reader = csv.DictReader(f)
        for row in reader:
            ext_id = row.get('job_id')
            if ext_id and ext_id in existing_ids:
                continue

            title = clean_mojibake((row.get('job_title') or 'Software Specialist').strip())
            category = clean_mojibake((row.get('category') or 'General').strip() or 'General')
            desc = clean_mojibake((row.get('job_description') or '').strip())
            skill_raw = (row.get('job_skill_set') or '[]').strip()
            if skill_raw in ('', '[]'):
                extracted = extract_skills(f"{title} {desc}")
                if extracted:
                    import json
                    skill_raw = json.dumps(extracted[:10])

            db.session.add(Job(
                external_job_id=ext_id,
                category=category,
                job_title=title,
                job_description=desc,
                job_skill_set=skill_raw,
            ))
            if ext_id:
                existing_ids.add(ext_id)
            count += 1
            if count % 100 == 0:
                db.session.commit()
            if count >= 500:
                break
    db.session.commit()
    print(f"Seeded {count} jobs.")
    return count


def seed_demo_account(app):
    """Ensure a ready-to-explore demo candidate account exists for recruiters/visitors."""
    demo = User.query.filter_by(username='demo_candidate').first()
    if not demo:
        demo = User(username='demo_candidate', email='demo@jobmatch.ai')
        demo.set_password('DemoPass2026!')
        db.session.add(demo)
        db.session.flush()

        profile = UserProfile(
            user_id=demo.id,
            full_name='Alex Rivera',
            title='Full-Stack & AI Engineer',
            bio=(
                'Software & AI Engineer with 4+ years building Python/Flask microservices, '
                'machine learning recommendation systems, and cloud-native web apps.'
            ),
            location='San Francisco, CA / Remote',
            experience_years=4,
            education='B.S. in Computer Science',
            resume_filename='Alex_Rivera_Resume.pdf',
            parsed_resume_text=DEMO_RESUME_TEXT,
        )
        profile.set_skills_list(extract_skills(DEMO_RESUME_TEXT))
        db.session.add(profile)
        db.session.flush()

        sample_jobs = Job.query.filter_by(is_active=True).limit(5).all()
        for j in sample_jobs[:2]:
            db.session.add(SavedJob(user_id=demo.id, job_id=j.id))

        stages = ['Applied', 'Interview', 'Offer']
        for idx, j in enumerate(sample_jobs[2:5]):
            db.session.add(JobApplication(
                user_id=demo.id,
                job_id=j.id,
                status=stages[idx % len(stages)],
                cover_note='Excited to contribute Python, Flask, and ML expertise.',
                applied_at=datetime.utcnow() - timedelta(days=idx * 3),
            ))
        db.session.commit()
    return demo


def _bootstrap_runtime_state(app):
    """Idempotently initialize DB, seed jobs/demo account, and ensure ML model is ready."""
    try:
        with app.app_context():
            db.create_all()
            if Job.query.count() == 0:
                seed_jobs(app)
            seed_demo_account(app)
            if not RecommendationService.load_model():
                RecommendationService.train_and_save_model()
    except Exception as exc:
        print(f"Startup bootstrap notice: {exc}")


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.config['BASE_DIR'] = os.path.abspath(os.path.dirname(__file__))

    # Initialize extensions
    db.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'warning'
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.context_processor
    def inject_ai_status():
        from services import gemini_service
        return {'gemini_enabled': gemini_service.is_enabled()}

    display.register(app)

    # Register Blueprints
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(job_bp)
    app.register_blueprint(recommendation_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(saved_job_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(tracker_bp)

    # Error handlers
    @app.errorhandler(404)
    def not_found_error(error):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return render_template('errors/500.html'), 500

    # CLI commands
    @app.cli.command('init-db')
    def init_db_command():
        """Creates database tables and populates initial jobs from data/raw/all_job_post.csv."""
        with app.app_context():
            db.create_all()
            print("Database tables initialized.")
            seed_jobs(app)
            seed_demo_account(app)

    @app.cli.command('train-model')
    def train_model_command():
        """Pre-computes and saves TF-IDF model artifacts."""
        with app.app_context():
            RecommendationService.train_and_save_model()

    @app.cli.command('fetch-jobs')
    def fetch_jobs_command():
        """Fetches newly posted jobs from free external APIs and retrains the model."""
        import click
        source = click.prompt('Source (all/hyderabad/india/remotive/arbeitnow)', default='all')
        limit = click.prompt('Jobs per source', default=50, type=int)
        with app.app_context():
            from services.job_ingest_service import fetch_and_store
            summary = fetch_and_store(source=source, limit=limit)
            print(f"Fetched {summary.get('fetched', 0)}, added {summary['added']}, skipped {summary['skipped']}.")
            for err in summary.get('errors', []):
                print(f"WARNING: {err}")
            if summary['added'] > 0:
                RecommendationService.train_and_save_model()
                print("Model retrained on fresh jobs.")

    @app.cli.command('check-gemini')
    def check_gemini_command():
        """Verifies GEMINI_API_KEY and lists the models it can use."""
        from services import gemini_service
        if not gemini_service.get_api_key():
            print("No GEMINI_API_KEY found. Add it to .env — the app still works without it.")
            return
        models = gemini_service.list_models()
        if not models:
            print("Key found, but no models came back. Check the key is valid and billing/quota is active.")
            return
        print(f"Key works. {len(models)} usable models, e.g.: {', '.join(models[:8])}")
        sample = gemini_service.generate("Reply with exactly: OK", max_tokens=20)
        print(f"Test generation: {sample!r}")

    @app.cli.command('make-admin')
    def make_admin_command():
        """Grants admin rights to a user: flask make-admin (prompts for email)."""
        import click
        email = click.prompt('User email').strip().lower()
        with app.app_context():
            user = User.query.filter_by(email=email).first()
            if not user:
                print(f"No user found with email {email}.")
                return
            user.is_admin = True
            db.session.commit()
            print(f"{email} is now an admin.")

    if not app.config.get('TESTING') and os.environ.get('SKIP_AUTO_BOOTSTRAP') != '1':
        _bootstrap_runtime_state(app)

    return app


app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    print(f"Starting JobMatch AI server on http://127.0.0.1:{port}")
    app.run(host='0.0.0.0', port=port, debug=True, use_reloader=False)
