# backend_python/data_pipeline/mock_injector.py
# This is your old mock_car_data.py - MODIFIED to write to MySQL

import time
import random
import sys
import os

# Add parent folder to path so we can import config
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import mysql.connector
from mysql.connector import Error
from config import DB_CONFIG


def get_db_connection():
    """Connect to MySQL database"""
    try:
        return mysql.connector.connect(**DB_CONFIG)
    except Error as e:
        print(f"❌ Database connection failed: {e}")
        return None


def validate_data(distance, battery):
    """Input validation - required for rubric marks"""
    errors = []
    
    if not isinstance(battery, (int, float)):
        errors.append(f"Battery must be a number, got {type(battery)}")
    elif battery < 0 or battery > 100:
        errors.append(f"Battery must be 0-100, got {battery}")
    
    if not isinstance(distance, (int, float)):
        errors.append(f"Distance must be a number, got {type(distance)}")
    elif distance < 0:
        errors.append(f"Distance cannot be negative, got {distance}")
    elif distance > 400:
        errors.append(f"Distance exceeds sensor range (400cm), got {distance}")
    
    return len(errors) == 0, errors


def insert_sensor_data(car_id, distance, battery):
    """Insert one sensor reading into MySQL with validation"""
    conn = get_db_connection()
    if not conn:
        return False
    
    try:
        # STEP 1: VALIDATE (rubric requirement)
        is_valid, errors = validate_data(distance, battery)
        if not is_valid:
            print(f"❌ Validation failed: {', '.join(errors)}")
            return False
        
        # STEP 2: INSERT using prepared statement (prevents SQL injection)
        cursor = conn.cursor()
        query = """
            INSERT INTO SensorLogs (timestamp, car_id, distance_cm, battery_percent) 
            VALUES (NOW(), %s, %s, %s)
        """
        cursor.execute(query, (car_id, distance, battery))
        conn.commit()
        
        # STEP 3: Check for critical battery alert
        if battery < 30:
            print(f"⚠️  ALERT: {car_id} battery critical ({battery:.1f}%)")
        
        return True
        
    except Error as e:
        print(f"❌ Database error: {e}")
        return False
    finally:
        conn.close()


def run_simulation(car_id='Car_1', duration=50):
    """Simulates a car driving and battery draining - writes to MySQL"""
    battery_level = 100.0
    
    print(f"🚗 Starting simulated car transmission for {car_id}")
    print(f"📊 Writing {duration} records to MySQL database...")
    print("=" * 60)
    
    success_count = 0
    fail_count = 0
    
    for i in range(duration):
        timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
        distance = random.uniform(5.0, 100.0)
        battery_level -= random.uniform(0.1, 0.5)
        battery_level = max(0, battery_level)  # Don't go below 0
        
        success = insert_sensor_data(car_id, round(distance, 2), round(battery_level, 2))
        
        if success:
            success_count += 1
            print(f"[{timestamp}] {car_id} | Dist: {distance:.1f}cm | Bat: {battery_level:.1f}% | ✅ Saved")
        else:
            fail_count += 1
            print(f"[{timestamp}] {car_id} | ❌ Failed to save")
        
        time.sleep(0.5)  # Faster for testing (was 1 second)
    
    print("=" * 60)
    print(f"✅ Done! {success_count} saved, {fail_count} failed")
    print(f"📍 Check MySQL: SELECT * FROM fleet_db.SensorLogs;")


# Run when you execute this file directly
if __name__ == "__main__":
    run_simulation()