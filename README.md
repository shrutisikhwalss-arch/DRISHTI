# DRISHTI — Delhi Real-time Intelligence System for Holistic Threat Insights

**Team:** SmartCityVerse — Advanced Module

DRISHTI is an advanced urban intelligence system designed for Delhi. It monitors, predicts, and analyzes Air Quality Index (AQI), traffic congestion, and weather patterns across 10 major zones in the city.

## Project Features
- **Live Overview:** Real-time map displaying risk levels across Delhi.
- **Predictions:** Machine learning-powered 24-hour AQI forecasts using Random Forest Regressor.
- **Anomaly Alerts:** Unsupervised anomaly detection (Isolation Forest) for pollution and traffic spikes.
- **Policy Simulator:** "What-If" simulation engine to test the impact of policies like the Odd-Even rule on AQI.
- **SQL Explorer:** Interactive demonstration of complex SQLite analytical queries.

## Tech Stack
- Python
- SQLite (via sqlite3 + SQLAlchemy)
- Scikit-learn
- Streamlit
- Pandas
- Plotly Express
- Folium + streamlit-folium
- Joblib

## Installation & Setup

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the application:**
   ```bash
   streamlit run app.py
   ```
   
   *Note: On first launch, the app will automatically generate synthetic data, initialize the SQLite database, train the ML models, and calculate initial risk scores.*

## Data Sources
Place any real CSV data files in the `data/raw/` directory:
- `aqi_data.csv`
- `weather_data.csv`
- `traffic_data.csv`

If these files are missing, the system will gracefully fall back to a built-in synthetic data generator.

---
*No external APIs or cloud services are used in this project.*
