import sys
import os

# Ensure backend_python is on path
_backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

import logging
from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from werkzeug.exceptions import NotFound, InternalServerError

from database.connection import db, init_db
from data_pipeline.stream_processor import get_stream_processor

jwt = JWTManager()

def create_app(config_name=None):
    from config import get_config
    config_obj = get_config() if config_name is None else config_by_name[config_name]()
    
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    project_root = os.path.dirname(BASE_DIR)
    
    template_dir = os.path.join(project_root, 'frontend', 'templates')
    static_dir = os.path.join(project_root, 'frontend', 'static')
    
    app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)
    app.config.from_object(config_obj)
    
    jwt.init_app(app)
    
    logging.basicConfig(
        level=getattr(logging, config_obj.LOG_LEVEL),
        format=config_obj.LOG_FORMAT
    )
    app.logger.info("MAZI VisionPilot starting up...")
    
    CORS(app, origins=config_obj.CORS_ORIGINS, supports_credentials=config_obj.CORS_SUPPORTS_CREDENTIALS)
    
    db.init_app(app)
    
    with app.app_context():
        init_db(app)
        
        from database.models import User
        from werkzeug.security import generate_password_hash
        if not User.query.first():
            admin = User(username='admin', is_admin=True)
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            app.logger.info("Default admin created: admin / admin123")
    
    from api.routes.auth import auth_bp
    from api.routes.car_control import car_control_bp
    from api.routes.ml_models import ml_models_bp
    from api.routes.reports import reports_bp
    from api.routes.sensor_data import sensor_data_bp
    
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(car_control_bp, url_prefix='/api/car')
    app.register_blueprint(ml_models_bp, url_prefix='/api/ml')
    app.register_blueprint(reports_bp, url_prefix='/api/reports')
    app.register_blueprint(sensor_data_bp, url_prefix='/api/sensors')
    
    @app.errorhandler(NotFound)
    def not_found(error):
        if request.path.startswith('/api/'):
            return jsonify({'error': 'Endpoint not found', 'path': request.path}), 404
        return render_template('404.html'), 404
    
    @app.errorhandler(InternalServerError)
    def server_error(error):
        app.logger.error(f"Server error: {error}", exc_info=True)
        return jsonify({'error': 'Internal server error', 'message': str(error)}), 500
    
    @app.errorhandler(429)
    def rate_limit_handler(error):
        return jsonify({'error': 'Too many requests', 'retry_after': error.description}), 429
    
    @app.before_request
    def log_request():
        app.logger.debug(f"{request.method} {request.path} from {request.remote_addr}")
    
    @app.after_request
    def add_security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        return response
    
    @app.route('/')
    def index():
        return render_template('dashboard.html')
    
    @app.route('/login')
    def login_page():
        return render_template('login.html')
    
    @app.route('/visualization')
    def visualization_page():
        return render_template('visualization.html')
    
    @app.route('/favicon.ico')
    def favicon():
        return '', 204
    
    @app.route('/<path:page_name>')
    def serve_pages(page_name):
        if '..' in page_name or page_name.startswith('/'):
            return jsonify({'error': 'Invalid path'}), 400
        if not page_name.endswith('.html'):
            page_name += '.html'
        try:
            return render_template(page_name)
        except NotFound:
            return render_template('404.html'), 404
    
    @app.route('/health')
    def health():
        status = {'status': 'healthy', 'system': 'MAZI VisionPilot', 'version': '2.0.0'}
        try:
            from database.connection import check_db_health
            status['database'] = 'connected' if check_db_health() else 'error'
        except Exception as e:
            status['database'] = f'error: {str(e)}'
        try:
            sp = get_stream_processor()
            status['stream_processor'] = 'running' if sp._running else 'stopped'
            status['active_clients'] = len(sp.clients)
        except Exception as e:
            status['stream_processor'] = f'error: {str(e)}'
        if any('error' in str(v) for v in status.values() if isinstance(v, str)):
            return jsonify(status), 503
        return jsonify(status)
    
    return app