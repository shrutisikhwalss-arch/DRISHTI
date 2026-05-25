-- database/schema.sql
-- SQLite database schema for DRISHTI project

CREATE TABLE IF NOT EXISTS zones (
    zone_id INTEGER PRIMARY KEY,
    zone_name TEXT NOT NULL,
    lat REAL NOT NULL,
    lng REAL NOT NULL,
    area_type TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS aqi_readings (
    reading_id INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_id INTEGER,
    datetime TEXT NOT NULL,
    pm25 REAL,
    pm10 REAL,
    no2 REAL,
    co REAL,
    aqi_value REAL,
    aqi_category TEXT,
    FOREIGN KEY(zone_id) REFERENCES zones(zone_id)
);

CREATE TABLE IF NOT EXISTS weather_records (
    record_id INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_id INTEGER,
    datetime TEXT NOT NULL,
    temperature REAL,
    humidity REAL,
    wind_speed REAL,
    rainfall REAL,
    visibility REAL,
    FOREIGN KEY(zone_id) REFERENCES zones(zone_id)
);

CREATE TABLE IF NOT EXISTS traffic_records (
    traffic_id INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_id INTEGER,
    datetime TEXT NOT NULL,
    congestion_level REAL,
    vehicle_count INTEGER,
    avg_speed_kmh REAL,
    road_type TEXT,
    FOREIGN KEY(zone_id) REFERENCES zones(zone_id)
);

CREATE TABLE IF NOT EXISTS risk_scores (
    score_id INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_id INTEGER,
    computed_at TEXT NOT NULL,
    aqi_score REAL,
    traffic_score REAL,
    weather_score REAL,
    composite_score REAL,
    risk_level TEXT,
    FOREIGN KEY(zone_id) REFERENCES zones(zone_id)
);

CREATE TABLE IF NOT EXISTS anomalies (
    anomaly_id INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_id INTEGER,
    detected_at TEXT NOT NULL,
    parameter TEXT NOT NULL,
    observed_value REAL,
    expected_range TEXT,
    severity TEXT,
    is_acknowledged INTEGER DEFAULT 0,
    FOREIGN KEY(zone_id) REFERENCES zones(zone_id)
);

CREATE TABLE IF NOT EXISTS policy_simulations (
    sim_id INTEGER PRIMARY KEY AUTOINCREMENT,
    simulated_at TEXT NOT NULL,
    scenario_name TEXT NOT NULL,
    traffic_reduction_pct REAL,
    wind_speed_change REAL,
    rainfall_added REAL,
    predicted_aqi_before REAL,
    predicted_aqi_after REAL,
    predicted_improvement_pct REAL,
    zone_id INTEGER,
    FOREIGN KEY(zone_id) REFERENCES zones(zone_id)
);
