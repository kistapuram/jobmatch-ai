from flask import Blueprint, render_template, jsonify, request, flash, redirect, url_for
from flask_login import login_required, current_user
from database.models import SavedJob
from services.job_service import JobService

saved_job_bp = Blueprint('saved_jobs', __name__, url_prefix='/saved-jobs')

@saved_job_bp.route('/')
@login_required
def index():
    saved_entries = SavedJob.query.filter_by(user_id=current_user.id).order_by(SavedJob.saved_at.desc()).all()
    saved_jobs = [entry.job for entry in saved_entries]
    return render_template('jobs/saved_jobs.html', saved_jobs=saved_jobs)


@saved_job_bp.route('/toggle/<int:job_id>', methods=['POST'])
@login_required
def toggle(job_id):
    is_saved, msg = JobService.toggle_save_job(current_user.id, job_id)
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
        return jsonify({'saved': is_saved, 'message': msg})
        
    flash(msg, 'success' if is_saved else 'info')
    return redirect(request.referrer or url_for('jobs.index'))
