"""Create or reset the admin user"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend_python'))

from api.app import create_app
from database.connection import db
from database.models import User

app = create_app()

with app.app_context():
    db.create_all()
    
    admin = User.query.filter_by(username='admin').first()
    
    if not admin:
        admin = User(
            username='admin',
            is_admin=True
        )
        admin.set_password('admin123')  # Use the model's method
        db.session.add(admin)
        db.session.commit()
        print("=" * 50)
        print("ADMIN USER CREATED")
        print("Username: admin")
        print("Password: admin123")
        print("=" * 50)
    else:
        admin.set_password('admin123')
        db.session.commit()
        print("=" * 50)
        print("ADMIN PASSWORD RESET")
        print("Username: admin")
        print("Password: admin123")
        print("=" * 50)