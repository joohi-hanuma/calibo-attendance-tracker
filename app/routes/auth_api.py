import secrets
from datetime import timedelta
from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import or_
from app.auth import (
    ensure_csrf_token,
    get_current_user,
    hash_password,
    hash_token,
    login_required_api,
    login_user_session,
    logout_user_session,
    verify_password,
)
from app.extensions import db, utcnow
from app.models import PasswordResetToken, User
from app.rate_limit import rate_limiter

auth_api_bp = Blueprint('auth_api', __name__, url_prefix='/api/auth')


def _client_key(bucket: str, identifier: str = '') -> str:
    ip = request.remote_addr or 'unknown'
    return f'{bucket}:{ip}:{identifier.lower()}' if identifier else f'{bucket}:{ip}'


@auth_api_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    identifier = (data.get('identifier') or data.get('email') or data.get('username') or '').strip()
    password = data.get('password') or ''
    remember = bool(data.get('remember', False))

    if not identifier or not password:
        return jsonify({'error': 'Email/username and password are required.'}), 400

    if current_app.config.get('RATE_LIMIT_ENABLED', True):
        max_hits = current_app.config.get('LOGIN_RATE_LIMIT_MAX', 10)
        win = current_app.config.get('LOGIN_RATE_LIMIT_WINDOW_SEC', 300)
        allowed, retry_after = rate_limiter.check_and_record(_client_key('login', identifier), max_hits, win)
        if not allowed:
            resp = jsonify({'error': f'Too many login attempts. Try again in {retry_after} seconds.'})
            resp.headers['Retry-After'] = str(retry_after)
            return resp, 429

    user = User.query.filter(
        or_(User.email == identifier.lower(), User.username == identifier)
    ).first()

    if not user or not verify_password(user.password_hash, password):
        return jsonify({'error': 'Invalid credentials. Please check your email/username and password.'}), 401

    if not user.is_active:
        return jsonify({'error': 'Your account has been deactivated. Contact the administrator.'}), 403

    user.last_login_at = utcnow()
    db.session.commit()

    login_user_session(user, remember=remember)
    return jsonify({
        'message': 'Signed in successfully.',
        'user': user.to_dict(),
        'redirect_url': f'/{user.role}',
        'csrf_token': ensure_csrf_token(),
    })


@auth_api_bp.route('/logout', methods=['POST'])
def logout():
    logout_user_session()
    return jsonify({'message': 'Signed out successfully.', 'redirect_url': '/login'})


@auth_api_bp.route('/me', methods=['GET'])
@login_required_api
def me():
    user = get_current_user()
    payload = user.to_dict()
    if user.role == 'trainer' and user.trainer_profile:
        payload['profile'] = user.trainer_profile.to_dict(include_batches=True)
    elif user.role == 'learner' and user.learner_profile:
        payload['profile'] = user.learner_profile.to_dict(include_history=True)
    return jsonify({'user': payload, 'csrf_token': ensure_csrf_token()})


@auth_api_bp.route('/change-password', methods=['POST'])
@login_required_api
def change_password():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    current_password = data.get('current_password') or ''
    new_password = data.get('new_password') or ''
    confirm_password = data.get('confirm_password') or ''

    if not current_password or not new_password:
        return jsonify({'error': 'Current password and new password are required.'}), 400
    if not verify_password(user.password_hash, current_password):
        return jsonify({'error': 'Current password is incorrect.'}), 400
    if len(new_password) < 8:
        return jsonify({'error': 'New password must be at least 8 characters long.'}), 400
    if confirm_password and new_password != confirm_password:
        return jsonify({'error': 'New password and confirmation do not match.'}), 400

    user.password_hash = hash_password(new_password)
    user.session_version = (user.session_version or 1) + 1
    db.session.commit()
    # Keep the current caller signed in with the new session_version
    login_user_session(user, remember=bool(request.json and request.json.get('remember', False)))
    return jsonify({'message': 'Password updated successfully.', 'csrf_token': ensure_csrf_token()})


@auth_api_bp.route('/forgot-password', methods=['POST'])
def forgot_password():
    data = request.get_json(silent=True) or {}
    identifier = (data.get('email') or data.get('identifier') or '').strip().lower()
    if not identifier:
        return jsonify({'error': 'Please enter your registered email address.'}), 400

    if current_app.config.get('RATE_LIMIT_ENABLED', True):
        max_hits = current_app.config.get('FORGOT_RATE_LIMIT_MAX', 5)
        win = current_app.config.get('FORGOT_RATE_LIMIT_WINDOW_SEC', 300)
        allowed, retry_after = rate_limiter.check_and_record(_client_key('forgot'), max_hits, win)
        if not allowed:
            resp = jsonify({'error': f'Too many reset requests. Try again in {retry_after} seconds.'})
            resp.headers['Retry-After'] = str(retry_after)
            return resp, 429

    user = User.query.filter(or_(User.email == identifier, User.username == identifier)).first()
    resp = {
        'message': 'If an active account matches that email, a password reset link has been prepared.',
    }

    if user and user.is_active:
        raw_token = secrets.token_urlsafe(32)
        expires_at = utcnow() + timedelta(minutes=30)
        db.session.add(PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=expires_at,
        ))
        db.session.commit()

        # In local academic demo mode (no SMTP server configured), surface the link safely in response
        if current_app.config.get('DEMO_RESET_LINKS', False):
            resp['demo_reset_url'] = f'/reset-password?token={raw_token}'
            resp['demo_note'] = 'Demo mode: use this link within 30 minutes to reset your password.'

    return jsonify(resp)


@auth_api_bp.route('/reset-password', methods=['POST'])
def reset_password():
    data = request.get_json(silent=True) or {}
    raw_token = (data.get('token') or '').strip()
    new_password = data.get('new_password') or ''
    confirm_password = data.get('confirm_password') or ''

    if not raw_token or not new_password:
        return jsonify({'error': 'Reset token and new password are required.'}), 400
    if len(new_password) < 8:
        return jsonify({'error': 'New password must be at least 8 characters long.'}), 400
    if confirm_password and new_password != confirm_password:
        return jsonify({'error': 'Passwords do not match.'}), 400

    token_row = PasswordResetToken.query.filter_by(token_hash=hash_token(raw_token)).first()
    if not token_row or token_row.used_at is not None or token_row.expires_at < utcnow():
        return jsonify({'error': 'Invalid or expired password reset token.'}), 400

    user = db.session.get(User, token_row.user_id)
    if not user or not user.is_active:
        return jsonify({'error': 'Account not found or inactive.'}), 404

    user.password_hash = hash_password(new_password)
    user.session_version = (user.session_version or 1) + 1
    token_row.used_at = utcnow()
    db.session.commit()
    return jsonify({'message': 'Password has been reset. You can now sign in.'})
