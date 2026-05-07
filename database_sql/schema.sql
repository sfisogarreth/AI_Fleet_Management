-- ============================================
-- AI Fleet Management - Database Schema
-- Run this in MySQL Workbench first
-- ============================================

CREATE DATABASE IF NOT EXISTS fleet_db;
USE fleet_db;

-- --------------------------------------------
-- 1. Cars Table - Fleet vehicles
-- --------------------------------------------
CREATE TABLE IF NOT EXISTS Cars (
    car_id VARCHAR(20) PRIMARY KEY,
    car_name VARCHAR(50) NOT NULL,
    status ENUM('active','charging','maintenance','offline') DEFAULT 'offline',
    total_distance DECIMAL(10,2) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- --------------------------------------------
-- 2. SensorLogs Table - All sensor readings
-- --------------------------------------------
CREATE TABLE IF NOT EXISTS SensorLogs (
    log_id INT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    car_id VARCHAR(20),
    distance_cm DECIMAL(6,2),
    battery_percent DECIMAL(5,2),
    FOREIGN KEY (car_id) REFERENCES Cars(car_id)
);

-- --------------------------------------------
-- 3. Users Table - Login/Security
-- --------------------------------------------
CREATE TABLE IF NOT EXISTS Users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('admin','operator') DEFAULT 'operator',
    last_login DATETIME,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- --------------------------------------------
-- 4. MaintenancePredictions Table - AI output
-- --------------------------------------------
CREATE TABLE IF NOT EXISTS MaintenancePredictions (
    prediction_id INT AUTO_INCREMENT PRIMARY KEY,
    car_id VARCHAR(20),
    predicted_failure_minutes INT,
    confidence_score DECIMAL(5,2),
    recommended_action VARCHAR(255),
    generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (car_id) REFERENCES Cars(car_id)
);

-- --------------------------------------------
-- 5. AuditLogs Table - Security tracking
-- --------------------------------------------
CREATE TABLE IF NOT EXISTS AuditLogs (
    audit_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    action VARCHAR(255),
    ip_address VARCHAR(45),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES Users(user_id)
);