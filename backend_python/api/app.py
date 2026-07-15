"""Flask application factory for the self-driving car API."""
from flask import Flask, render_template  # Added render_template here
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
import config

# Initialize extensions
db = SQLAlchemy()

def create_app():
    """Create and configure the Flask application."""
    app = Flask(__name__,
                template_folder='../../frontend/templates',
                static_folder='../../frontend/static')
    app.config.from_object(config)

    # Enable CORS
    CORS(app)

    # Initialize database
    db.init_app(app)

    # Register blueprints (keep your existing blueprint code here)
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

    # --- NEW ROUTING FOR HTML TEMPLATES ---

    @app.route('/')
    def index():
        # This will load frontend/templates/index.html (your dashboard)
        return render_template('dashboard.html')

    @app.route('/<page_name>')
    def serve_pages(page_name):
        # This handles your "many html templates"! 
        # Visiting /settings will load frontend/templates/settings.html
        if not page_name.endswith('.html'):
            page_name += '.html'
        return render_template(page_name)

    @app.route('/health')
    def health():
        return {"status": "healthy"}

    return app