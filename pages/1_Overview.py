import streamlit as st
import sqlite3
import pandas as pd
import folium
from streamlit_folium import st_folium
import plotly.express as px
import os
import json

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'drishti.db')
RAW_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'raw')

def get_db_connection():
    return sqlite3.connect(DB_PATH)

st.title("Live Overview")
st.markdown("Real-time snapshot of Delhi's urban health metrics.")

conn = get_db_connection()

# Fetch latest risk scores and zones
query_risk = """
SELECT r.*, z.zone_name, z.lat, z.lng
FROM risk_scores r
JOIN zones z ON r.zone_id = z.zone_id
WHERE r.computed_at = (SELECT MAX(computed_at) FROM risk_scores)
"""
risk_df = pd.read_sql_query(query_risk, conn)

# Top Metrics
# 1. Avg Delhi AQI
query_aqi = "SELECT AVG(aqi_value) as avg_aqi FROM aqi_readings WHERE datetime = (SELECT MAX(datetime) FROM aqi_readings)"
avg_aqi = pd.read_sql_query(query_aqi, conn).iloc[0]['avg_aqi']

# 2. Most congested zone
query_traffic = """
SELECT z.zone_name, t.congestion_level 
FROM traffic_records t
JOIN zones z ON t.zone_id = z.zone_id
WHERE t.datetime = (SELECT MAX(datetime) FROM traffic_records)
ORDER BY t.congestion_level DESC LIMIT 1
"""
traffic_df = pd.read_sql_query(query_traffic, conn)
most_congested = traffic_df.iloc[0]['zone_name'] if not traffic_df.empty else "N/A"

# 3. Active anomalies count
query_anomalies = "SELECT COUNT(*) as count FROM anomalies WHERE is_acknowledged = 0"
anomalies_count = pd.read_sql_query(query_anomalies, conn).iloc[0]['count']

# 4. Zones at HIGH/CRITICAL risk
high_critical_count = len(risk_df[risk_df['risk_level'].isin(['HIGH', 'CRITICAL'])])

col1, col2, col3, col4 = st.columns(4)
aqi_color = "green" if avg_aqi < 100 else ("orange" if avg_aqi < 300 else "red")
col1.metric("Avg Delhi AQI", f"{avg_aqi:.1f}")
col2.metric("Most Congested", most_congested)
col3.metric("Active Anomalies", anomalies_count)
col4.metric("High/Critical Zones", high_critical_count)

st.markdown("---")

# Map
st.subheader("Delhi Risk Map")
m = folium.Map(location=[28.6139, 77.2090], zoom_start=11, tiles="CartoDB dark_matter")

# Load GeoJSON
geojson_path = os.path.join(RAW_DATA_DIR, 'delhi.geojson')
if os.path.exists(geojson_path):
    with open(geojson_path, 'r') as f:
        geojson_data = json.load(f)
    if geojson_data.get('features'):
        folium.GeoJson(geojson_data, style_function=lambda x: {'color': 'gray', 'fillOpacity': 0.1}).add_to(m)

# Markers
color_map = {'LOW': 'green', 'MEDIUM': 'orange', 'HIGH': 'darkorange', 'CRITICAL': 'red'}
for _, row in risk_df.iterrows():
    folium.CircleMarker(
        location=[row['lat'], row['lng']],
        radius=15,
        color=color_map.get(row['risk_level'], 'gray'),
        fill=True,
        fill_color=color_map.get(row['risk_level'], 'gray'),
        fill_opacity=0.7,
        popup=f"<b>{row['zone_name']}</b><br>AQI Score: {row['aqi_score']:.2f}<br>Traffic Score: {row['traffic_score']:.2f}<br>Risk: {row['risk_level']}"
    ).add_to(m)

st_folium(m, width=1200, height=500)

st.markdown("---")

col_chart1, col_chart2 = st.columns(2)

# AQI trend last 7 days
with col_chart1:
    st.subheader("AQI Trend (Last 7 Days)")
    query_trend = """
    SELECT z.zone_name, a.datetime, a.aqi_value
    FROM aqi_readings a
    JOIN zones z ON a.zone_id = z.zone_id
    WHERE a.datetime >= date('now', '-7 days')
    """
    trend_df = pd.read_sql_query(query_trend, conn)
    if not trend_df.empty:
        trend_df['datetime'] = pd.to_datetime(trend_df['datetime'])
        fig1 = px.line(trend_df, x='datetime', y='aqi_value', color='zone_name', template="plotly_dark")
        st.plotly_chart(fig1, use_container_width=True)

# Traffic congestion by zone (current)
with col_chart2:
    st.subheader("Current Traffic Congestion")
    if not traffic_df.empty:
        query_all_traffic = """
        SELECT z.zone_name, t.congestion_level 
        FROM traffic_records t
        JOIN zones z ON t.zone_id = z.zone_id
        WHERE t.datetime = (SELECT MAX(datetime) FROM traffic_records)
        """
        all_traffic = pd.read_sql_query(query_all_traffic, conn)
        fig2 = px.bar(all_traffic, x='zone_name', y='congestion_level', color='congestion_level', 
                      color_continuous_scale='Reds', template="plotly_dark")
        st.plotly_chart(fig2, use_container_width=True)

st.markdown("---")
st.subheader("Live Risk Score Table")
display_df = risk_df[['zone_name', 'aqi_score', 'traffic_score', 'weather_score', 'composite_score', 'risk_level']]
st.dataframe(display_df.style.applymap(lambda x: f"color: {color_map.get(x, 'white')}; font-weight: bold" if x in color_map else "", subset=['risk_level']), use_container_width=True)

conn.close()
