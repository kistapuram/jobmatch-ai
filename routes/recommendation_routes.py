from flask import Blueprint, render_template, request, flash, redirect, url_for, jsonify
from flask_login import login_required, current_user
from services.profile_service import ProfileService
from services.recommendation_service import RecommendationService
from services.learning_service import build_skill_gap_plan, missing_frequency, get_learning_resources
from database.models import SavedJob
from services.job_service import JobService

recommendation_bp = Blueprint('recommendations', __name__, url_prefix='/recommendations')

@recommendation_bp.route('/')
@login_required
def index():
    profile = ProfileService.get_or_create_profile(current_user.id)
    
    if not profile.skills_raw and not profile.parsed_resume_text:
        flash('Please complete your profile skills or upload a resume to get AI-powered recommendations!', 'info')

    recommendations = RecommendationService.get_recommendations_for_user(profile, top_n=20)
    missing_skill_summary = RecommendationService.get_missing_skill_summary(recommendations)
    freq = missing_frequency(recommendations)
    skill_gap_plan = build_skill_gap_plan(freq, user_skills=profile.get_skills_list(), limit=6)
    user_saved_job_ids = [sj.job_id for sj in SavedJob.query.filter_by(user_id=current_user.id).all()]

    return render_template(
        'recommendations/recommendations.html',
        recommendations=recommendations,
        user_saved_job_ids=user_saved_job_ids,
        profile=profile,
        missing_skill_summary=missing_skill_summary,
        skill_gap_plan=skill_gap_plan,
    )


@recommendation_bp.route('/skill-gap')
@login_required
def skill_gap():
    """Dedicated Skill-Gap page: ranked missing skills + learning resources."""
    profile = ProfileService.get_or_create_profile(current_user.id)
    recommendations = RecommendationService.get_recommendations_for_user(profile, top_n=20)
    freq = missing_frequency(recommendations)
    skill_gap_plan = build_skill_gap_plan(freq, user_skills=profile.get_skills_list(), limit=12)
    return render_template(
        'recommendations/skill_gap.html',
        profile=profile,
        skill_gap_plan=skill_gap_plan,
        total_roles=len(recommendations),
    )


@recommendation_bp.route('/alerts')
@login_required
def alerts():
    """Job alerts: freshest high-match roles (posted <30 days, top scores)."""
    from datetime import datetime, timedelta
    profile = ProfileService.get_or_create_profile(current_user.id)
    recs = RecommendationService.get_recommendations_for_user(profile, top_n=50)
    cutoff = datetime.utcnow() - timedelta(days=30)
    fresh = [r for r in recs if r['job'].posted_date and r['job'].posted_date >= cutoff]
    fresh = sorted(fresh, key=lambda r: (r['score'], r.get('raw_score', 0)), reverse=True)[:12]
    return render_template('recommendations/alerts.html', alerts=fresh, total=len(fresh))


@recommendation_bp.route('/details/<int:job_id>')
@login_required
def recommendation_details(job_id):
    profile = ProfileService.get_or_create_profile(current_user.id)
    job = JobService.get_job_by_id(job_id)

    if not job:
        flash('Job not found.', 'warning')
        return redirect(url_for('recommendations.index'))

    # Calculate exact match for this single job
    match_info = RecommendationService.score_single_job(profile, job)

    is_saved = SavedJob.query.filter_by(user_id=current_user.id, job_id=job.id).first() is not None

    missing_resources = [get_learning_resources(s) for s in match_info.get('missing_skills', [])[:8]]

    return render_template(
        'recommendations/recommendation_details.html',
        job=job,
        match=match_info,
        is_saved=is_saved,
        missing_resources=missing_resources,
    )


@recommendation_bp.route('/details/<int:job_id>/ai-coach', methods=['POST'])
@login_required
def ai_coach(job_id):
    """AJAX endpoint returning personalized Gemini AI Career Coaching for a match."""
    from services.career_service import generate_match_coach
    profile = ProfileService.get_or_create_profile(current_user.id)
    job = JobService.get_job_by_id(job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    match_info = RecommendationService.score_single_job(profile, job)
    coaching = generate_match_coach(profile, job, match_info)
    return jsonify(coaching)
