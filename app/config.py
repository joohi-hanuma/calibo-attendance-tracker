import os
import secrets
from datetime import timedelta
from urllib.parse import quote_plus
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
load_dotenv(os.path.join(BASE_DIR, '.env'))

_INSECURE_PLACEHOLDERS = {
    '',
    'replace-with-a-long-random-secret-key',
    'dev-only-change-this-secret-key-in-env',
}


def _build_mysql_uri() -> str:
    explicit_url = os.getenv('DATABASE_URL', '').strip()
    if explicit_url:
        return explicit_url
    host = os.getenv('DB_HOST', '127.0.0.1')
    port = os.getenv('DB_PORT', '3306')
    name = os.getenv('DB_NAME', 'calibo_attendance')
    user = quote_plus(os.getenv('DB_USER', 'root'))
    password = quote_plus(os.getenv('DB_PASSWORD', ''))
    return f'mysql+pymysql://{user}:{password}@{host}:{port}/{name}?charset=utf8mb4'


def _resolve_secret_key(flask_env: str) -> str:
    raw = (os.getenv('SECRET_KEY') or '').strip()
    if raw and raw not in _INSECURE_PLACEHOLDERS:
        return raw
    if flask_env == 'production':
        raise RuntimeError(
            'SECRET_KEY environment variable must be set to a strong random value in production.'
        )
    # Ephemeral per-process CSPRNG fallback for local dev/testing (never a hardcoded static secret).
    return secrets.token_hex(32)


class Config:
    FLASK_ENV = os.getenv('FLASK_ENV', 'development').strip().lower()
    SECRET_KEY = _resolve_secret_key(FLASK_ENV)
    SQLALCHEMY_DATABASE_URI = _build_mysql_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_recycle': 280,
    }

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = os.getenv('SESSION_COOKIE_SECURE', 'false').lower() == 'true'
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    MAX_UPLOAD_SIZE_MB = int(os.getenv('MAX_UPLOAD_SIZE_MB', '5'))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_SIZE_MB * 1024 * 1024
    UPLOAD_FOLDER = os.path.join(BASE_DIR, os.getenv('UPLOAD_FOLDER', 'uploads'))
    ALLOWED_UPLOAD_EXTENSIONS = {'pdf', 'jpg', 'jpeg', 'png'}

    # Safe secure defaults: demo features must be explicitly opted into via environment variables.
    DEMO_RESET_LINKS = os.getenv('DEMO_RESET_LINKS', 'false').lower() == 'true'
    SHOW_DEMO_CREDENTIALS = os.getenv('SHOW_DEMO_CREDENTIALS', 'false').lower() == 'true'

    # Auth brute-force protection
    RATE_LIMIT_ENABLED = os.getenv('RATE_LIMIT_ENABLED', 'true').lower() == 'true'
    LOGIN_RATE_LIMIT_MAX = int(os.getenv('LOGIN_RATE_LIMIT_MAX', '10'))
    LOGIN_RATE_LIMIT_WINDOW_SEC = int(os.getenv('LOGIN_RATE_LIMIT_WINDOW_SEC', '300'))
    FORGOT_RATE_LIMIT_MAX = int(os.getenv('FORGOT_RATE_LIMIT_MAX', '5'))
    FORGOT_RATE_LIMIT_WINDOW_SEC = int(os.getenv('FORGOT_RATE_LIMIT_WINDOW_SEC', '300'))
