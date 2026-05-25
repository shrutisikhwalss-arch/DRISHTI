import streamlit as st
import os
import sqlite3
import pandas as pd
from datetime import datetime

# Page Configuration
st.set_page_config(
    page_title="DRISHTI — Delhi Urban Intelligence System",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Theme and Styling (Dark with Orange/Red accents)
st.markdown("""
<style>
    :root {
        --primary-color: #ff4b4b;
        --background-color: #0e1117;
        --secondary-background-color: #262730;
        --text-color: #fafafa;
    }
    
    .stApp {
        background-color: var(--background-color);
        color: var(--text-color);
    }
    
    .css-1d391kg {
        background-color: var(--secondary-background-color);
    }
    
    h1, h2, h3 {
        color: var(--primary-color) !important;
    }
    
    /* Risk level colors */
    .risk-critical { color: #ff0000; font-weight: bold; }
    .risk-high { color: #ff8c00; font-weight: bold; }
    .risk-medium { color: #ffd700; font-weight: bold; }
    .risk-low { color: #00ff00; font-weight: bold; }
    
</style>
""", unsafe_allow_html=True)

DB_PATH = os.path.join(os.path.dirname(__file__), 'database', 'drishti.db')
MODELS_DIR = os.path.join(os.path.dirname(__file__), 'ml_models', 'saved_models')

@st.cache_resource
def initialize_system():
    db_exists = os.path.exists(DB_PATH)
    models_exist = os.path.exists(os.path.join(MODELS_DIR, 'aqi_predictor.pkl'))
    
    if not db_exists or not models_exist:
        with st.spinner("First-time setup: Initializing DRISHTI System..."):
            if not db_exists:
                from database.db_setup import initialize_database
                initialize_database()
                
                from utils.data_loader import load_all_data
                load_all_data()
                
            if not models_exist:
                from ml_models.train_models import train_all_models
                train_all_models()
                
            from utils.risk_engine import compute_and_store_risk_scores
            compute_and_store_risk_scores()
            
        st.success("System initialized successfully!")

# Run initialization
initialize_system()

# Sidebar
#st.sidebar.image("https://via.placeholder.com/300x100.png?text=DRISHTI+LOGO", use_container_width=True)
st.sidebar.title("DRISHTI Settings")

# Database connection for sidebar data
def get_db_connection():
    return sqlite3.connect(DB_PATH)

conn = get_db_connection()
zones_df = pd.read_sql_query("SELECT * FROM zones", conn)
conn.close()

selected_zone = st.sidebar.selectbox(
    "Select Zone Focus",
    options=["All Zones"] + list(zones_df['zone_name'].values)
)

st.sidebar.markdown("---")
st.sidebar.markdown("### Date Range Filter")
start_date = st.sidebar.date_input("Start Date", value=datetime.now().date() - pd.Timedelta(days=7))
end_date = st.sidebar.date_input("End Date", value=datetime.now().date())

st.sidebar.markdown("---")
st.sidebar.caption(f"Data Freshness: **Live** (Last updated: {datetime.now().strftime('%H:%M:%S')})")

# Main Content
st.title("DRISHTI")
st.subheader("Delhi Real-time Intelligence System for Holistic Threat Insights")

st.markdown("""
Welcome to **DRISHTI**, an advanced urban intelligence dashboard for Delhi. 
Use the sidebar to navigate to different analytics modules:
- **1. Live Overview**: Real-time map, current AQI, and traffic metrics.
- **2. Predictions**: AI-powered 24-hour forecasting for AQI.
- **3. Anomaly Alerts**: Unsupervised detection of critical spikes.
- **4. Policy Simulator**: "What-If" scenarios for urban planning.
- **5. SQL Explorer**: Advanced data querying.
""")

if not os.path.exists(os.path.join(os.path.dirname(__file__), 'pages')):
    st.warning("Pages directory not found. Please create the required Streamlit pages.")
