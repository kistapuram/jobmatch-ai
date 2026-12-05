from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import login_required, current_user
from database.models import JobApplication, Job
from database.db import db

tracker_bp = Blueprint('tracker', __name__, url_prefix='/tracker')

STATUSES = ['Applied', 'Reviewing', 'Interview', 'Offer', 'Rejected']


@tracker_bp.route('/')
@login_required
def index():
    apps = JobApplication.query.filter_by(user_id=current_user.id).order_by(JobApplication.applied_at.desc()).all()
    # attach job objects
    job_ids = [a.job_id for a in apps]
    jobs = {j.id: j for j in Job.query.filter(Job.id.in_(job_ids)).all()} if job_ids else {}
    board = {s: [] for s in STATUSES}
    for a in apps:
        board.get(a.status, board['Applied']).append(a)
    return render_template('tracker/board.html', board=board, statuses=STATUSES, jobs=jobs, total=len(apps))


@tracker_bp.route('/update/<int:app_id>', methods=['POST'])
@login_required
def update(app_id):
    app_row = JobApplication.query.filter_by(id=app_id, user_id=current_user.id).first_or_404()
    status = request.form.get('status', 'Applied')
    if status not in STATUSES:
        flash('Invalid status.', 'warning')
    else:
        app_row.status = status
        db.session.commit()
        flash(f'Moved to {status}.', 'success')
    return redirect(url_for('tracker.index'))
