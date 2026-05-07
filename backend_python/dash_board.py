from flask import Flask, render_template
from flask_sqlalchemy import SQLAlchemy 

app = Flask (__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///fleet.db'
db = SQLAlchemy(app)


class SensorLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, nullable=False)
    car_id = db.Column(db.String(50), nullable=False)   # matches "Car_1" in your CSV
    distance_cm = db.Column(db.Float, nullable=False)
    battery_percent = db.Column(db.Float, nullable=False)


@app.route('/' )

def index():
    return render_template('index.html')
if __name__ == '__main__':    app.run(debug=True)   