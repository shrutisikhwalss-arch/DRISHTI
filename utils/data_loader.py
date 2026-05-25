import os
import pandas as pd
import sqlite3
import json

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'drishti.db')
RAW_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'raw')

def get_db_connection():
    return sqlite3.connect(DB_PATH)

def ingest_csv_to_table(csv_filename, table_name, expected_columns):
    """
    Reads CSV, normalizes column names via fuzzy logic/lower casing,
    and inserts into SQLite table.
    """
    file_path = os.path.join(RAW_DATA_DIR, csv_filename)
    if not os.path.exists(file_path):
        print(f"File {csv_filename} not found.")
        return False
        
    try:
        df = pd.read_csv(file_path)
        
        # Fuzzy matching: lowercase and replace spaces/dots
        df.columns = [col.lower().replace('.', '').replace(' ', '_').replace('pm_2_5', 'pm25') for col in df.columns]
        
        # Filter only expected columns that exist in the dataframe
        available_cols = [col for col in expected_columns if col in df.columns]
        df = df[available_cols]
        
        # Load into DB
        conn = get_db_connection()
        df.to_sql(table_name, conn, if_exists='append', index=False)
        conn.close()
        print(f"Successfully ingested {csv_filename} into {table_name}")
        return True
    except Exception as e:
        print(f"Error ingesting {csv_filename}: {e}")
        return False

def create_mock_geojson():
    geojson_path = os.path.join(RAW_DATA_DIR, 'delhi.geojson')
    if not os.path.exists(geojson_path):
        mock_geojson = {"type": "FeatureCollection", "features": []}
        with open(geojson_path, 'w') as f:
            json.dump(mock_geojson, f)

def load_all_data():
    """
    Attempts to load data from raw CSVs. 
    If CSVs are missing, triggers synthetic_data generator.
    """
    if not os.path.exists(RAW_DATA_DIR):
        os.makedirs(RAW_DATA_DIR)
        
    files_exist = (os.path.exists(os.path.join(RAW_DATA_DIR, 'aqi_data.csv')) and
                   os.path.exists(os.path.join(RAW_DATA_DIR, 'weather_data.csv')) and
                   os.path.exists(os.path.join(RAW_DATA_DIR, 'traffic_data.csv')))
                   
    if not files_exist:
        print("Raw data files missing. Generating synthetic data...")
        from utils.synthetic_data import generate_synthetic_data
        generate_synthetic_data()
        
    create_mock_geojson()

    # Clear existing data before load to avoid duplicates for now, 
    # or just assume it's empty. Let's check.
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM aqi_readings")
    if c.fetchone()[0] > 0:
        print("Data already exists in database. Skipping ingestion.")
        conn.close()
        return
    conn.close()

    print("Ingesting data into database...")
    ingest_csv_to_table('aqi_data.csv', 'aqi_readings', ['zone_id', 'datetime', 'pm25', 'pm10', 'no2', 'co', 'aqi_value', 'aqi_category'])
    ingest_csv_to_table('weather_data.csv', 'weather_records', ['zone_id', 'datetime', 'temperature', 'humidity', 'wind_speed', 'rainfall', 'visibility'])
    ingest_csv_to_table('traffic_data.csv', 'traffic_records', ['zone_id', 'datetime', 'congestion_level', 'vehicle_count', 'avg_speed_kmh', 'road_type'])
    print("Data ingestion complete.")

if __name__ == "__main__":
    load_all_data()
