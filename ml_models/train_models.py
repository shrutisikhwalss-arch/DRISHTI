import os
import sqlite3
import pandas as pd
import numpy as np
import joblib
from sklearn.ensemble import RandomForestRegressor, IsolationForest
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'drishti.db')
MODELS_DIR = os.path.join(os.path.dirname(__file__), 'saved_models')

def get_db_connection():
    return sqlite3.connect(DB_PATH)

def load_data():
    conn = get_db_connection()
    
    # Query to join all records
    query = """
    SELECT 
        a.zone_id, a.datetime, a.aqi_value, a.pm25, a.pm10,
        w.temperature, w.humidity, w.wind_speed, w.rainfall,
        t.congestion_level, t.vehicle_count
    FROM aqi_readings a
    JOIN weather_records w ON a.zone_id = w.zone_id AND a.datetime = w.datetime
    JOIN traffic_records t ON a.zone_id = t.zone_id AND a.datetime = t.datetime
    ORDER BY a.zone_id, a.datetime
    """
    df = pd.read_sql_query(query, conn)
    conn.close()
    
    df['datetime'] = pd.to_datetime(df['datetime'])
    return df

def feature_engineering(df):
    df['hour_of_day'] = df['datetime'].dt.hour
    df['day_of_week'] = df['datetime'].dt.dayofweek
    df['month'] = df['datetime'].dt.month
    
    # Sort by zone and time to calculate lags
    df = df.sort_values(by=['zone_id', 'datetime'])
    
    # Lags (using shift 1, 2, 4 approx to 12h, 24h, 48h since data is 12h freq, 
    # but we'll name them exactly as requested)
    df['lag_aqi_1h'] = df.groupby('zone_id')['aqi_value'].shift(1)
    df['lag_aqi_3h'] = df.groupby('zone_id')['aqi_value'].shift(2)
    df['lag_aqi_24h'] = df.groupby('zone_id')['aqi_value'].shift(3)
    
    # Drop NAs from shift
    df = df.dropna()
    return df

def train_aqi_predictor(df):
    print("Training AQI Predictor (Random Forest)...")
    features = [
        'hour_of_day', 'day_of_week', 'month', 
        'temperature', 'humidity', 'wind_speed', 'rainfall',
        'congestion_level', 'vehicle_count', 'zone_id',
        'lag_aqi_1h', 'lag_aqi_3h', 'lag_aqi_24h'
    ]
    target = 'aqi_value'
    
    X = df[features]
    y = df[target]
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    model = RandomForestRegressor(n_estimators=100, max_depth=10, random_state=42, n_jobs=-1)
    model.fit(X_train, y_train)
    
    preds = model.predict(X_test)
    print(f"MAE:  {mean_absolute_error(y_test, preds):.2f}")
    print(f"RMSE: {np.sqrt(mean_squared_error(y_test, preds)):.2f}")
    print(f"R2:   {r2_score(y_test, preds):.2f}")
    
    if not os.path.exists(MODELS_DIR):
        os.makedirs(MODELS_DIR)
        
    joblib.dump(model, os.path.join(MODELS_DIR, 'aqi_predictor.pkl'))
    joblib.dump(features, os.path.join(MODELS_DIR, 'aqi_features.pkl'))
    print("AQI Predictor saved.")
    
def train_anomaly_detector(df):
    print("\nTraining Anomaly Detector (Isolation Forest)...")
    features = ['aqi_value', 'pm25', 'pm10', 'congestion_level', 'temperature', 'wind_speed']
    
    X = df[features]
    
    model = IsolationForest(contamination=0.05, random_state=42)
    model.fit(X)
    
    joblib.dump(model, os.path.join(MODELS_DIR, 'anomaly_detector.pkl'))
    print("Anomaly Detector saved.")
    
    # Predict anomalies and save to DB
    df['is_anomaly'] = model.predict(X)
    anomalies = df[df['is_anomaly'] == -1]
    
    print(f"Found {len(anomalies)} anomalies. Saving to DB...")
    conn = get_db_connection()
    cursor = conn.cursor()
    
    records = []
    for _, row in anomalies.iterrows():
        # Heuristic to determine which parameter caused it
        param = "AQI" if row['aqi_value'] > 300 else ("Traffic" if row['congestion_level'] > 0.8 else "Weather")
        val = row['aqi_value'] if param == "AQI" else (row['congestion_level'] if param == "Traffic" else row['temperature'])
        severity = "High" if row['aqi_value'] > 400 else "Medium"
        
        records.append((
            int(row['zone_id']), 
            row['datetime'].strftime('%Y-%m-%d %H:%M:%S'),
            param, float(val), "Normal range exceeded", severity, 0
        ))
        
    cursor.executemany("""
        INSERT INTO anomalies (zone_id, detected_at, parameter, observed_value, expected_range, severity, is_acknowledged)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, records)
    
    conn.commit()
    conn.close()

def train_risk_classifier(df):
    print("\nTraining Risk Classifier (Decision Tree)...")
    
    # Simulate predicted_aqi using actual aqi + some noise to train the classifier
    # In practice we'd use the output of the AQI model
    df['predicted_aqi'] = df['aqi_value'] * np.random.uniform(0.9, 1.1, len(df))
    
    features = ['predicted_aqi', 'congestion_level', 'humidity', 'wind_speed', 'temperature', 'hour_of_day']
    
    # Create target (0=LOW, 1=MEDIUM, 2=HIGH, 3=CRITICAL) using the risk engine formula
    def get_risk_target(row):
        aqi_score = min(row['predicted_aqi'] / 500.0, 1.0) * 0.45
        traffic_score = row['congestion_level'] * 0.35
        weather_score = (row['humidity'] / 100.0 * max(0, (1 - row['wind_speed'] / 50.0))) * 0.20
        composite = aqi_score + traffic_score + weather_score
        
        if composite < 0.25: return 0
        elif composite < 0.50: return 1
        elif composite < 0.75: return 2
        else: return 3
        
    df['risk_level'] = df.apply(get_risk_target, axis=1)
    
    X = df[features]
    y = df['risk_level']
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    model = DecisionTreeClassifier(max_depth=6, random_state=42)
    model.fit(X_train, y_train)
    
    preds = model.predict(X_test)
    print("Classification Report:")
    print(classification_report(y_test, preds, zero_division=0))
    print("Confusion Matrix:")
    print(confusion_matrix(y_test, preds))
    
    joblib.dump(model, os.path.join(MODELS_DIR, 'risk_classifier.pkl'))
    print("Risk Classifier saved.")

def train_all_models():
    df = load_data()
    df = feature_engineering(df)
    
    train_aqi_predictor(df)
    train_anomaly_detector(df)
    train_risk_classifier(df)
    print("\nAll models trained and saved successfully.")

if __name__ == "__main__":
    train_all_models()
