import os
import sys
import webbrowser
import importlib.util

# 1. Dynamic PROJ Override at the very beginning to prevent database conflicts in Windows
spec = importlib.util.find_spec('rasterio')
if spec and spec.submodule_search_locations:
    r_dir = spec.submodule_search_locations[0]
    proj_path = os.path.join(r_dir, 'proj_data')
    os.environ['PROJ_LIB'] = proj_path
    os.environ['PROJ_DATA'] = proj_path
    print(f"[BOOTSTRAP] Dynamic PROJ override set to: {proj_path}")

# Add root path to Python path
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(ROOT_DIR)

def bootstrap_application():
    print("==================================================================")
    print("    MULTI-HAZARD DISASTER RISK INTELLIGENCE DASHBOARD BOOTSTRAP   ")
    print("==================================================================")
    
    # A. Check for directories
    data_dir = os.path.join(ROOT_DIR, "data")
    hazard_dir = os.path.join(data_dir, "hazard")
    exposure_dir = os.path.join(data_dir, "exposure")
    boundaries_dir = os.path.join(data_dir, "boundaries")
    
    # B. Generate Spatial Data if missing
    rasters_missing = not (
        os.path.exists(os.path.join(hazard_dir, "flood.tif")) and
        os.path.exists(os.path.join(hazard_dir, "landslide.tif")) and
        os.path.exists(os.path.join(hazard_dir, "earthquake.tif")) and
        os.path.exists(os.path.join(exposure_dir, "population.tif"))
    )
    
    vectors_missing = not (
        os.path.exists(os.path.join(boundaries_dir, "kavre_boundary.geojson")) and
        os.path.exists(os.path.join(exposure_dir, "schools.geojson")) and
        os.path.exists(os.path.join(exposure_dir, "hospitals.geojson"))
    )
    
    if rasters_missing or vectors_missing:
        print("[BOOTSTRAP] Spatial source files are missing. Running Data Generator...")
        from src.data_loader import generate_all_data
        generate_all_data()
    else:
        print("[BOOTSTRAP] All baseline spatial files are present on disk.")
        
    # C. Ingest into PostgreSQL/PostGIS Database if needed
    print("[BOOTSTRAP] Checking PostgreSQL/PostGIS connectivity and tables...")
    try:
        from database.load_data import main as run_db_loader
        run_db_loader()
    except Exception as e:
        print(f"\n[BOOTSTRAP ERROR] Database initialization failed: {e}")
        print("[BOOTSTRAP WARNING] The server will start, but database-driven vector layers may fail.")
        print("[BOOTSTRAP WARNING] Ensure your local PostgreSQL service is running on port 5432.")
        print("Continuing to server startup...")
        
    print("[BOOTSTRAP] System bootstrapping complete.")
    print("==================================================================\n")

def main():
    # Run the bootstrap
    bootstrap_application()
    
    # Launch Flask Server
    from backend.app import create_app
    app = create_app()
    
    # Automatically open the browser
    webbrowser.open("http://127.0.0.1:5000")
    
    print("[SERVER] Starting Flask Web App on http://127.0.0.1:5000")
    print("[SERVER] Press Ctrl+C to stop.")
    app.run(host="127.0.0.1", port=5000, debug=False)

if __name__ == "__main__":
    main()
