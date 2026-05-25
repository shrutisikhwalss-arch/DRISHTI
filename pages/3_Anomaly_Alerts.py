import streamlit as st
import sqlite3
import pandas as pd
import plotly.express as px
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'drishti.db')

def get_db_connection():
    return sqlite3.connect(DB_PATH)

st.title("Anomaly Alerts")
st.markdown("Unsupervised detection of unusual pollution or traffic events.")

conn = get_db_connection()

# Handle Acknowledgement
if 'ack_id' in st.session_state:
    cursor = conn.cursor()
    cursor.execute("UPDATE anomalies SET is_acknowledged = 1 WHERE anomaly_id = ?", (st.session_state.ack_id,))
    conn.commit()
    del st.session_state.ack_id
    st.success("Anomaly acknowledged.")

# Metrics
query_stats = """
SELECT 
    COUNT(*) as total,
    SUM(CASE WHEN severity = 'High' THEN 1 ELSE 0 END) as high_sev,
    COUNT(DISTINCT zone_id) as zones_affected
FROM anomalies
WHERE detected_at >= date('now', '-7 days')
"""
stats_df = pd.read_sql_query(query_stats, conn)
total_anomalies = stats_df.iloc[0]['total']
high_sev = stats_df.iloc[0]['high_sev']
zones_affected = stats_df.iloc[0]['zones_affected']

col1, col2, col3 = st.columns(3)
col1.metric("Anomalies This Week", total_anomalies)
col2.metric("High Severity", high_sev)
col3.metric("Zones Affected", zones_affected)

st.markdown("---")

# Filters
st.sidebar.header("Filter Alerts")
zones_df = pd.read_sql_query("SELECT * FROM zones", conn)
selected_zones = st.sidebar.multiselect("Zones", zones_df['zone_name'].values, default=zones_df['zone_name'].values)
severity_filter = st.sidebar.multiselect("Severity", ["Low", "Medium", "High"], default=["Medium", "High"])
param_filter = st.sidebar.multiselect("Parameter", ["AQI", "Traffic", "Weather"], default=["AQI", "Traffic", "Weather"])

zone_ids = zones_df[zones_df['zone_name'].isin(selected_zones)]['zone_id'].tolist()
zone_ids_str = ','.join(map(str, zone_ids)) if zone_ids else '0'
sev_str = "','".join(severity_filter)
param_str = "','".join(param_filter)

# Table
query_table = f"""
SELECT a.anomaly_id, z.zone_name, a.detected_at, a.parameter, a.observed_value, a.severity, a.is_acknowledged
FROM anomalies a
JOIN zones z ON a.zone_id = z.zone_id
WHERE a.zone_id IN ({zone_ids_str})
AND a.severity IN ('{sev_str}')
AND a.parameter IN ('{param_str}')
ORDER BY a.detected_at DESC
LIMIT 100
"""
anomalies_df = pd.read_sql_query(query_table, conn)

st.subheader("Recent Alerts")

if not anomalies_df.empty:
    for _, row in anomalies_df.iterrows():
        color = "red" if row['severity'] == "High" else "orange"
        ack_text = "Acknowledged" if row['is_acknowledged'] else "Active"
        ack_color = "gray" if row['is_acknowledged'] else color
        
        with st.container():
            col_a, col_b, col_c, col_d, col_e = st.columns([1, 2, 2, 1, 1])
            col_a.markdown(f"<span style='color:{color}; font-weight:bold;'>{row['severity']}</span>", unsafe_allow_html=True)
            col_b.write(f"{row['zone_name']}")
            col_c.write(f"{row['parameter']}: {row['observed_value']:.1f}")
            col_d.markdown(f"<span style='color:{ack_color}'>{ack_text}</span>", unsafe_allow_html=True)
            if not row['is_acknowledged']:
                if col_e.button("Ack", key=f"ack_{row['anomaly_id']}"):
                    st.session_state.ack_id = row['anomaly_id']
                    st.experimental_rerun()
            st.markdown("<hr style='margin:0px;'/>", unsafe_allow_html=True)
else:
    st.info("No anomalies found matching criteria.")

st.markdown("---")

# Scatter Plot
st.subheader("AQI Scatter & Anomalies")
query_aqi = "SELECT z.zone_name, a.datetime, a.aqi_value FROM aqi_readings a JOIN zones z ON a.zone_id = z.zone_id WHERE a.datetime >= date('now', '-7 days')"
aqi_df = pd.read_sql_query(query_aqi, conn)

query_aqi_anom = "SELECT z.zone_name, a.detected_at as datetime, a.observed_value as aqi_value FROM anomalies a JOIN zones z ON a.zone_id = z.zone_id WHERE a.parameter = 'AQI' AND a.detected_at >= date('now', '-7 days')"
anom_df = pd.read_sql_query(query_aqi_anom, conn)

if not aqi_df.empty:
    aqi_df['datetime'] = pd.to_datetime(aqi_df['datetime'])
    fig = px.scatter(aqi_df, x='datetime', y='aqi_value', color='zone_name', template="plotly_dark", opacity=0.3)
    
    if not anom_df.empty:
        anom_df['datetime'] = pd.to_datetime(anom_df['datetime'])
        fig.add_scatter(x=anom_df['datetime'], y=anom_df['aqi_value'], mode='markers', 
                        marker=dict(color='red', size=12, symbol='x'), name='Anomalies')
                        
    st.plotly_chart(fig, use_container_width=True)

# Heatmap
st.subheader("Anomaly Heatmap (Zone x Hour)")
query_hm = """
SELECT z.zone_name, strftime('%H', a.detected_at) as hour, COUNT(*) as freq
FROM anomalies a
JOIN zones z ON a.zone_id = z.zone_id
GROUP BY z.zone_name, hour
"""
hm_df = pd.read_sql_query(query_hm, conn)
if not hm_df.empty:
    hm_pivot = hm_df.pivot(index='zone_name', columns='hour', values='freq').fillna(0)
    fig2 = px.imshow(hm_pivot, text_auto=True, color_continuous_scale='Reds', aspect="auto", template="plotly_dark")
    st.plotly_chart(fig2, use_container_width=True)

conn.close()
