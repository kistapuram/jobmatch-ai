import os
import secrets
from datetime import timedelta

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv is optional at runtime
    pass

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
    
    # Ensure necessary directories exist
    INSTANCE_DIR = os.path.join(BASE_DIR, 'instance')
    os.makedirs(INSTANCE_DIR, exist_ok=True)
    os.makedirs(os.path.join(BASE_DIR, 'uploads', 'resumes'), exist_ok=True)
    os.makedirs(os.path.join(BASE_DIR, 'models'), exist_ok=True)
    
    # Database configuration (supports Render Postgres postgres:// -> postgresql:// and SQLite)
    DB_PATH = os.path.abspath(os.path.join(INSTANCE_DIR, 'application.db')).replace('\\', '/')
    _db_url = (os.environ.get('DATABASE_URL') or f'sqlite:///{DB_PATH}').strip()
    # Name the installed driver (psycopg2): newer SQLAlchemy would otherwise pick
    # psycopg 3 for a plain postgresql:// URL and fail to start.
    for _prefix in ('postgres://', 'postgresql://'):
        if _db_url.startswith(_prefix):
            _db_url = 'postgresql+psycopg2://' + _db_url[len(_prefix):]
            break
    if _db_url.startswith('sqlite:///') and not os.path.isabs(_db_url[len('sqlite:///'):]):
        # A relative sqlite path in .env only works when the process happens to
        # start in the project root. Anchor it to the project instead.
        _rel = _db_url[len('sqlite:///'):]
        _db_url = 'sqlite:///' + os.path.abspath(os.path.join(BASE_DIR, _rel)).replace(os.sep, '/')
    SQLALCHEMY_DATABASE_URI = _db_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {'pool_pre_ping': True, 'pool_recycle': 300}
        if not _db_url.startswith('sqlite')
        else {}
    )
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # File upload paths
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads', 'resumes')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB limit
    ALLOWED_EXTENSIONS = {'pdf', 'docx', 'txt'}
    
    # Machine Learning Model Paths
    MODEL_DIR = os.path.join(BASE_DIR, 'models')
    TFIDF_VECTORIZER_PATH = os.path.join(MODEL_DIR, 'tfidf_vectorizer.pkl')
    JOB_VECTORS_PATH = os.path.join(MODEL_DIR, 'job_vectors.pkl')
    JOBS_PKL_PATH = os.path.join(MODEL_DIR, 'jobs.pkl')
    METADATA_PKL_PATH = os.path.join(MODEL_DIR, 'metadata.pkl')
    
    # Optional Gemini integration — the app runs fine without it.
    # Set GEMINI_API_KEY in .env to turn on AI cover letters + interview prep.
    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')
    GEMINI_MODEL = os.environ.get('GEMINI_MODEL', '')

    # Pagination
    JOBS_PER_PAGE = 10
    RECOMMENDATIONS_PER_PAGE = 10
    
    # Session lifetime
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
