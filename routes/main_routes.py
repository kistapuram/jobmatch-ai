from flask import Blueprint, render_template, jsonify
from sqlalchemy import func
from database.db import db
from database.models import Job

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def index():
    job_count = Job.query.filter_by(is_active=True).count()
    rows = (db.session.query(Job.category, func.count(Job.id))
            .filter(Job.is_active.is_(True))
            .group_by(Job.category)
            .order_by(func.count(Job.id).desc())
            .limit(4).all())
    categories = [
        {'value': value, 'count': count,
         'label': value if len(value) <= 3 else value.replace('-', ' ').title()}
        for value, count in rows if value
    ]
    return render_template('public/home.html', job_count=job_count, categories=categories)


@main_bp.route('/about')
def about():
    return render_template('public/about.html')


@main_bp.route('/health')
def health():
    """Health check endpoint for uptime monitors."""
    from services import gemini_service
    try:
        jobs = Job.query.filter_by(is_active=True).count()
        db_ok = True
    except Exception:
        jobs = 0
        db_ok = False
    return jsonify({
        'status': 'ok' if db_ok else 'degraded',
        'database': 'connected' if db_ok else 'error',
        'active_jobs': jobs,
        'ai_enabled': gemini_service.is_enabled(),
    }), (200 if db_ok else 503)


@main_bp.route('/u/<username>')
def public_profile(username):
    """Shareable public profile link — shows headline, skills, top matches count."""
    from database.models import User
    from services.profile_service import ProfileService
    user = User.query.filter_by(username=username).first_or_404()
    profile = ProfileService.get_or_create_profile(user.id)
    return render_template('public/profile_share.html', profile=profile, user=user)
