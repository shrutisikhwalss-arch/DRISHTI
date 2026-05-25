import streamlit as st
import sqlite3
import pandas as pd
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'database', 'drishti.db')

def get_db_connection():
    return sqlite3.connect(DB_PATH)

st.title("SQL Explorer")
st.markdown("Advanced analytical queries demonstrating SQLite capabilities including Window Functions, CTEs, and complex JOINs.")

queries = {
    "Top 5 Most Polluted Zones This Week": """
SELECT z.zone_name, ROUND(AVG(a.aqi_value), 2) as avg_aqi, MAX(a.aqi_value) as peak_aqi
FROM aqi_readings a
JOIN zones z ON a.zone_id = z.zone_id
WHERE a.datetime >= date('now', '-7 days')
GROUP BY z.zone_id
ORDER BY avg_aqi DESC
LIMIT 5;
    """,
    "Peak Traffic Hours by Zone (Window Function)": """
WITH RankedTraffic AS (
    SELECT 
        z.zone_name, 
        strftime('%H', t.datetime) as hour,
        AVG(t.congestion_level) as avg_congestion,
        RANK() OVER (PARTITION BY z.zone_id ORDER BY AVG(t.congestion_level) DESC) as rank
    FROM traffic_records t
    JOIN zones z ON t.zone_id = z.zone_id
    GROUP BY z.zone_id, hour
)
SELECT zone_name, hour, ROUND(avg_congestion, 2) as peak_congestion_level
FROM RankedTraffic
WHERE rank = 1
ORDER BY zone_name;
    """,
    "AQI vs Weather Correlation Summary": """
SELECT 
    CASE 
        WHEN w.temperature > 35 THEN 'Hot (>35C)'
        WHEN w.temperature > 20 THEN 'Moderate (20-35C)'
        ELSE 'Cold (<20C)'
    END as temp_range,
    ROUND(AVG(a.aqi_value), 2) as avg_aqi,
    ROUND(AVG(w.wind_speed), 2) as avg_wind_speed
FROM aqi_readings a
JOIN weather_records w ON a.zone_id = w.zone_id AND a.datetime = w.datetime
GROUP BY temp_range
ORDER BY avg_aqi DESC;
    """,
    "Anomaly Frequency by Zone and Severity": """
SELECT 
    z.zone_name,
    SUM(CASE WHEN a.severity = 'High' THEN 1 ELSE 0 END) as high_severity,
    SUM(CASE WHEN a.severity = 'Medium' THEN 1 ELSE 0 END) as medium_severity,
    SUM(CASE WHEN a.severity = 'Low' THEN 1 ELSE 0 END) as low_severity,
    COUNT(*) as total_anomalies
FROM anomalies a
JOIN zones z ON a.zone_id = z.zone_id
GROUP BY z.zone_id
ORDER BY total_anomalies DESC;
    """,
    "Zone Risk Score Rankings with CTE": """
WITH LatestScores AS (
    SELECT 
        zone_id, 
        composite_score, 
        risk_level,
        ROW_NUMBER() OVER(PARTITION BY zone_id ORDER BY computed_at DESC) as rn
    FROM risk_scores
)
SELECT 
    z.zone_name, 
    ls.composite_score, 
    ls.risk_level,
    RANK() OVER(ORDER BY ls.composite_score DESC) as city_rank
FROM LatestScores ls
JOIN zones z ON ls.zone_id = z.zone_id
WHERE ls.rn = 1;
    """,
    "Monthly AQI Trend with LAG Comparison": """
WITH MonthlyAvg AS (
    SELECT 
        strftime('%Y-%m', datetime) as month,
        AVG(aqi_value) as avg_aqi
    FROM aqi_readings
    GROUP BY month
)
SELECT 
    month,
    ROUND(avg_aqi, 2) as current_month_aqi,
    ROUND(LAG(avg_aqi, 1) OVER (ORDER BY month), 2) as prev_month_aqi,
    ROUND(((avg_aqi - LAG(avg_aqi, 1) OVER (ORDER BY month)) / LAG(avg_aqi, 1) OVER (ORDER BY month)) * 100, 2) as pct_change
FROM MonthlyAvg
ORDER BY month DESC
LIMIT 12;
    """,
    "Hours Where AQI and Traffic Both Critical": """
SELECT 
    z.zone_name,
    a.datetime,
    ROUND(a.aqi_value, 2) as aqi,
    ROUND(t.congestion_level, 2) as traffic
FROM aqi_readings a
JOIN traffic_records t ON a.zone_id = t.zone_id AND a.datetime = t.datetime
JOIN zones z ON a.zone_id = z.zone_id
WHERE a.aqi_value > 300 AND t.congestion_level > 0.8
ORDER BY a.datetime DESC
LIMIT 20;
    """,
    "Best and Worst Air Quality Days This Month": """
WITH DailyAQI AS (
    SELECT 
        date(datetime) as day,
        AVG(aqi_value) as avg_aqi
    FROM aqi_readings
    WHERE strftime('%Y-%m', datetime) = strftime('%Y-%m', 'now')
    GROUP BY day
)
SELECT 
    'Worst Day' as category, day, ROUND(avg_aqi, 2) as aqi
FROM DailyAQI ORDER BY avg_aqi DESC LIMIT 1
UNION ALL
SELECT 
    'Best Day' as category, day, ROUND(avg_aqi, 2) as aqi
FROM DailyAQI ORDER BY avg_aqi ASC LIMIT 1;
    """
}

selected_query_name = st.selectbox("Select a Prebuilt Query", list(queries.keys()))

st.markdown("### SQL Code")
st.code(queries[selected_query_name], language='sql')

st.markdown("### Custom Execution")
custom_sql = st.text_area("Edit or write your own SQL query:", value=queries[selected_query_name].strip(), height=200)

if st.button("Run Query", type="primary"):
    try:
        conn = get_db_connection()
        result_df = pd.read_sql_query(custom_sql, conn)
        conn.close()
        
        st.success("Query executed successfully.")
        st.dataframe(result_df, use_container_width=True)
        
        csv = result_df.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="Download Results as CSV",
            data=csv,
            file_name='query_results.csv',
            mime='text/csv',
        )
        
    except Exception as e:
        st.error(f"Error executing query: {e}")
