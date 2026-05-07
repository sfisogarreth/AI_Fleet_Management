# backend_python/config.py
# All settings in one place — change once, works everywhere

# MySQL Database Settings
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',           # Change if your MySQL username is different
    'password': 'your_mysql_password_here',  # <-- CHANGE THIS TO YOUR PASSWORD
    'database': 'fleet_db'
}

# Backend API Settings (the brain)
API_HOST = '0.0.0.0'
API_PORT = 5000

# Arduino/Serial Settings (for when hardware arrives)
SERIAL_PORT = 'COM3'      # Windows: COM3, Linux: /dev/ttyUSB0
SERIAL_BAUD = 9600

# Frontend URL
FRONTEND_URL = 'http://localhost:5001'