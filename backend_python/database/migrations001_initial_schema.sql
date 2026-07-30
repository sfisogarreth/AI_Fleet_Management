-- ============================================================
-- Migration 001: Foundation Schema
-- Run this FIRST to create the database from scratch.
-- ============================================================

-- Enable foreign key support (SQLite disables this by default!)
PRAGMA foreign_keys = ON;

-- -----------------------------------------------------------
-- Users: Who can log into the dashboard
-- -----------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username VARCHAR(80) UNIQUE NOT NULL,
    password_hash VARCHAR(256) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_admin BOOLEAN DEFAULT FALSE,

    -- Ensure username is never empty
    CHECK (length(trim(username)) > 0)
);

-- Fast lookup by username (login speed)
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);

-- -----------------------------------------------------------
-- Sensor Logs: Every reading from every sensor
-- -----------------------------------------------------------
CREATE TABLE IF NOT EXISTS sensor_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sensor_type VARCHAR(50) NOT NULL,
    value REAL NOT NULL,
    unit VARCHAR(20),
    raw_data TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Sanity checks: reject physically impossible values at the DB level
    CHECK (value > -999999 AND value < 999999)
);

-- Indexes for the two most common queries
CREATE INDEX IF NOT EXISTS idx_sensor_type ON sensor_logs(sensor_type);
CREATE INDEX IF NOT EXISTS idx_sensor_timestamp ON sensor_logs(timestamp);

-- Super-fast combined lookup
CREATE INDEX IF NOT EXISTS idx_sensor_type_timestamp ON sensor_logs(sensor_type, timestamp);

-- -----------------------------------------------------------
-- ML Predictions: What the AI thought it saw
-- -----------------------------------------------------------
CREATE TABLE IF NOT EXISTS ml_predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_type VARCHAR(50) NOT NULL,
    input_summary TEXT,
    prediction VARCHAR(100),
    confidence REAL,
    processing_time_ms REAL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Confidence must be a percentage (0.0 to 1.0) or NULL
    CHECK (confidence IS NULL OR (confidence >= 0.0 AND confidence <= 1.0))
);

CREATE INDEX IF NOT EXISTS idx_ml_model_type ON ml_predictions(model_type);
CREATE INDEX IF NOT EXISTS idx_ml_timestamp ON ml_predictions(timestamp);

-- -----------------------------------------------------------
-- Reports: PDFs and generated summaries
-- -----------------------------------------------------------
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_type VARCHAR(50) NOT NULL,
    file_path VARCHAR(500),
    parameters TEXT,
    generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    generated_by INTEGER,
    FOREIGN KEY (generated_by) REFERENCES users(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_report_type ON reports(report_type);

-- -----------------------------------------------------------
-- Auto-update trigger: keeps 'updated_at' style logic if we add those columns later
-- -----------------------------------------------------------
CREATE TRIGGER IF NOT EXISTS sensor_logs_auto_timestamp
AFTER INSERT ON sensor_logs
BEGIN
    -- Vacuum old data: if we have more than 50,000 sensor logs, delete oldest
    DELETE FROM sensor_logs WHERE id <= (SELECT MAX(id) - 50000 FROM sensor_logs);
END;