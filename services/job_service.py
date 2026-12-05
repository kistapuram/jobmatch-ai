from database.models import Job, SavedJob, JobApplication
from database.db import db
from sqlalchemy import or_

class JobService:
    @staticmethod
    def get_all_jobs(category=None, query=None, page=1, per_page=10, location=None):
        """Fetches jobs with category + location filtering, text search, pagination."""
        q = Job.query.filter_by(is_active=True)

        if category and category.lower() != 'all':
            q = q.filter(Job.category.ilike(f"%{category}%"))

        if location and location.strip() and location.lower() != 'all':
            loc = location.strip()
            if loc.lower() == 'remote':
                q = q.filter(Job.location.ilike('%remote%'))
            else:
                q = q.filter(Job.location.ilike(f"%{loc}%"))

        if query and query.strip():
            term = f"%{query.strip()}%"
            q = q.filter(
                or_(
                    Job.job_title.ilike(term),
                    Job.job_description.ilike(term),
                    Job.category.ilike(term),
                    Job.job_skill_set.ilike(term),
                    Job.company_name.ilike(term)
                )
            )

        q = q.order_by(Job.posted_date.desc())
        return q.paginate(page=page, per_page=per_page, error_out=False)

    @staticmethod
    def get_locations(limit=30):
        """Distinct locations for the filter dropdown (capped)."""
        rows = db.session.query(Job.location).distinct().limit(limit * 3).all()
        locs = sorted({(r[0] or '').strip() for r in rows if r[0] and r[0].strip()})
        # Keep dropdown short: Remote first, then top others
        remote = [loc for loc in locs if 'remote' in loc.lower()]
        others = [loc for loc in locs if 'remote' not in loc.lower()][:limit]
        return remote[:3] + others

    @staticmethod
    def create_job(data, external_prefix='user'):
        """Creates a recruiter-posted job. Returns Job."""
        import json as _json
        from datetime import datetime as _dt
        skills = data.get('skills', [])
        if isinstance(skills, str):
            skills = [s.strip() for s in skills.split(',') if s.strip()]
        job = Job(
            external_job_id=f"{external_prefix}-{int(_dt.utcnow().timestamp())}",
            category=(data.get('category') or 'General').strip() or 'General',
            job_title=(data.get('job_title') or 'Untitled Role').strip(),
            job_description=(data.get('job_description') or '').strip(),
            job_skill_set=_json.dumps(skills[:15]),
            location=(data.get('location') or 'Remote').strip() or 'Remote',
            salary_range=(data.get('salary_range') or 'Competitive').strip() or 'Competitive',
            company_name=(data.get('company_name') or 'Verified Employer').strip(),
            job_url=(data.get('job_url') or '').strip() or None,
            is_active=True,
        )
        db.session.add(job)
        db.session.commit()
        return job

    @staticmethod
    def get_job_by_id(job_id):
        return db.session.get(Job, job_id)

    @staticmethod
    def get_categories():
        categories = db.session.query(Job.category).distinct().all()
        return [c[0] for c in categories if c[0]]

    @staticmethod
    def toggle_save_job(user_id, job_id):
        existing = SavedJob.query.filter_by(user_id=user_id, job_id=job_id).first()
        if existing:
            db.session.delete(existing)
            db.session.commit()
            return False, "Job removed from saved list."
        else:
            new_save = SavedJob(user_id=user_id, job_id=job_id)
            db.session.add(new_save)
            db.session.commit()
            return True, "Job saved successfully!"

    @staticmethod
    def apply_for_job(user_id, job_id, cover_note=None):
        existing = JobApplication.query.filter_by(user_id=user_id, job_id=job_id).first()
        if existing:
            return False, "You have already applied for this job."

        application = JobApplication(user_id=user_id, job_id=job_id, cover_note=cover_note)
        db.session.add(application)
        db.session.commit()
        return True, "Application submitted successfully!"
