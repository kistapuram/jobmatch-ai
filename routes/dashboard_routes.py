from flask import Blueprint, render_template
from flask_login import login_required, current_user
from services.profile_service import ProfileService
from services.resume_analysis_service import analyze_profile_resume
from services.recommendation_service import RecommendationService
from database.models import SavedJob, JobApplication

dashboard_bp = Blueprint('dashboard', __name__, url_prefix='/dashboard')

@dashboard_bp.route('/')
@login_required
def index():
    profile = ProfileService.get_or_create_profile(current_user.id)
    completion_score = ProfileService.calculate_profile_completion(profile)
    resume_analysis = analyze_profile_resume(profile)
    
    recommendations = RecommendationService.get_recommendations_for_user(profile, top_n=5)
    saved_count = SavedJob.query.filter_by(user_id=current_user.id).count()
    applied_count = JobApplication.query.filter_by(user_id=current_user.id).count()
    
    user_saved_job_ids = [sj.job_id for sj in SavedJob.query.filter_by(user_id=current_user.id).all()]

    return render_template(
        'dashboard/dashboard.html',
        profile=profile,
        completion_score=completion_score,
        resume_analysis=resume_analysis,
        recommendations=recommendations,
        saved_count=saved_count,
        applied_count=applied_count,
        user_saved_job_ids=user_saved_job_ids
    )
