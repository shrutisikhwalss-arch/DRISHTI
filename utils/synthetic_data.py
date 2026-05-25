import os
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'raw')

def get_aqi_category(aqi):
    if aqi <= 50: return 'Good'
    elif aqi <= 100: return 'Satisfactory'
    elif aqi <= 200: return 'Moderate'
    elif aqi <= 300: return 'Poor'
    elif aqi <= 400: return 'Very Poor'
    else: return 'Severe'

def generate_synthetic_data(end_date=None, years=2):
    """
    Generates realistic synthetic data for 10 zones over specified years.
    Produces ~43,000 rows total across AQI, weather, and traffic.
    """
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        
    if end_date is None:
        end_date = datetime.now()
        
    start_date = end_date - timedelta(days=years*365)
    
    # Generate dates - 2 readings per day (every 12 hours, say 9AM and 9PM)
    dates = pd.date_range(start=start_date, end=end_date, freq='12h')
    
    zones = list(range(1, 11))
    
    # Create combinations of zones and dates
    # We will build dataframes zone by zone to incorporate area-specific patterns
    
    aqi_data = []
    weather_data = []
    traffic_data = []
    
    # Rough base stats for zones (1=residential, 8=industrial, 5=commercial, etc.)
    # Industrial/Commercial will have higher base pollution and traffic
    zone_base_aqi = {1: 100, 2: 120, 3: 150, 4: 140, 5: 180, 6: 110, 7: 115, 8: 250, 9: 190, 10: 160}
    zone_base_traffic = {1: 0.3, 2: 0.4, 3: 0.5, 4: 0.5, 5: 0.8, 6: 0.3, 7: 0.3, 8: 0.6, 9: 0.9, 10: 0.7}
    
    np.random.seed(42)
    
    for zone in zones:
        for dt in dates:
            hour = dt.hour
            month = dt.month
            
            # 1. Weather Data (Delhi climate)
            # Temp: High in May-Jun, Low in Dec-Jan
            temp_base = 25 + 15 * np.sin((month - 4) * np.pi / 6)
            temp = np.clip(np.random.normal(temp_base, 3), 5, 48)
            
            # Humidity: High in Jul-Aug (Monsoon)
            hum_base = 60 if month in [7,8] else 40
            humidity = np.clip(np.random.normal(hum_base, 10), 10, 100)
            
            # Wind: random but higher in summer
            wind = np.clip(np.random.normal(10, 5), 0, 50)
            
            # Rainfall: high in Jul-Aug
            rainfall = np.clip(np.random.normal(10 if month in [7,8] else 0, 15), 0, 100) if month in [7,8] else 0
            
            visibility = np.clip(10 - (humidity/20) + (wind/10), 0.5, 15)
            
            weather_data.append({
                'zone_id': zone, 'datetime': dt.strftime('%Y-%m-%d %H:%M:%S'),
                'temperature': temp, 'humidity': humidity, 'wind_speed': wind,
                'rainfall': rainfall, 'visibility': visibility
            })
            
            # 2. AQI Data
            # Seasonal: Worst in Oct-Feb, best in Jul-Aug
            seasonal_aqi_multiplier = 1.5 if month in [10, 11, 12, 1, 2] else (0.5 if month in [7,8] else 1.0)
            
            base_aqi = zone_base_aqi[zone] * seasonal_aqi_multiplier
            
            # Random anomalies (about 0.5% chance)
            is_anomaly = np.random.random() < 0.005
            if is_anomaly:
                base_aqi += np.random.uniform(100, 300)
                
            aqi_val = np.clip(np.random.normal(base_aqi, base_aqi*0.2), 20, 500)
            pm25 = aqi_val * 0.6
            pm10 = aqi_val * 0.8
            no2 = aqi_val * 0.15
            co = aqi_val * 0.05
            
            aqi_data.append({
                'zone_id': zone, 'datetime': dt.strftime('%Y-%m-%d %H:%M:%S'),
                'pm25': pm25, 'pm10': pm10, 'no2': no2, 'co': co,
                'aqi_value': aqi_val, 'aqi_category': get_aqi_category(aqi_val)
            })
            
            # 3. Traffic Data
            # Peak hours 8-10am and 5-8pm (9 and 21 are our hours, so both are peakish)
            is_peak = hour in [8, 9, 10, 17, 18, 19, 20, 21]
            day_of_week = dt.weekday()
            is_weekend = day_of_week >= 5
            
            traffic_mult = 1.3 if is_peak else 0.7
            if is_weekend: traffic_mult *= 0.6
            
            base_traffic = zone_base_traffic[zone] * traffic_mult
            
            # Traffic anomaly
            if np.random.random() < 0.005:
                base_traffic = min(1.0, base_traffic + 0.4)
                
            congestion = np.clip(np.random.normal(base_traffic, 0.1), 0.0, 1.0)
            vehicle_count = int(congestion * 5000 + np.random.randint(100, 500))
            avg_speed = np.clip(60 - (congestion * 50), 5, 60)
            
            road_type = 'Highway' if zone in [8, 9] else 'Arterial'
            
            traffic_data.append({
                'zone_id': zone, 'datetime': dt.strftime('%Y-%m-%d %H:%M:%S'),
                'congestion_level': congestion, 'vehicle_count': vehicle_count,
                'avg_speed_kmh': avg_speed, 'road_type': road_type
            })

    # Save to CSVs
    pd.DataFrame(aqi_data).to_csv(os.path.join(DATA_DIR, 'aqi_data.csv'), index=False)
    pd.DataFrame(weather_data).to_csv(os.path.join(DATA_DIR, 'weather_data.csv'), index=False)
    pd.DataFrame(traffic_data).to_csv(os.path.join(DATA_DIR, 'traffic_data.csv'), index=False)
    
    print(f"Synthetic data generated successfully at {DATA_DIR}")

if __name__ == "__main__":
    generate_synthetic_data()
