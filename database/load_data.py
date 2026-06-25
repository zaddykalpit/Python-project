import os
import json
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from shapely.geometry import shape

# Base directories
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
EXPOSURE_DIR = os.path.join(DATA_DIR, "exposure")
BOUNDARIES_DIR = os.path.join(DATA_DIR, "boundaries")

# DB Settings (Can be overridden via env)
DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = os.environ.get("DB_PORT", "5432")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "12345678")
DB_NAME = os.environ.get("DB_NAME", "risk_dashboard")

def create_database_if_not_exists():
    print(f"Connecting to default 'postgres' database to check for '{DB_NAME}'...")
    try:
        # Connect to default postgres DB
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database="postgres"
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        # Check if DB exists
        cursor.execute(f"SELECT 1 FROM pg_catalog.pg_database WHERE datname = '{DB_NAME}';")
        exists = cursor.fetchone()
        
        if not exists:
            print(f"Refreshing collation versions to resolve OS-database mismatch...")
            try:
                cursor.execute("ALTER DATABASE postgres REFRESH COLLATION VERSION;")
                cursor.execute("ALTER DATABASE template1 REFRESH COLLATION VERSION;")
                print("Collation versions refreshed successfully.")
            except Exception as col_err:
                print(f"Collation refresh warning (continuing anyway): {col_err}")
                
            print(f"Database '{DB_NAME}' does not exist. Creating it...")
            cursor.execute(f"CREATE DATABASE {DB_NAME};")
            print(f"Database '{DB_NAME}' created successfully.")
        else:
            print(f"Database '{DB_NAME}' already exists.")
            
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"Error creating database: {e}")
        print("Please check your PostgreSQL credentials and ensure PostgreSQL is running.")
        raise e

def run_init_schema():
    print(f"Connecting to '{DB_NAME}' to run schema initialization...")
    schema_path = os.path.join(BASE_DIR, "database", "init_db.sql")
    
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME
        )
        cursor = conn.cursor()
        
        # Read and execute init_db.sql
        with open(schema_path, "r") as f:
            sql_schema = f.read()
            
        cursor.execute(sql_schema)
        conn.commit()
        print("Database tables and spatial indexes initialized.")
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"Error initializing database schema: {e}")
        raise e

def load_spatial_vectors():
    print("Connecting to database to load vector features...")
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME
        )
        cursor = conn.cursor()
        
        # 1. Load Boundary
        boundary_path = os.path.join(BOUNDARIES_DIR, "kavre_boundary.geojson")
        print(f"Loading district boundary from {boundary_path}...")
        with open(boundary_path, "r") as f:
            boundary_data = json.load(f)
            
        for feature in boundary_data["features"]:
            props = feature["properties"]
            geom_shape = shape(feature["geometry"])
            wkt_geom = geom_shape.wkt
            
            cursor.execute(
                """
                INSERT INTO kavre_boundary (name, code, province, area_sqkm, geom)
                VALUES (%s, %s, %s, %s, ST_GeomFromText(%s, 4326))
                """,
                (props["name"], props["code"], props["province"], props["area_sqkm"], wkt_geom)
            )
        print("Boundary loaded.")
        
        # 2. Load Schools
        schools_path = os.path.join(EXPOSURE_DIR, "schools.geojson")
        print(f"Loading schools from {schools_path}...")
        with open(schools_path, "r") as f:
            schools_data = json.load(f)
            
        for feature in schools_data["features"]:
            props = feature["properties"]
            geom_shape = shape(feature["geometry"])
            wkt_geom = geom_shape.wkt
            
            cursor.execute(
                """
                INSERT INTO schools (id, name, subtype, students, teachers, structure, geom)
                VALUES (%s, %s, %s, %s, %s, %s, ST_GeomFromText(%s, 4326))
                """,
                (props["id"], props["name"], props["subtype"], props["students"], props["teachers"], props["structure"], wkt_geom)
            )
        print(f"Loaded {len(schools_data['features'])} schools.")
        
        # 3. Load Hospitals
        hospitals_path = os.path.join(EXPOSURE_DIR, "hospitals.geojson")
        print(f"Loading hospitals from {hospitals_path}...")
        with open(hospitals_path, "r") as f:
            hospitals_data = json.load(f)
            
        for feature in hospitals_data["features"]:
            props = feature["properties"]
            geom_shape = shape(feature["geometry"])
            wkt_geom = geom_shape.wkt
            
            cursor.execute(
                """
                INSERT INTO hospitals (id, name, subtype, beds, doctors, structure, geom)
                VALUES (%s, %s, %s, %s, %s, %s, ST_GeomFromText(%s, 4326))
                """,
                (props["id"], props["name"], props["subtype"], props["beds"], props["doctors"], props["structure"], wkt_geom)
            )
        print(f"Loaded {len(hospitals_data['features'])} hospitals.")
        
        conn.commit()
        cursor.close()
        conn.close()
        print("All spatial vector data loaded into PostGIS successfully.")
    except Exception as e:
        print(f"Error loading spatial vector data: {e}")
        raise e

def main():
    print("=== STARTING DATABASE LOAD PROCESS ===")
    create_database_if_not_exists()
    run_init_schema()
    load_spatial_vectors()
    print("=== DATABASE LOAD PROCESS COMPLETE ===")

if __name__ == "__main__":
    main()
