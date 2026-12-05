from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from .db import db
import json

class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_admin = db.Column(db.Boolean, default=False)

    # Relationships
    profile = db.relationship('UserProfile', backref='user', uselist=False, cascade='all, delete-orphan')
    saved_jobs = db.relationship('SavedJob', backref='user', cascade='all, delete-orphan')
    applications = db.relationship('JobApplication', backref='user', cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username}>'


class UserProfile(db.Model):
    __tablename__ = 'user_profiles'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, unique=True)
    full_name = db.Column(db.String(120), nullable=True)
    title = db.Column(db.String(120), nullable=True)
    bio = db.Column(db.Text, nullable=True)
    location = db.Column(db.String(120), nullable=True)
    experience_years = db.Column(db.Integer, default=0)
    education = db.Column(db.String(255), nullable=True)
    skills_raw = db.Column(db.Text, nullable=True)  # Store skills as comma-separated or JSON list
    resume_filename = db.Column(db.String(255), nullable=True)
    parsed_resume_text = db.Column(db.Text, nullable=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def get_skills_list(self):
        if not self.skills_raw:
            return []
        try:
            parsed = json.loads(self.skills_raw)
            if isinstance(parsed, list):
                return [s.strip() for s in parsed if s]
        except Exception:
            pass
        return [s.strip() for s in self.skills_raw.split(',') if s.strip()]

    def set_skills_list(self, skills_list):
        self.skills_raw = json.dumps(skills_list)


class Job(db.Model):
    __tablename__ = 'jobs'

    id = db.Column(db.Integer, primary_key=True)
    external_job_id = db.Column(db.String(64), unique=True, nullable=True, index=True)
    category = db.Column(db.String(100), nullable=False, index=True)
    job_title = db.Column(db.String(255), nullable=False, index=True)
    job_description = db.Column(db.Text, nullable=False)
    job_skill_set = db.Column(db.Text, nullable=True)  # JSON or comma-separated skills
    location = db.Column(db.String(120), nullable=True, default='Remote / Various')
    salary_range = db.Column(db.String(100), nullable=True, default='Competitive')
    company_name = db.Column(db.String(120), nullable=True, default='Tech Enterprise')
    posted_date = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    job_url = db.Column(db.String(500), nullable=True, default=None)

    saved_by = db.relationship('SavedJob', backref='job', cascade='all, delete-orphan')
    applications = db.relationship('JobApplication', backref='job', cascade='all, delete-orphan')

    def get_skills_list(self):
        if not self.job_skill_set:
            return []
        try:
            parsed = json.loads(self.job_skill_set.replace("'", '"'))
            if isinstance(parsed, list):
                return [s.strip() for s in parsed if s]
        except Exception:
            pass
        return [s.strip() for s in self.job_skill_set.replace('[', '').replace(']', '').replace("'", '').split(',') if s.strip()]

    @property
    def is_new(self):
        """True if posted within the last 30 days — used for the 'New' badge."""
        try:
            if not self.posted_date:
                return False
            return (datetime.utcnow() - self.posted_date).days < 30
        except Exception:
            return False

    @property
    def is_external(self):
        """True if ingested from an external API (vs CSV seed)."""
        try:
            return bool(self.external_job_id) and (
                str(self.external_job_id).startswith('remotive-')
                or str(self.external_job_id).startswith('arbeitnow-')
                or str(self.external_job_id).startswith('themuse-')
                or str(self.external_job_id).startswith('greenhouse-')
                or str(self.external_job_id).startswith('lever-')
            )
        except Exception:
            return False


class SavedJob(db.Model):
    __tablename__ = 'saved_jobs'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey('jobs.id'), nullable=False)
    saved_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint('user_id', 'job_id', name='_user_job_uc'),)


class JobApplication(db.Model):
    __tablename__ = 'job_applications'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey('jobs.id'), nullable=False)
    status = db.Column(db.String(50), default='Applied')  # Applied, Reviewing, Interview, Offer, Rejected
    cover_note = db.Column(db.Text, nullable=True)
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)


class JobFeedback(db.Model):
    """Like/dislike per job — powers the feedback re-ranking loop."""
    __tablename__ = 'job_feedback'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey('jobs.id'), nullable=False)
    rating = db.Column(db.Integer, nullable=False, default=0)  # 1 = like, -1 = dislike
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint('user_id', 'job_id', name='_user_feedback_uc'),)
