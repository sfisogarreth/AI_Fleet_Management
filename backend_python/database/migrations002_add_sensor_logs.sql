-- ============================================================
-- Migration 002: Sensor Log Enhancements
-- Adds GPS and car-state columns safely.
-- ============================================================

-- SQLite can be picky about ALTER TABLE. We wrap each in a safety check.

-- Add latitude (GPS) if not already there
SELECT CASE
    WHEN NOT EXISTS (
        SELECT 1 FROM pragma_table_info('sensor_logs') WHERE name = 'latitude'
    )
    THEN (ALTER TABLE sensor_logs ADD COLUMN latitude REAL)
END;

-- Add longitude (GPS) if not already there
SELECT CASE
    WHEN NOT EXISTS (
        SELECT 1 FROM pragma_table_info('sensor_logs') WHERE name = 'longitude'
    )
    THEN (ALTER TABLE sensor_logs ADD COLUMN longitude REAL)
END;

-- Add car speed snapshot (denormalized for fast queries)
SELECT CASE
    WHEN NOT EXISTS (
        SELECT 1 FROM pragma_table_info('sensor_logs') WHERE name = 'car_speed'
    )
    THEN (ALTER TABLE sensor_logs ADD COLUMN car_speed REAL DEFAULT 0.0)
END;

-- Add car steering snapshot
SELECT CASE
    WHEN NOT EXISTS (
        SELECT 1 FROM pragma_table_info('sensor_logs') WHERE name = 'car_steering'
    )
    THEN (ALTER TABLE sensor_logs ADD COLUMN car_steering REAL DEFAULT 0.0)
END;

-- -----------------------------------------------------------
-- View: Real-time sensor summary (safe to recreate)
-- -----------------------------------------------------------
DROP VIEW IF EXISTS sensor_summary;

CREATE VIEW sensor_summary AS
SELECT
    sensor_type,
    COUNT(*) as total_readings,
    ROUND(AVG(value), 3) as avg_value,
    ROUND(MIN(value), 3) as min_value,
    ROUND(MAX(value), 3) as max_value,
    MAX(timestamp) as last_reading
FROM sensor_logs
GROUP BY sensor_type;