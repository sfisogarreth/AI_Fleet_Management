-- Migration 002: Add sensor_logs enhancements
-- Add columns for enhanced sensor tracking

ALTER TABLE sensor_logs ADD COLUMN latitude REAL;
ALTER TABLE sensor_logs ADD COLUMN longitude REAL;
ALTER TABLE sensor_logs ADD COLUMN car_speed REAL;
ALTER TABLE sensor_logs ADD COLUMN car_steering REAL;

-- Add a view for recent sensor summary
CREATE VIEW IF NOT EXISTS sensor_summary AS
SELECT
    sensor_type,
    COUNT(*) as total_readings,
    AVG(value) as avg_value,
    MIN(value) as min_value,
    MAX(value) as max_value,
    MAX(timestamp) as last_reading
FROM sensor_logs
GROUP BY sensor_type;
