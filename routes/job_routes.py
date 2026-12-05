from flask import Blueprint, render_template, request, flash, redirect, url_for, jsonify
from flask_login import login_required, current_user
from services.job_service import JobService
from database.models import SavedJob, JobApplication

job_bp = Blueprint('jobs', __name__, url_prefix='/jobs')

@job_bp.route('/')
def index():
    category = request.args.get('category', 'all')
    query = request.args.get('q', '')
    location = request.args.get('location', 'all')
    page = request.args.get('page', 1, type=int)

    pagination = JobService.get_all_jobs(category=category, query=query, page=page, per_page=10, location=location)
    categories = JobService.get_categories()
    locations = JobService.get_locations()

    user_saved_job_ids = []
    if current_user.is_authenticated:
        user_saved_job_ids = [sj.job_id for sj in SavedJob.query.filter_by(user_id=current_user.id).all()]

    return render_template(
        'jobs/jobs.html',
        pagination=pagination,
        categories=categories,
        locations=locations,
        selected_category=category,
        selected_location=location,
        search_query=query,
        user_saved_job_ids=user_saved_job_ids
    )


@job_bp.route('/<int:job_id>')
def details(job_id):
    job = JobService.get_job_by_id(job_id)
    if not job:
        flash('Job posting not found.', 'warning')
        return redirect(url_for('jobs.index'))

    is_saved = False
    has_applied = False
    if current_user.is_authenticated:
        is_saved = SavedJob.query.filter_by(user_id=current_user.id, job_id=job.id).first() is not None
        has_applied = JobApplication.query.filter_by(user_id=current_user.id, job_id=job.id).first() is not None

    return render_template(
        'jobs/job_details.html',
        job=job,
        is_saved=is_saved,
        has_applied=has_applied
    )


@job_bp.route('/<int:job_id>/apply', methods=['POST'])
@login_required
def apply(job_id):
    cover_note = request.form.get('cover_note', '')
    success, msg = JobService.apply_for_job(current_user.id, job_id, cover_note)

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'success': success, 'message': msg})

    flash(msg, 'success' if success else 'info')
    return redirect(url_for('jobs.details', job_id=job_id))


@job_bp.route('/refresh', methods=['POST'])
@login_required
def refresh():
    """Pulls newly posted jobs from external APIs and retrains recommendations."""
    from services.job_ingest_service import fetch_and_store
    from services.recommendation_service import RecommendationService
    source = request.form.get('source', 'all')
    try:
        limit = max(1, min(int(request.form.get('limit', 30)), 100))
    except (ValueError, TypeError):
        limit = 30
    summary = fetch_and_store(source=source, limit=limit)
    if summary['added'] > 0:
        RecommendationService.train_and_save_model()
        flash(f"Added {summary['added']} new jobs from {', '.join(summary['sources']) or 'APIs'}. Recommendations refreshed.", 'success')
    elif summary.get('errors'):
        flash('Job refresh had issues: ' + '; '.join(summary['errors'][:2]), 'warning')
    else:
        flash(f"No new jobs found (checked {summary.get('fetched', 0)}, skipped {summary.get('skipped', 0)} duplicates).", 'info')
    return redirect(request.referrer or url_for('jobs.index'))


@job_bp.route('/post', methods=['GET', 'POST'])
@login_required
def post_job():
    """Recruiter post-job form — publishes immediately and refreshes recommendations."""
    if request.method == 'POST':
        data = {
            'job_title': request.form.get('job_title', ''),
            'company_name': request.form.get('company_name', ''),
            'category': request.form.get('category', 'General'),
            'location': request.form.get('location', 'Remote'),
            'salary_range': request.form.get('salary_range', 'Competitive'),
            'job_url': request.form.get('job_url', ''),
            'job_description': request.form.get('job_description', ''),
            'skills': request.form.get('skills', ''),
        }
        if not data['job_title'] or not data['job_description']:
            flash('Title and description are required.', 'warning')
            return render_template('jobs/post_job.html', data=data)
        job = JobService.create_job(data, external_prefix=f'user-{current_user.id}')
        from services.recommendation_service import RecommendationService
        try:
            RecommendationService.train_and_save_model()
        except Exception:
            pass
        flash('Job published successfully.', 'success')
        return redirect(url_for('jobs.details', job_id=job.id))
    return render_template('jobs/post_job.html', data={})


@job_bp.route('/<int:job_id>/cover-letter', methods=['GET', 'POST'])
@login_required
def cover_letter(job_id):
    """AI cover-letter generator (Gemini when configured, template fallback)."""
    from services.profile_service import ProfileService
    from services.career_service import generate_cover_letter, COVER_TONES
    job = JobService.get_job_by_id(job_id)
    if not job:
        flash('Job not found.', 'warning')
        return redirect(url_for('jobs.index'))
    profile = ProfileService.get_or_create_profile(current_user.id)
    note = request.form.get('cover_note', '') if request.method == 'POST' else ''
    tone = request.form.get('tone', 'professional') if request.method == 'POST' else 'professional'
    letter, source = generate_cover_letter(profile, job, cover_note=note, tone=tone)
    return render_template(
        'jobs/cover_letter.html',
        job=job, letter=letter, note=note, tone=tone,
        tones=list(COVER_TONES.keys()), ai_source=source,
    )


@job_bp.route('/<int:job_id>/interview')
@login_required
def interview(job_id):
    """Interview prep kit for a role: general + skill-specific Q&A."""
    from services.profile_service import ProfileService
    from services.career_service import interview_kit, fit_badges
    job = JobService.get_job_by_id(job_id)
    if not job:
        flash('Job not found.', 'warning')
        return redirect(url_for('jobs.index'))
    profile = ProfileService.get_or_create_profile(current_user.id)
    general, skill_qa, source = interview_kit(job)
    badges = fit_badges(profile, job)
    return render_template('jobs/interview.html', job=job, general=general, skill_qa=skill_qa, badges=badges, ai_source=source)


@job_bp.route('/<int:job_id>/interview-feedback', methods=['POST'])
@login_required
def interview_feedback(job_id):
    """AJAX endpoint for AI Mock Interview answer evaluation."""
    from services.profile_service import ProfileService
    from services.career_service import evaluate_interview_answer
    job = JobService.get_job_by_id(job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    payload = request.get_json(silent=True) or request.form
    question = (payload.get('question') or '').strip()
    answer = (payload.get('answer') or '').strip()
    profile = ProfileService.get_or_create_profile(current_user.id)
    result = evaluate_interview_answer(job, question, answer, profile=profile)
    return jsonify(result)


@job_bp.route('/<int:job_id>/feedback', methods=['POST'])
@login_required
def feedback(job_id):
    """Like/dislike a job — tunes future ranking (feedback loop)."""
    from database.models import JobFeedback
    from database.db import db
    rating = 1 if request.form.get('rating', 'like') == 'like' else -1
    existing = JobFeedback.query.filter_by(user_id=current_user.id, job_id=job_id).first()
    if existing:
        existing.rating = rating
    else:
        db.session.add(JobFeedback(user_id=current_user.id, job_id=job_id, rating=rating))
    db.session.commit()
    flash('Thanks — your matches will adapt to this feedback.', 'success')
    return redirect(request.referrer or url_for('recommendations.index'))
