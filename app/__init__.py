import os
from datetime import datetime, timezone
import time

# Changes on every server start, so browsers never reuse stale CSS/JS.
ASSET_VERSION = str(int(time.time()))
from flask import Flask, session, request, g, render_template, redirect, url_for, flash
from config import config
from app.extensions import db, migrate, login_manager, csrf
from app.translations import get_text


from werkzeug.middleware.proxy_fix import ProxyFix


def create_app(config_name: str = 'default') -> Flask:
    """Application factory for LegalEase PK."""
    app = Flask(__name__)
    # Render (and most hosts) terminate HTTPS in front of the app; trust one proxy hop.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    
    # Load configuration
    cfg = config.get(config_name, config['default'])
    app.config.from_object(cfg)

    # Initialize Flask extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Language resolution before each request
    @app.before_request
    def set_language_and_context():
        # Priority: URL query param -> Session -> Cookie -> User Profile -> Default
        requested_lang = request.args.get('lang')
        if requested_lang in ('en', 'ur'):
            session['lang'] = requested_lang

        lang = session.get('lang')
        if not lang:
            if hasattr(g, 'current_user') and g.current_user and getattr(g.current_user, 'is_authenticated', False):
                lang = getattr(g.current_user, 'preferred_language', 'en')
            else:
                lang = request.cookies.get('lang', app.config.get('DEFAULT_LANGUAGE', 'en'))
        
        if lang not in ('en', 'ur'):
            lang = 'en'

        g.lang = lang
        g.is_rtl = (lang == 'ur')

    # Global template context processor
    @app.context_processor
    def inject_template_globals():
        current_lang = getattr(g, 'lang', 'en')
        is_rtl = getattr(g, 'is_rtl', False)

        def t(key, default=None):
            return get_text(key, lang=current_lang, default=default)

        return {
            'current_lang': current_lang,
            'is_rtl': is_rtl,
            't': t,
            'current_year': datetime.now(timezone.utc).year,
            'app_name': app.config.get('APP_NAME', 'LegalEase PK'),
            'asset_v': ASSET_VERSION
        }

    # Security headers
    @app.after_request
    def set_security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        # Prevent caching for sensitive authenticated routes
        if request.path.startswith(('/dashboard', '/documents', '/admin', '/chatbot', '/analyzer')):
            response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        return response

    # Language switch route
    @app.route('/set-language/<lang_code>')
    def switch_language(lang_code):
        if lang_code in ('en', 'ur'):
            session['lang'] = lang_code
            if hasattr(g, 'current_user') and g.current_user and g.current_user.is_authenticated:
                try:
                    g.current_user.preferred_language = lang_code
                    db.session.commit()
                except Exception:
                    db.session.rollback()
        # Redirect back to referring page or homepage
        next_url = request.referrer or url_for('main.index')
        return redirect(next_url)

    # Register blueprints
    from app.main.routes import main_bp
    from app.auth.routes import auth_bp
    from app.dashboard.routes import dashboard_bp
    from app.assistant.routes import assistant_bp
    from app.analyzer.routes import analyzer_bp
    from app.chatbot.routes import chatbot_bp
    from app.documents.routes import documents_bp
    from app.admin.routes import admin_bp
    from app.resources.routes import resources_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(dashboard_bp, url_prefix='/dashboard')
    app.register_blueprint(assistant_bp, url_prefix='/assistant')
    app.register_blueprint(analyzer_bp, url_prefix='/analyzer')
    app.register_blueprint(chatbot_bp, url_prefix='/chatbot')
    app.register_blueprint(documents_bp, url_prefix='/documents')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(resources_bp, url_prefix='/resources')

    # Error Handlers
    @app.errorhandler(400)
    def bad_request(e):
        return render_template('errors/400.html', error=e), 400

    @app.errorhandler(403)
    def forbidden(e):
        return render_template('errors/403.html', error=e), 403

    @app.errorhandler(404)
    def page_not_found(e):
        return render_template('errors/404.html', error=e), 404

    @app.errorhandler(500)
    def internal_server_error(e):
        return render_template('errors/500.html', error=e), 500

    return app
