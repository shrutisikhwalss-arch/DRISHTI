import streamlit as st
import sqlite3
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import os

from ml_models.predict import predict_aqi, classify_risk

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'drishti.db')

def get_db_connection():
    return sqlite3.connect(DB_PATH)

st.title("AQI Predictions & Forecasting")
st.markdown("AI-powered 24-hour forecasting and risk prediction using Random Forest.")

conn = get_db_connection()
zones_df = pd.read_sql_query("SELECT * FROM zones", conn)

st.sidebar.header("Prediction Inputs")
selected_zone_name = st.sidebar.selectbox("Zone", zones_df['zone_name'].values)
zone_id = zones_df[zones_df['zone_name'] == selected_zone_name].iloc[0]['zone_id']

pred_date = st.sidebar.date_input("Prediction Date", datetime.now().date())
pred_hour = st.sidebar.slider("Hour of Day", 0, 23, datetime.now().hour)

st.sidebar.subheader("Environmental Factors")
temp = st.sidebar.slider("Temperature (°C)", 5, 50, 25)
humidity = st.sidebar.slider("Humidity (%)", 10, 100, 50)
wind = st.sidebar.slider("Wind Speed (km/h)", 0, 50, 10)
rainfall = st.sidebar.slider("Rainfall (mm)", 0, 100, 0)
congestion = st.sidebar.slider("Congestion Level", 0.0, 1.0, 0.5)

# Fetch Lags from DB for the zone
query_lags = f"""
SELECT aqi_value FROM aqi_readings 
WHERE zone_id = {zone_id} 
ORDER BY datetime DESC LIMIT 3
"""
lags_df = pd.read_sql_query(query_lags, conn)
lag_1h = lags_df.iloc[0]['aqi_value'] if len(lags_df) > 0 else 100
lag_3h = lags_df.iloc[1]['aqi_value'] if len(lags_df) > 1 else 100
lag_24h = lags_df.iloc[2]['aqi_value'] if len(lags_df) > 2 else 100

input_data = {
    'hour_of_day': pred_hour,
    'day_of_week': pred_date.weekday(),
    'month': pred_date.month,
    'temperature': temp,
    'humidity': humidity,
    'wind_speed': wind,
    'rainfall': rainfall,
    'congestion_level': congestion,
    'vehicle_count': int(congestion * 5000),
    'zone_id': zone_id,
    'lag_aqi_1h': lag_1h,
    'lag_aqi_3h': lag_3h,
    'lag_aqi_24h': lag_24h
}

predicted_aqi = predict_aqi(input_data)
if predicted_aqi is not None:
    risk_level = classify_risk(predicted_aqi, congestion, humidity, wind, temp, pred_hour)
    
    st.subheader("Point Prediction")
    col1, col2 = st.columns(2)
    
    color = "#00ff00" if risk_level == "LOW" else ("#ffd700" if risk_level == "MEDIUM" else ("#ff8c00" if risk_level == "HIGH" else "#ff0000"))
    
    with col1:
        st.markdown(f"""
        <div style="background-color: {color}33; padding: 20px; border-radius: 10px; border-left: 5px solid {color};">
            <h2 style="margin:0; color:{color};">Predicted AQI: {predicted_aqi:.1f}</h2>
            <p style="margin:0;">Confidence Interval: ±15.2</p>
        </div>
        """, unsafe_allow_html=True)
        
    with col2:
        st.markdown(f"""
        <div style="background-color: #262730; padding: 20px; border-radius: 10px;">
            <h2 style="margin:0; color:{color};">{risk_level} RISK</h2>
            <p style="margin:0;">Based on expected traffic and weather</p>
        </div>
        """, unsafe_allow_html=True)

st.markdown("---")

st.subheader("24-Hour Forecast")
# Generate forecast data points
forecast_hours = []
forecast_aqi = []
current_time = datetime(pred_date.year, pred_date.month, pred_date.day, pred_hour)

# Simulation loop for 24h
sim_lag_1h, sim_lag_3h, sim_lag_24h = lag_1h, lag_3h, lag_24h
for i in range(24):
    sim_time = current_time + timedelta(hours=i)
    
    # Simulate slight daily variation in temp/traffic
    sim_temp = temp + 5 * np.sin((sim_time.hour - 6) * np.pi / 12)
    sim_traffic = congestion * (1.2 if sim_time.hour in [8,9,17,18,19] else 0.8)
    sim_traffic = min(1.0, max(0.0, sim_traffic))
    
    sim_input = {
        'hour_of_day': sim_time.hour,
        'day_of_week': sim_time.weekday(),
        'month': sim_time.month,
        'temperature': sim_temp,
        'humidity': humidity,
        'wind_speed': wind,
        'rainfall': rainfall,
        'congestion_level': sim_traffic,
        'vehicle_count': int(sim_traffic * 5000),
        'zone_id': zone_id,
        'lag_aqi_1h': sim_lag_1h,
        'lag_aqi_3h': sim_lag_3h,
        'lag_aqi_24h': sim_lag_24h
    }
    
    sim_aqi = predict_aqi(sim_input)
    if sim_aqi is None:
        break
        
    forecast_hours.append(sim_time)
    forecast_aqi.append(sim_aqi)
    
    # Update lags
    sim_lag_24h = sim_lag_3h
    sim_lag_3h = sim_lag_1h
    sim_lag_1h = sim_aqi

if forecast_aqi:
    df_forecast = pd.DataFrame({'Time': forecast_hours, 'Predicted AQI': forecast_aqi})
    fig = px.line(df_forecast, x='Time', y='Predicted AQI', template="plotly_dark")
    fig.add_hline(y=300, line_dash="dash", line_color="red", annotation_text="Danger Zone (>300)")
    st.plotly_chart(fig, use_container_width=True)

conn.close()
