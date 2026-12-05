from flask import Blueprint, render_template, request, flash, redirect, url_for, jsonify
from flask_login import login_required, current_user
from services.profile_service import ProfileService
from services.resume_service import ResumeService
from services.resume_analysis_service import analyze_profile_resume, rewrite_bullets, generate_professional_bio
from services.recommendation_service import RecommendationService
from services.job_service import JobService

profile_bp = Blueprint('profile', __name__, url_prefix='/profile')

@profile_bp.route('/')
@login_required
def index():
    profile = ProfileService.get_or_create_profile(current_user.id)
    completion_score = ProfileService.calculate_profile_completion(profile)
    resume_analysis = analyze_profile_resume(profile)
    top_recs = RecommendationService.get_recommendations_for_user(profile, top_n=8)
    return render_template(
        'profile/profile.html',
        profile=profile,
        completion_score=completion_score,
        resume_analysis=resume_analysis,
        target_jobs=[r['job'] for r in top_recs],
        selected_job_id=None,
        bullets=None,
        bullets_message='',
    )


@profile_bp.route('/rewrite-bullets', methods=['POST'])
@login_required
def rewrite_resume_bullets():
    """AI rewrite of the weakest resume bullets, optionally tailored to a target job."""
    profile = ProfileService.get_or_create_profile(current_user.id)
    completion_score = ProfileService.calculate_profile_completion(profile)
    resume_analysis = analyze_profile_resume(profile)
    top_recs = RecommendationService.get_recommendations_for_user(profile, top_n=8)
    target_job_id = request.form.get('target_job_id', type=int)
    target_job = JobService.get_job_by_id(target_job_id) if target_job_id else None
    bullets, message = rewrite_bullets(profile, target_job=target_job)
    return render_template(
        'profile/profile.html',
        profile=profile,
        completion_score=completion_score,
        resume_analysis=resume_analysis,
        target_jobs=[r['job'] for r in top_recs],
        selected_job_id=target_job_id,
        bullets=bullets,
        bullets_message=message,
    )


@profile_bp.route('/generate-bio', methods=['POST'])
@login_required
def generate_bio():
    """AJAX endpoint to craft a concise professional summary with Gemini."""
    profile = ProfileService.get_or_create_profile(current_user.id)
    bio, source = generate_professional_bio(profile)
    return jsonify({'bio': bio, 'source': source})


@profile_bp.route('/edit', methods=['GET', 'POST'])
@login_required
def edit():
    profile = ProfileService.get_or_create_profile(current_user.id)

    if request.method == 'POST':
        data = {
            'full_name': request.form.get('full_name', '').strip(),
            'title': request.form.get('title', '').strip(),
            'bio': request.form.get('bio', '').strip(),
            'location': request.form.get('location', '').strip(),
            'experience_years': request.form.get('experience_years', 0),
            'education': request.form.get('education', '').strip(),
            'skills': request.form.get('skills', '').strip()
        }

        ProfileService.update_profile(current_user.id, data)
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('profile.index'))

    return render_template('profile/edit_profile.html', profile=profile)


@profile_bp.route('/upload-resume', methods=['GET', 'POST'])
@login_required
def upload_resume():
    profile = ProfileService.get_or_create_profile(current_user.id)

    if request.method == 'POST':
        if 'resume' not in request.files:
            flash('No file attached.', 'warning')
            return redirect(request.url)

        file = request.files['resume']
        success, msg, filename, parsed_data = ResumeService.save_and_parse_resume(file, current_user.id)

        if success:
            profile.resume_filename = filename
            if parsed_data:
                profile.parsed_resume_text = parsed_data['text']
                # Merge extracted skills into profile skills
                existing_skills = profile.get_skills_list()
                new_skills = list(set(existing_skills + parsed_data['skills']))
                profile.set_skills_list(new_skills)

            from database.db import db
            db.session.commit()

            # Land on the profile so the freshly-generated score is the first
            # thing seen; the flash links on to the refreshed matches.
            analysis = analyze_profile_resume(profile)
            if analysis:
                flash(
                    f"{msg} Your resume scored {analysis['overall_score']}/100 "
                    f"(grade {analysis['grade']}) — see the breakdown below.",
                    'success'
                )
            else:
                flash(msg, 'success')
            return redirect(url_for('profile.index'))
        else:
            flash(msg, 'danger')

    return render_template('profile/resume_upload.html', profile=profile)


@profile_bp.route('/export')
@login_required
def export():
    """Printable resume view — use browser Print → Save as PDF."""
    profile = ProfileService.get_or_create_profile(current_user.id)
    analysis = analyze_profile_resume(profile)
    return render_template('profile/export.html', profile=profile, analysis=analysis)
