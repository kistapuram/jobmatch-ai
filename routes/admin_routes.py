from functools import wraps
from flask import Blueprint, render_template, request, flash, redirect, url_for, abort
from flask_login import login_required, current_user
from database.models import User, Job
from database.db import db

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not getattr(current_user, 'is_admin', False):
            abort(403)
        return view(*args, **kwargs)
    return wrapper


@admin_bp.route('/')
@admin_required
def index():
    total_jobs = Job.query.count()
    active_jobs = Job.query.filter_by(is_active=True).count()
    total_users = User.query.count()
    external_jobs = Job.query.filter(
        Job.external_job_id.like('remotive-%')
        | Job.external_job_id.like('arbeitnow-%')
        | Job.external_job_id.like('themuse-%')
        | Job.external_job_id.like('greenhouse-%')
        | Job.external_job_id.like('lever-%')
    ).count()
    recent = Job.query.order_by(Job.id.desc()).limit(15).all()
    return render_template(
        'admin/dashboard.html',
        total_jobs=total_jobs, active_jobs=active_jobs,
        total_users=total_users, external_jobs=external_jobs, recent=recent,
    )


@admin_bp.route('/jobs/<int:job_id>/toggle', methods=['POST'])
@admin_required
def toggle_job(job_id):
    job = Job.query.get_or_404(job_id)
    job.is_active = not job.is_active
    db.session.commit()
    from services.recommendation_service import RecommendationService
    try:
        RecommendationService.train_and_save_model()
    except Exception:
        pass
    flash(f"Job {'activated' if job.is_active else 'deactivated'}.", 'success')
    return redirect(url_for('admin.index'))
