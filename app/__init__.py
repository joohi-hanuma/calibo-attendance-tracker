import os
from flask import Flask, jsonify, render_template, request
from app.auth import ensure_csrf_token, verify_csrf_token
from app.config import Config
from app.extensions import db


def create_app(config_override: dict | None = None) -> Flask:
    app = Flask(__name__, template_folder='templates', static_folder='static')
    app.config.from_object(Config)
    if config_override:
        app.config.update(config_override)

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    db.init_app(app)

    # Register blueprints
    from app.routes.pages import pages_bp
    from app.routes.auth_api import auth_api_bp
    from app.routes.common_api import common_api_bp
    from app.routes.admin_api import admin_api_bp
    from app.routes.trainer_api import trainer_api_bp
    from app.routes.learner_api import learner_api_bp
    from app.routes.reports_api import reports_api_bp

    app.register_blueprint(pages_bp)
    app.register_blueprint(auth_api_bp)
    app.register_blueprint(common_api_bp)
    app.register_blueprint(admin_api_bp)
    app.register_blueprint(trainer_api_bp)
    app.register_blueprint(learner_api_bp)
    app.register_blueprint(reports_api_bp)

    # Inject CSRF token helper for templates
    @app.context_processor
    def inject_globals():
        return {'csrf_token': ensure_csrf_token}

    # Global CSRF enforcement for state-changing API routes (except public auth entry endpoints)
    exempt_paths = {
        '/api/auth/login',
        '/api/auth/forgot-password',
        '/api/auth/reset-password',
    }

    @app.before_request
    def csrf_protect():
        if app.config.get('WTF_CSRF_ENABLED', True) is False:
            return None
        if request.path.startswith('/api/') and request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
            if request.path in exempt_paths:
                return None
            if not verify_csrf_token():
                return jsonify({'error': 'Invalid or missing CSRF token.'}), 403
        return None

    # Security response headers
    @app.after_request
    def add_security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        if request.path.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    # Consistent error handlers
    @app.errorhandler(400)
    def bad_request(err):
        if request.path.startswith('/api/'):
            return jsonify({'error': 'Bad request.'}), 400
        return render_template('error.html', code=400, title='Bad Request', message='The request could not be processed.'), 400

    @app.errorhandler(403)
    def forbidden(err):
        if request.path.startswith('/api/'):
            return jsonify({'error': 'Access denied.'}), 403
        return render_template('error.html', code=403, title='Access Denied', message='You do not have permission to view this page.'), 403

    @app.errorhandler(404)
    def not_found(err):
        if request.path.startswith('/api/'):
            return jsonify({'error': 'Resource not found.'}), 404
        return render_template('error.html', code=404, title='Page Not Found', message='The requested page or resource does not exist.'), 404

    @app.errorhandler(413)
    def file_too_large(err):
        return jsonify({'error': f"File exceeds the maximum upload size of {app.config['MAX_UPLOAD_SIZE_MB']} MB."}), 413

    @app.errorhandler(500)
    def internal_error(err):
        db.session.rollback()
        if request.path.startswith('/api/'):
            return jsonify({'error': 'An unexpected server error occurred.'}), 500
        return render_template('error.html', code=500, title='Server Error', message='Something went wrong on our end.'), 500

    return app
