import sqlite3
import os
from datetime import datetime
import pandas as pd

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'drishti.db')

def get_db_connection():
    return sqlite3.connect(DB_PATH)

def normalize(value, min_val, max_val):
    if value < min_val: return 0.0
    if value > max_val: return 1.0
    return (value - min_val) / (max_val - min_val)

def calculate_risk_level(composite_score):
    if composite_score < 0.25:
        return 'LOW'
    elif composite_score < 0.50:
        return 'MEDIUM'
    elif composite_score < 0.75:
        return 'HIGH'
    else:
        return 'CRITICAL'

def compute_and_store_risk_scores():
    """
    Computes composite risk scores for all zones using latest data.
    Stores the results in the risk_scores table.
    """
    conn = get_db_connection()
    
    # Get latest data per zone using Pandas
    query = """
    SELECT 
        z.zone_id,
        (SELECT aqi_value FROM aqi_readings a WHERE a.zone_id = z.zone_id ORDER BY datetime DESC LIMIT 1) as aqi_value,
        (SELECT congestion_level FROM traffic_records t WHERE t.zone_id = z.zone_id ORDER BY datetime DESC LIMIT 1) as congestion_level,
        (SELECT humidity FROM weather_records w WHERE w.zone_id = z.zone_id ORDER BY datetime DESC LIMIT 1) as humidity,
        (SELECT wind_speed FROM weather_records w WHERE w.zone_id = z.zone_id ORDER BY datetime DESC LIMIT 1) as wind_speed
    FROM zones z
    """
    
    df = pd.read_sql_query(query, conn)
    
    computed_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    scores_to_insert = []
    
    for _, row in df.iterrows():
        zone_id = row['zone_id']
        aqi = row['aqi_value'] if pd.notna(row['aqi_value']) else 50
        congestion = row['congestion_level'] if pd.notna(row['congestion_level']) else 0.0
        humidity = row['humidity'] if pd.notna(row['humidity']) else 50
        wind = row['wind_speed'] if pd.notna(row['wind_speed']) else 10
        
        aqi_score = normalize(aqi, 0, 500) * 0.45
        traffic_score = congestion * 0.35
        weather_score = (humidity / 100.0 * max(0, (1 - wind / 50.0))) * 0.20
        
        composite = aqi_score + traffic_score + weather_score
        risk_level = calculate_risk_level(composite)
        
        scores_to_insert.append((
            int(zone_id), computed_at, float(aqi_score), float(traffic_score), 
            float(weather_score), float(composite), risk_level
        ))
        
    cursor = conn.cursor()
    cursor.executemany("""
        INSERT INTO risk_scores 
        (zone_id, computed_at, aqi_score, traffic_score, weather_score, composite_score, risk_level) 
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, scores_to_insert)
    
    conn.commit()
    conn.close()
    
    return True

if __name__ == "__main__":
    compute_and_store_risk_scores()
    print("Risk scores computed and stored successfully.")
