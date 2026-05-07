from flask import Flask  # type: ignore[import]
from .routes.dashboard import dashboard_bp   # <-- relative import

def create_app():
    app = Flask(__name__)
    app.secret_key = "super_secret_key"

    # Register the dashboard blueprint
    app.register_blueprint(dashboard_bp)

    return app
