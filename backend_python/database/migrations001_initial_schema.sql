-- Initial database schema for AI Self-Driving Car Project
-- Run this to set up the basic tables

-- Users table
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username VARCHAR(80) UNIQUE NOT NULL,
    password_hash VARCHAR(256) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_admin BOOLEAN DEFAULT FALSE
);

-- Sensor logs table
CREATE TABLE IF NOT EXISTS sensor_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sensor_type VARCHAR(50) NOT NULL,
    value REAL NOT NULL,
    unit VARCHAR(20),
    raw_data TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_sensor_type ON sensor_logs(sensor_type);
CREATE INDEX IF NOT EXISTS idx_sensor_timestamp ON sensor_logs(timestamp);

-- Insert default admin user (password: admin123 - change in production!)
INSERT OR IGNORE INTO users (username, password_hash, is_admin)
VALUES ('admin', 'pbkdf2:sha256:600000$...', TRUE);
