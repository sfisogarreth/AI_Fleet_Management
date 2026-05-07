# backend_python/data_pipeline/mock_injector.py
import time
import random
import sys
import os

# Add parent to path so we can import config
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import mysql.connector
from mysql.connector import Error
from config import DB_CONFIG

def get_db_connection():
    try:
        return mysql.connector.connect(**DB_CONFIG)
    except Error as e:
        print(f"Database connection failed: {e}")
        return None

def validate_data(distance, battery):
    """Input validation - rubric requirement"""
    if not (0 <= battery <= 100):
        raise ValueError(f"Battery must be 0-100, got {battery}")
    if distance < 0:
        raise ValueError(f"Distance cannot be negative, got {distance}")
    return True

def insert_sensor_data(car_id, distance, battery):
    conn = get_db_connection()
    if not conn:
        return False
    
    try:
        # VALIDATION FIRST
        validate_data(distance, battery)
        
        cursor = conn.cursor()
        query = """
            INSERT INTO SensorLogs (timestamp, car_id, distance_cm, battery_percent) 
            VALUES (NOW(), %s, %s, %s)
        """
        cursor.execute(query, (car_id, distance, battery))
        conn.commit()
        
        # Check if battery is critical and trigger prediction
        if battery < 30:
            print(f"⚠️ ALERT: {car_id} battery critical ({battery:.1f}%)")
        
        return True
    except Error as e:
        print(f"Database error: {e}")
        return False
    finally:
        conn.close()

def run_simulation(car_id='Car_1', duration=50):
    """Simulates a car driving and battery draining"""
    battery_level = 100.0
    
    print(f"Starting simulated car transmission for {car_id}...")
    print("=" * 50)
    
    for i in range(duration):
        timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
        distance = random.uniform(5.0, 100.0)
        battery_level -= random.uniform(0.1, 0.5)
        battery_level = max(0, battery_level)  # Don't go below 0
        
        success = insert_sensor_data(car_id, round(distance, 2), round(battery_level, 2))
        
        if success:
            print(f"[{timestamp}] {car_id} | Dist: {distance:.1f}cm | Bat: {battery_level:.1f}% | ✅ Saved to MySQL")
        else:
            print(f"[{timestamp}] {car_id} | ❌ Failed to save")
        
        time.sleep(1)
    
    print("=" * 50)
    print("Simulation complete")

if __name__ == "__main__":
    run_simulation()