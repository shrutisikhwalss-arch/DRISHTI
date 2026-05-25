import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'drishti.db')
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), 'schema.sql')

# Initial zones data
ZONES_DATA = [
    (1, 'North Delhi', 28.7041, 77.1025, 'residential'),
    (2, 'South Delhi', 28.4962, 77.2581, 'residential'),
    (3, 'East Delhi', 28.6274, 77.2974, 'mixed'),
    (4, 'West Delhi', 28.6508, 77.0862, 'mixed'),
    (5, 'Central Delhi', 28.6499, 77.2173, 'commercial'),
    (6, 'Dwarka', 28.5921, 77.0460, 'residential'),
    (7, 'Rohini', 28.7291, 77.1264, 'residential'),
    (8, 'Noida Border', 28.5833, 77.3167, 'industrial'),
    (9, 'Gurugram Border', 28.4900, 77.0900, 'commercial'),
    (10, 'New Delhi', 28.6139, 77.2090, 'mixed')
]

def initialize_database():
    """
    Initializes the DRISHTI SQLite database.
    Creates tables from schema.sql and populates the zones table if empty.
    """
    # Create tables
    with open(SCHEMA_PATH, 'r') as f:
        schema_sql = f.read()

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Execute the schema
    cursor.executescript(schema_sql)
    
    # Check if zones table is already populated
    cursor.execute("SELECT COUNT(*) FROM zones")
    count = cursor.fetchone()[0]
    
    if count == 0:
        cursor.executemany(
            "INSERT INTO zones (zone_id, zone_name, lat, lng, area_type) VALUES (?, ?, ?, ?, ?)",
            ZONES_DATA
        )
        print("Zones table populated with initial data.")
    else:
        print("Zones table already contains data.")

    conn.commit()
    conn.close()
    print("Database initialized successfully at", DB_PATH)

if __name__ == "__main__":
    initialize_database()
