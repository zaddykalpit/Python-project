# backend/config.py
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # ----- Base Directory -----
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    DATA_DIR = os.path.join(BASE_DIR, "data")

    # ----- Flask settings -----
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev_secret_key_nepal_risk")
    DEBUG = True

    # ----- Database Settings -----
    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_PORT = os.environ.get("DB_PORT", "5432")
    DB_USER = os.environ.get("DB_USER", "postgres")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "12345678")
    DB_NAME = os.environ.get("DB_NAME", "risk_dashboard")

    SQLALCHEMY_DATABASE_URI = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

    # ----- Spatial Data Paths (using DATA_DIR) -----
    BOUNDARIES_DIR = os.path.join(DATA_DIR, "boundaries")
    HAZARD_DIR = os.path.join(DATA_DIR, "hazard")
    EXPOSURE_DIR = os.path.join(DATA_DIR, "exposure")

    HAZARDS = {
        "flood": os.path.join(HAZARD_DIR, "flood.tif"),
        "landslide": os.path.join(HAZARD_DIR, "landslide.tif"),
        "earthquake": os.path.join(HAZARD_DIR, "earthquake.tif")
    }

    POPULATION_RASTER = os.path.join(EXPOSURE_DIR, "population.tif")

    # ----- Temporary directory for generated overlays -----
    TEMP_DIR = os.path.join(BASE_DIR, "backend", "static", "temp")
    os.makedirs(TEMP_DIR, exist_ok=True)