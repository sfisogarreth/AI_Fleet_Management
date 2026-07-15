"""Database connection and initialization."""
from flask_sqlalchemy import SQLAlchemy
from api.app import db

def get_db():
    """Get the current database session."""
    return db

def init_db():
    """Initialize the database by creating all tables."""
    from database.models import User, SensorLog, MLPrediction, Report
    db.create_all()
    print("Database initialized successfully.")
