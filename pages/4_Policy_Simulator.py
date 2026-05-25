import streamlit as st
import sqlite3
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import os

from ml_models.predict import predict_aqi, classify_risk

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'drishti.db')

def get_db_connection():
    return sqlite3.connect(DB_PATH)

st.title("Policy Simulator")
st.markdown("Simulate the impact of policy decisions on Delhi's air quality before implementing them.")

conn = get_db_connection()

# Current baseline data from DB
query_baseline = """
SELECT 
    z.zone_id, z.zone_name,
    (SELECT aqi_value FROM aqi_readings a WHERE a.zone_id = z.zone_id ORDER BY datetime DESC LIMIT 1) as aqi_value,
    (SELECT congestion_level FROM traffic_records t WHERE t.zone_id = z.zone_id ORDER BY datetime DESC LIMIT 1) as congestion,
    (SELECT temperature FROM weather_records w WHERE w.zone_id = z.zone_id ORDER BY datetime DESC LIMIT 1) as temp,
    (SELECT humidity FROM weather_records w WHERE w.zone_id = z.zone_id ORDER BY datetime DESC LIMIT 1) as humidity,
    (SELECT wind_speed FROM weather_records w WHERE w.zone_id = z.zone_id ORDER BY datetime DESC LIMIT 1) as wind_speed,
    (SELECT rainfall FROM weather_records w WHERE w.zone_id = z.zone_id ORDER BY datetime DESC LIMIT 1) as rainfall
FROM zones z
"""
baseline_df = pd.read_sql_query(query_baseline, conn)
zones_list = baseline_df['zone_name'].tolist()

st.sidebar.header("Scenario Presets")
preset = st.sidebar.selectbox("Select Scenario", [
    "Custom (Manual)",
    "Odd-Even Vehicle Rule",
    "Industrial Shutdown",
    "Heavy Rainfall Event",
    "Festival Season"
])

# Defaults based on preset
def_traffic_red = 0.0
def_wind_change = 0.0
def_rain_add = 0.0
def_industrial = 0.0
def_aqi_spike = 0.0

if preset == "Odd-Even Vehicle Rule":
    def_traffic_red = 40.0
elif preset == "Industrial Shutdown":
    def_traffic_red = 20.0
    def_industrial = -15.0 # represented as a direct AQI reduction in this simple model
elif preset == "Heavy Rainfall Event":
    def_rain_add = 30.0
    def_wind_change = 10.0
elif preset == "Festival Season":
    def_traffic_red = -50.0 # Increase traffic
    def_aqi_spike = 150.0

st.sidebar.header("Manual Controls")
target_zone = st.sidebar.selectbox("Target Zone", ["All Zones"] + zones_list)

traffic_reduction = st.sidebar.slider("Traffic Reduction (%)", -50, 80, int(def_traffic_red), help="Negative means increase in traffic")
wind_change = st.sidebar.slider("Wind Speed Change (km/h)", -10, 20, int(def_wind_change))
rain_added = st.sidebar.slider("Rainfall Added (mm)", 0, 50, int(def_rain_add))
industrial_change = st.sidebar.slider("Industrial Activity (%)", -50, 50, int(def_industrial))

if st.sidebar.button("Run Simulation", type="primary"):
    zones_to_sim = baseline_df if target_zone == "All Zones" else baseline_df[baseline_df['zone_name'] == target_zone]
    
    results = []
    
    for _, row in zones_to_sim.iterrows():
        zone_id = row['zone_id']
        base_aqi = row['aqi_value']
        base_traffic = row['congestion']
        
        # Modify features based on policy
        sim_traffic = max(0.0, min(1.0, base_traffic * (1 - traffic_reduction/100.0)))
        sim_wind = max(0.0, row['wind_speed'] + wind_change)
        sim_rain = row['rainfall'] + rain_added
        
        # Predict using ML Model
        input_data = {
            'hour_of_day': 12, # Standardized for sim
            'day_of_week': 2,
            'month': 10,
            'temperature': row['temp'],
            'humidity': row['humidity'],
            'wind_speed': sim_wind,
            'rainfall': sim_rain,
            'congestion_level': sim_traffic,
            'vehicle_count': int(sim_traffic * 5000),
            'zone_id': zone_id,
            'lag_aqi_1h': base_aqi,
            'lag_aqi_3h': base_aqi,
            'lag_aqi_24h': base_aqi
        }
        
        sim_aqi = predict_aqi(input_data)
        
        if sim_aqi is not None:
            # Apply direct heuristic modifiers that aren't in ML features directly
            sim_aqi = sim_aqi * (1 + industrial_change/100.0) + def_aqi_spike
            sim_aqi = max(10, min(500, sim_aqi))
            
            improvement_pct = ((base_aqi - sim_aqi) / base_aqi) * 100 if base_aqi > 0 else 0
            
            base_risk = classify_risk(base_aqi, base_traffic, row['humidity'], row['wind_speed'], row['temp'], 12)
            sim_risk = classify_risk(sim_aqi, sim_traffic, row['humidity'], sim_wind, row['temp'], 12)
            
            results.append({
                'zone_name': row['zone_name'],
                'zone_id': zone_id,
                'base_aqi': base_aqi,
                'sim_aqi': sim_aqi,
                'improvement': improvement_pct,
                'base_risk': base_risk,
                'sim_risk': sim_risk
            })
            
    if results:
        res_df = pd.DataFrame(results)
        
        avg_base = res_df['base_aqi'].mean()
        avg_sim = res_df['sim_aqi'].mean()
        avg_imp = res_df['improvement'].mean()
        
        col1, col2, col3 = st.columns(3)
        col1.metric("Avg AQI Before", f"{avg_base:.1f}")
        col2.metric("Avg AQI After", f"{avg_sim:.1f}", delta=f"{-avg_imp:.1f}%", delta_color="inverse")
        
        st.markdown("---")
        st.subheader("Zone-by-Zone Impact")
        
        fig = go.Figure()
        fig.add_trace(go.Bar(x=res_df['zone_name'], y=res_df['base_aqi'], name='Before', marker_color='gray'))
        fig.add_trace(go.Bar(x=res_df['zone_name'], y=res_df['sim_aqi'], name='After', marker_color='#ff4b4b'))
        fig.update_layout(barmode='group', template='plotly_dark')
        st.plotly_chart(fig, use_container_width=True)
        
        st.markdown("### Risk Level Changes")
        risk_cols = st.columns(len(res_df))
        for i, row in res_df.iterrows():
            with risk_cols[i % 5]: # Wrap roughly
                st.write(f"**{row['zone_name']}**")
                color_b = "red" if row['base_risk'] in ['HIGH', 'CRITICAL'] else "green"
                color_s = "red" if row['sim_risk'] in ['HIGH', 'CRITICAL'] else "green"
                st.markdown(f"<span style='color:{color_b}'>{row['base_risk']}</span> ➔ <span style='color:{color_s}'>{row['sim_risk']}</span>", unsafe_allow_html=True)
                st.markdown("<br>", unsafe_allow_html=True)
                
        # Generate insight text
        target_str = "across all zones" if target_zone == "All Zones" else f"in {target_zone}"
        insight = f"Implementing the **{preset}** scenario {target_str} is predicted to change AQI by **{avg_imp:.1f}%** on average."
        st.info(insight)
        
        # Save to DB
        cursor = conn.cursor()
        records_to_insert = []
        sim_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        for _, row in res_df.iterrows():
            records_to_insert.append((
                sim_time, preset, traffic_reduction, wind_change, rain_added,
                row['base_aqi'], row['sim_aqi'], row['improvement'], int(row['zone_id'])
            ))
            
        cursor.executemany("""
            INSERT INTO policy_simulations 
            (simulated_at, scenario_name, traffic_reduction_pct, wind_speed_change, rainfall_added, predicted_aqi_before, predicted_aqi_after, predicted_improvement_pct, zone_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, records_to_insert)
        conn.commit()

st.markdown("---")
st.subheader("Simulation History")
hist_df = pd.read_sql_query("""
    SELECT s.simulated_at, s.scenario_name, z.zone_name, s.predicted_aqi_before, s.predicted_aqi_after, s.predicted_improvement_pct
    FROM policy_simulations s
    JOIN zones z ON s.zone_id = z.zone_id
    ORDER BY s.sim_id DESC LIMIT 10
""", conn)
st.dataframe(hist_df, use_container_width=True)

conn.close()
