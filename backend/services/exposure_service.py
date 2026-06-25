# backend/services/exposure_service.py
import geopandas as gpd
import psycopg2
from backend.config import Config

class ExposureService:
    @staticmethod
    def get_connection():
        """Get PostgreSQL database connection"""
        try:
            return psycopg2.connect(
                host=Config.DB_HOST,
                database=Config.DB_NAME,
                user=Config.DB_USER,
                password=Config.DB_PASSWORD
            )
        except Exception as e:
            print(f"Database connection error: {e}")
            return None

    @staticmethod
    def get_exposed_features(district_name, hazard_polygons_geojson, feature_type='schools'):
        """
        Find schools/hospitals that intersect with hazard polygons.
        Returns a list of exposed features with coordinates and hazard scores.
        """
        # ----- DUMMY DATA FOR TESTING (no database required) -----
        # Replace this with actual database queries when ready
        
        dummy_schools = [
            {
                'id': 1,
                'name': 'Kavre School A',
                'latitude': 27.62,
                'longitude': 85.52,
                'hazard_score': 0.85,
                'category': 'school'
            },
            {
                'id': 2,
                'name': 'Kavre School B',
                'latitude': 27.68,
                'longitude': 85.45,
                'hazard_score': 0.72,
                'category': 'school'
            },
            {
                'id': 3,
                'name': 'Kavre School C',
                'latitude': 27.55,
                'longitude': 85.58,
                'hazard_score': 0.91,
                'category': 'school'
            },
            {
                'id': 4,
                'name': 'Kavre School D',
                'latitude': 27.70,
                'longitude': 85.50,
                'hazard_score': 0.45,
                'category': 'school'
            },
            {
                'id': 5,
                'name': 'Kavre School E',
                'latitude': 27.58,
                'longitude': 85.48,
                'hazard_score': 0.63,
                'category': 'school'
            }
        ]
        
        dummy_hospitals = [
            {
                'id': 101,
                'name': 'Kavre District Hospital',
                'latitude': 27.65,
                'longitude': 85.52,
                'hazard_score': 0.78,
                'category': 'hospital'
            },
            {
                'id': 102,
                'name': 'Kavre Community Health Center',
                'latitude': 27.70,
                'longitude': 85.48,
                'hazard_score': 0.55,
                'category': 'hospital'
            },
            {
                'id': 103,
                'name': 'Kavre Primary Care Center',
                'latitude': 27.58,
                'longitude': 85.55,
                'hazard_score': 0.89,
                'category': 'hospital'
            }
        ]
        
        if feature_type == 'schools':
            return dummy_schools
        elif feature_type == 'hospitals':
            return dummy_hospitals
        else:
            return []

    @staticmethod
    def get_schools():
        """Get schools as a GeoJSON FeatureCollection, either from database or local GeoJSON."""
        conn = ExposureService.get_connection()
        if conn:
            try:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT jsonb_build_object(
                        'type',     'FeatureCollection',
                        'features', jsonb_agg(features.feature)
                    )
                    FROM (
                      SELECT jsonb_build_object(
                        'type',       'Feature',
                        'geometry',   ST_AsGeoJSON(geom)::jsonb,
                        'properties', jsonb_build_object(
                            'id', id,
                            'name', name,
                            'subtype', subtype,
                            'students', students,
                            'teachers', teachers,
                            'structure', structure
                        )
                      ) AS feature
                      FROM schools
                    ) features;
                """)
                row = cursor.fetchone()
                cursor.close()
                conn.close()
                if row and row[0]:
                    return row[0]
            except Exception as e:
                print(f"Database query error in get_schools: {e}")
        
        # Fallback to local file
        import json
        import os
        file_path = os.path.join(Config.EXPOSURE_DIR, "schools.geojson")
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)

    @staticmethod
    def get_hospitals():
        """Get hospitals as a GeoJSON FeatureCollection, either from database or local GeoJSON."""
        conn = ExposureService.get_connection()
        if conn:
            try:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT jsonb_build_object(
                        'type',     'FeatureCollection',
                        'features', jsonb_agg(features.feature)
                    )
                    FROM (
                      SELECT jsonb_build_object(
                        'type',       'Feature',
                        'geometry',   ST_AsGeoJSON(geom)::jsonb,
                        'properties', jsonb_build_object(
                            'id', id,
                            'name', name,
                            'subtype', subtype,
                            'beds', beds,
                            'doctors', doctors,
                            'structure', structure
                        )
                      ) AS feature
                      FROM hospitals
                    ) features;
                """)
                row = cursor.fetchone()
                cursor.close()
                conn.close()
                if row and row[0]:
                    return row[0]
            except Exception as e:
                print(f"Database query error in get_hospitals: {e}")
        
        # Fallback to local file
        import json
        import os
        file_path = os.path.join(Config.EXPOSURE_DIR, "hospitals.geojson")
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)

    @staticmethod
    def get_nearest_hospitals():
        """
        Get the nearest hospital for each school.
        Tries PostGIS distance query first, then falls back to python geodesic distance.
        """
        conn = ExposureService.get_connection()
        if conn:
            try:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT 
                        s.id AS school_id,
                        s.name AS school_name,
                        s.students AS school_students,
                        h.id AS nearest_hospital_id,
                        h.name AS nearest_hospital_name,
                        h.subtype AS hospital_type,
                        ROUND(ST_Distance(s.geom::geography, h.geom::geography)::numeric, 1) AS distance_meters
                    FROM 
                        schools s
                    CROSS JOIN LATERAL (
                        SELECT id, name, subtype, geom 
                        FROM hospitals 
                        ORDER BY geom <-> s.geom 
                        LIMIT 1
                    ) h
                    ORDER BY 
                        distance_meters DESC;
                """)
                rows = cursor.fetchall()
                cursor.close()
                conn.close()
                
                results = []
                for row in rows:
                    results.append({
                        "school_id": row[0],
                        "school_name": row[1],
                        "school_students": row[2],
                        "nearest_hospital_id": row[3],
                        "nearest_hospital_name": row[4],
                        "hospital_type": row[5],
                        "distance_meters": float(row[6])
                    })
                return results
            except Exception as e:
                print(f"Database query error in get_nearest_hospitals: {e}")
                
        # Fallback to Python calculation using local files
        import json
        import os
        import math
        
        try:
            school_data = ExposureService.get_schools()
            hospital_data = ExposureService.get_hospitals()
            
            def haversine(lon1, lat1, lon2, lat2):
                lon1, lat1, lon2, lat2 = map(math.radians, [lon1, lat1, lon2, lat2])
                dlon = lon2 - lon1 
                dlat = lat2 - lat1 
                a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
                c = 2 * math.asin(math.sqrt(a)) 
                r = 6371000  # Radius of earth in meters
                return c * r
                
            results = []
            for school in school_data["features"]:
                s_geom = school["geometry"]["coordinates"]
                s_prop = school["properties"]
                
                closest_h = None
                min_dist = float('inf')
                
                for hosp in hospital_data["features"]:
                    h_geom = hosp["geometry"]["coordinates"]
                    h_prop = hosp["properties"]
                    
                    dist = haversine(s_geom[0], s_geom[1], h_geom[0], h_geom[1])
                    if dist < min_dist:
                        min_dist = dist
                        closest_h = h_prop
                        
                if closest_h:
                    results.append({
                        "school_id": s_prop["id"],
                        "school_name": s_prop["name"],
                        "school_students": s_prop.get("students", 0),
                        "nearest_hospital_id": closest_h["id"],
                        "nearest_hospital_name": closest_h["name"],
                        "hospital_type": closest_h.get("subtype", "Hospital"),
                        "distance_meters": round(min_dist, 1)
                    })
                    
            results.sort(key=lambda x: x["distance_meters"], reverse=True)
            return results
        except Exception as e:
            print(f"Error in python fallback for get_nearest_hospitals: {e}")
            return []