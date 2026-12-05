from .main_routes import main_bp
from .auth_routes import auth_bp
from .dashboard_routes import dashboard_bp
from .job_routes import job_bp
from .recommendation_routes import recommendation_bp
from .profile_routes import profile_bp
from .saved_job_routes import saved_job_bp
from .admin_routes import admin_bp
from .tracker_routes import tracker_bp

__all__ = [
    'main_bp',
    'auth_bp',
    'dashboard_bp',
    'job_bp',
    'recommendation_bp',
    'profile_bp',
    'saved_job_bp',
    'admin_bp',
    'tracker_bp'
]
