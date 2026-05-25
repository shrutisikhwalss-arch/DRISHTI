import os
import joblib
import pandas as pd
import numpy as np

MODELS_DIR = os.path.join(os.path.dirname(__file__), 'saved_models')

# Global variables to cache models in memory
_aqi_model = None
_aqi_features = None
_anomaly_model = None
_risk_model = None

def load_models():
    global _aqi_model, _aqi_features, _anomaly_model, _risk_model
    
    if _aqi_model is None:
        try:
            _aqi_model = joblib.load(os.path.join(MODELS_DIR, 'aqi_predictor.pkl'))
            _aqi_features = joblib.load(os.path.join(MODELS_DIR, 'aqi_features.pkl'))
        except FileNotFoundError:
            pass
            
    if _anomaly_model is None:
        try:
            _anomaly_model = joblib.load(os.path.join(MODELS_DIR, 'anomaly_detector.pkl'))
        except FileNotFoundError:
            pass
            
    if _risk_model is None:
        try:
            _risk_model = joblib.load(os.path.join(MODELS_DIR, 'risk_classifier.pkl'))
        except FileNotFoundError:
            pass

def predict_aqi(input_data_dict):
    """
    Predicts AQI based on input features dictionary.
    """
    load_models()
    if _aqi_model is None:
        return None
        
    df = pd.DataFrame([input_data_dict])
    
    # Ensure all required features are present
    for feature in _aqi_features:
        if feature not in df.columns:
            df[feature] = 0
            
    df = df[_aqi_features]
    prediction = _aqi_model.predict(df)[0]
    return prediction

def classify_risk(predicted_aqi, congestion_level, humidity, wind_speed, temperature, hour_of_day):
    """
    Classifies risk based on simulated or current inputs.
    Returns string: LOW, MEDIUM, HIGH, CRITICAL
    """
    load_models()
    if _risk_model is None:
        return "UNKNOWN"
        
    features = ['predicted_aqi', 'congestion_level', 'humidity', 'wind_speed', 'temperature', 'hour_of_day']
    df = pd.DataFrame([[predicted_aqi, congestion_level, humidity, wind_speed, temperature, hour_of_day]], columns=features)
    
    risk_numeric = _risk_model.predict(df)[0]
    mapping = {0: 'LOW', 1: 'MEDIUM', 2: 'HIGH', 3: 'CRITICAL'}
    return mapping.get(risk_numeric, "UNKNOWN")

def detect_anomaly(aqi_value, pm25, pm10, congestion_level, temperature, wind_speed):
    """
    Detects if given inputs represent an anomaly.
    Returns Boolean.
    """
    load_models()
    if _anomaly_model is None:
        return False
        
    features = ['aqi_value', 'pm25', 'pm10', 'congestion_level', 'temperature', 'wind_speed']
    df = pd.DataFrame([[aqi_value, pm25, pm10, congestion_level, temperature, wind_speed]], columns=features)
    
    pred = _anomaly_model.predict(df)[0]
    return pred == -1
