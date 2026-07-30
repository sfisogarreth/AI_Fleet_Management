from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

db = SQLAlchemy()

def init_db(app):
    with app.app_context():
        from database.models import User, SensorLog, MLPrediction, Report
        db.create_all()
        print("[Database] Connected and tables created.")

def check_db_health():
    try:
        db.session.execute(text('SELECT 1'))
        return True
    except Exception:
        return False

def get_db():
    """Return the current database session for background writers."""
    return db.session