from flask import Blueprint, render_template

dashboard_bp = Blueprint('dashboard', __name__, template_folder='../templates')

# Adding the '/' route makes this the default home page
@dashboard_bp.route('/')
@dashboard_bp.route('/dashboard')
def dashboard():
    cars = [
        {"id": "Car1", "battery": 75, "status": "active"},
        {"id": "Car2", "battery": 30, "status": "warning"}
    ]
    return render_template('dashboard.html', cars=cars)