import hashlib
import secrets
from functools import wraps
from flask import jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from app.extensions import db
from app.models import Trainer, TrainerBatch, User


def hash_password(password: str) -> str:
    return generate_password_hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode('utf-8')).hexdigest()


def ensure_csrf_token() -> str:
    token = session.get('csrf_token')
    if not token:
        token = secrets.token_urlsafe(32)
        session['csrf_token'] = token
    return token


def verify_csrf_token() -> bool:
    expected = session.get('csrf_token')
    if not expected:
        return False
    provided = request.headers.get('X-CSRF-Token') or request.form.get('csrf_token')
    if not provided:
        return False
    return secrets.compare_digest(expected, provided)


def get_current_user():
    user_id = session.get('user_id')
    if not user_id:
        return None
    user = db.session.get(User, user_id)
    if not user or not user.is_active:
        session.clear()
        return None
    # Invalidate sessions issued before a password change or reset
    token_sv = session.get('sv')
    if token_sv is None or token_sv != getattr(user, 'session_version', 1):
        session.clear()
        return None
    return user


def login_user_session(user: User, remember: bool = False):
    session.clear()
    session.permanent = bool(remember)
    session['user_id'] = user.id
    session['role'] = user.role
    session['sv'] = getattr(user, 'session_version', 1)
    session['csrf_token'] = secrets.token_urlsafe(32)


def logout_user_session():
    session.clear()


def is_trainer_assigned_to_batch(trainer_id: int, batch_id: int) -> bool:
    assignment = TrainerBatch.query.filter_by(
        trainer_id=trainer_id,
        batch_id=batch_id,
        is_active=True,
    ).first()
    return assignment is not None


def get_trainer_batch_ids(trainer: Trainer) -> list[int]:
    rows = TrainerBatch.query.filter_by(trainer_id=trainer.id, is_active=True).all()
    return [r.batch_id for r in rows]


def login_required_api(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({'error': 'Authentication required. Please sign in.'}), 401
        return fn(*args, **kwargs)
    return wrapper


def roles_required_api(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user:
                return jsonify({'error': 'Authentication required. Please sign in.'}), 401
            if user.role not in allowed_roles:
                return jsonify({'error': 'Access denied. Insufficient permissions.'}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def roles_required_page(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user:
                return redirect(url_for('pages.login_page'))
            if user.role not in allowed_roles:
                return redirect(url_for(f'pages.{user.role}_dashboard'))
            return fn(*args, **kwargs)
        return wrapper
    return decorator
