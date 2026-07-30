-- ============================================================
-- Migration 003: ML Predictions & Reports Archive
-- ============================================================

-- -----------------------------------------------------------
-- ML Predictions: The AI's memory
-- -----------------------------------------------------------
CREATE TABLE IF NOT EXISTS ml_predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_type VARCHAR(50) NOT NULL,
    input_summary TEXT CHECK (length(COALESCE(input_summary, '')) <= 10000),
    prediction VARCHAR(100),
    confidence REAL CHECK (confidence >= 0.0 AND confidence <= 1.0),
    processing_time_ms REAL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Optional: link to the sensor reading that triggered this prediction
    triggered_by_sensor_log INTEGER,
    FOREIGN KEY (triggered_by_sensor_log) REFERENCES sensor_logs(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_ml_model_type ON ml_predictions(model_type);
CREATE INDEX IF NOT EXISTS idx_ml_timestamp ON ml_predictions(timestamp);

-- Combined index for "show me recent color_classifier predictions"
CREATE INDEX IF NOT EXISTS idx_ml_model_time ON ml_predictions(model_type, timestamp);

-- -----------------------------------------------------------
-- Reports: Generated PDFs / summaries
-- -----------------------------------------------------------
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_type VARCHAR(50) NOT NULL,
    file_path VARCHAR(500) CHECK (file_path LIKE '%.%'),  -- Must look like a file
    parameters TEXT CHECK (length(COALESCE(parameters, '')) <= 5000),
    generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    generated_by INTEGER,
    FOREIGN KEY (generated_by) REFERENCES users(id) ON DELETE SET NULL,

    -- Prevent duplicate reports of the same type within 1 minute (optional safety)
    UNIQUE(report_type, generated_at)
);

CREATE INDEX IF NOT EXISTS idx_report_type ON reports(report_type);
CREATE INDEX IF NOT EXISTS idx_report_generated_at ON reports(generated_at);