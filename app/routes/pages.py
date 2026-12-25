from flask import Blueprint, current_app, redirect, render_template, url_for
from app.auth import get_current_user, roles_required_page

pages_bp = Blueprint('pages', __name__)


@pages_bp.route('/')
def index():
    user = get_current_user()
    if not user:
        return redirect(url_for('pages.login_page'))
    return redirect(url_for(f'pages.{user.role}_dashboard'))


@pages_bp.route('/login')
def login_page():
    user = get_current_user()
    if user:
        return redirect(url_for(f'pages.{user.role}_dashboard'))
    return render_template('login.html', show_demo_credentials=current_app.config.get('SHOW_DEMO_CREDENTIALS', False))


@pages_bp.route('/forgot-password')
def forgot_password_page():
    return render_template('forgot_password.html')


@pages_bp.route('/reset-password')
def reset_password_page():
    return render_template('forgot_password.html', reset_mode=True)


@pages_bp.route('/admin')
@roles_required_page('admin')
def admin_dashboard():
    return render_template('admin.html', user=get_current_user())


@pages_bp.route('/trainer')
@roles_required_page('trainer')
def trainer_dashboard():
    return render_template('trainer.html', user=get_current_user())


@pages_bp.route('/learner')
@roles_required_page('learner')
def learner_dashboard():
    return render_template('learner.html', user=get_current_user())
