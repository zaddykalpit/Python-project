import os
import importlib.util

# Override PROJ database path to avoid conflicts with system-wide PostgreSQL/PostGIS settings
spec = importlib.util.find_spec('rasterio')
if spec and spec.submodule_search_locations:
    r_dir = spec.submodule_search_locations[0]
    proj_path = os.path.join(r_dir, 'proj_data')
    os.environ['PROJ_LIB'] = proj_path
    os.environ['PROJ_DATA'] = proj_path

import json
import random
import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Point, Polygon, mapping, shape

# Define output directories
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
BOUNDARIES_DIR = os.path.join(DATA_DIR, "boundaries")
HAZARD_DIR = os.path.join(DATA_DIR, "hazard")
EXPOSURE_DIR = os.path.join(DATA_DIR, "exposure")
KAVRE_DIR = os.path.join(DATA_DIR, "kavre")

for d in [BOUNDARIES_DIR, HAZARD_DIR, EXPOSURE_DIR, KAVRE_DIR]:
    os.makedirs(d, exist_ok=True)

# 1. Define Kavre District Boundary
KAVRE_BOUNDARY_URL = "https://raw.githubusercontent.com/opentechcommunity/map-of-nepal/master/maps-of-districts/bagmati_province_3_districts/Kabhrepalanchok.geojson"
KAVRE_POLYGON = None

def load_kavre_polygon():
    global KAVRE_POLYGON
    import urllib.request
    
    paths = [
        os.path.join(BOUNDARIES_DIR, "kavre_boundary.geojson"),
        os.path.join(KAVRE_DIR, "kavre_boundary.geojson")
    ]
    
    print(f"Downloading real Kavre boundary from {KAVRE_BOUNDARY_URL}...")
    try:
        req = urllib.request.Request(KAVRE_BOUNDARY_URL, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as response:
            geojson_data = json.loads(response.read().decode('utf-8'))
    except Exception as e:
        print(f"Failed to download boundary, using synthetic fallback. Error: {e}")
        KAVRE_VERTICES = [
            (85.35, 27.65), (85.38, 27.72), (85.45, 27.75), (85.55, 27.74),
            (85.68, 27.71), (85.76, 27.66), (85.80, 27.58), (85.78, 27.46),
            (85.70, 27.36), (85.60, 27.38), (85.48, 27.40), (85.38, 27.45),
            (85.34, 27.52), (85.35, 27.65)
        ]
        KAVRE_POLYGON = Polygon(KAVRE_VERTICES)
        geojson_data = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "properties": {"name": "Kavrepalanchok", "code": "30", "province": "Bagmati", "area_sqkm": 1396.0},
                "geometry": mapping(KAVRE_POLYGON)
            }]
        }
    else:
        from shapely.ops import unary_union
        normalized_features = []
        for feature in geojson_data.get('features', []):
            props = feature.get('properties', {})
            geom = feature.get('geometry')
            
            # Map attributes to the standard set
            name = props.get('FIRST_GaPa') or props.get('name') or 'Unknown'
            code = props.get('DDGN') or props.get('code') or ''
            province = props.get('province') or 'Bagmati'
            
            if 'SHAPE_AREA' in props:
                area_sqkm = float(props['SHAPE_AREA']) / 1e6
            else:
                area_sqkm = float(props.get('area_sqkm', 0))
                
            new_props = {
                "name": name,
                "code": str(code),
                "province": province,
                "area_sqkm": round(area_sqkm, 2)
            }
            
            normalized_features.append({
                "type": "Feature",
                "properties": new_props,
                "geometry": geom
            })
            
        geojson_data['features'] = normalized_features
        KAVRE_POLYGON = unary_union([shape(f['geometry']) for f in normalized_features])

    for p in paths:
        with open(p, "w", encoding="utf-8") as f:
            json.dump(geojson_data, f, indent=2, ensure_ascii=False)
    print("District boundary GeoJSONs saved.")

def get_random_point_in_kavre():
    min_x, min_y, max_x, max_y = KAVRE_POLYGON.bounds
    while True:
        p = Point(random.uniform(min_x, max_x), random.uniform(min_y, max_y))
        if KAVRE_POLYGON.contains(p):
            return p

# 2. Generate Schools and Hospitals
NEPALI_PLACES = [
    "Dhulikhel", "Banepa", "Panauti", "Panchkhal", "Namobuddha", 
    "Mandandeupur", "Roshi", "Temal", "Bethanchowk", "Chauri Deurali", 
    "Bhumlu", "Mahabharat", "Khanikhola"
]

SCHOOL_NAMES = [
    "Secondary School", "Academy", "Janajyoti Secondary School", 
    "Bal Niketan School", "Devi High School", "Sanjiwani School",
    "Gokuleshwor Secondary School", "Kavre Secondary School", "Model School",
    "Prithvi Secondary School", "Saraswati Primary School"
]

HOSPITAL_NAMES = [
    "Hospital", "Health Post", "Primary Health Center", "Community Clinic"
]

STRUCTURAL_TYPES = [
    "RCC Frame (Reinforced Concrete)",
    "Stone Masonry in Mud Mortar",
    "Brick Masonry in Cement Mortar",
    "Timber Frame Structure"
]

def generate_schools(count=65):
    features = []
    for i in range(1, count + 1):
        p = get_random_point_in_kavre()
        place = random.choice(NEPALI_PLACES)
        sname = random.choice(SCHOOL_NAMES)
        name = f"{place} {sname} #{i}"
        
        students = random.randint(50, 750)
        teachers = max(3, int(students / random.uniform(15, 25)))
        stype = "Primary" if students < 150 else ("Secondary" if students < 500 else "Higher Secondary")
        struct = random.choices(STRUCTURAL_TYPES, weights=[0.3, 0.4, 0.2, 0.1])[0]
        
        features.append({
            "type": "Feature",
            "properties": {
                "id": i,
                "name": name,
                "type": "School",
                "subtype": stype,
                "students": students,
                "teachers": teachers,
                "structure": struct
            },
            "geometry": mapping(p)
        })
        
    geojson_data = {
        "type": "FeatureCollection",
        "features": features
    }
    path = os.path.join(EXPOSURE_DIR, "schools.geojson")
    with open(path, "w") as f:
        json.dump(geojson_data, f, indent=2)
    print(f"Generated {count} schools in {path}.")

def generate_hospitals(count=18):
    features = []
    # Cluster some hospitals close to municipal centers (Dhulikhel/Banepa/Panauti)
    # Dhulikhel is around 85.55, 27.62
    # Banepa is around 85.52, 27.63
    # Panauti is around 85.51, 27.58
    centers = [(85.55, 27.62), (85.52, 27.63), (85.51, 27.58)]
    
    for i in range(1, count + 1):
        if i <= 8:
            # Cluster near a center
            cx, cy = random.choice(centers)
            p = Point(cx + random.normalvariate(0, 0.015), cy + random.normalvariate(0, 0.015))
            # Ensure it is inside boundary
            if not KAVRE_POLYGON.contains(p):
                p = get_random_point_in_kavre()
        else:
            p = get_random_point_in_kavre()
            
        place = random.choice(NEPALI_PLACES)
        hname = random.choice(HOSPITAL_NAMES)
        name = f"{place} {hname} #{i}"
        
        # A few major hospitals, rest are smaller clinics
        if i in [1, 2]:
            beds = random.randint(100, 250)
            doctors = random.randint(15, 45)
            htype = "District Hospital"
            struct = "RCC Frame (Reinforced Concrete)"
        elif i <= 6:
            beds = random.randint(25, 60)
            doctors = random.randint(4, 10)
            htype = "Primary Health Center"
            struct = random.choice(["RCC Frame (Reinforced Concrete)", "Brick Masonry in Cement Mortar"])
        else:
            beds = random.randint(2, 10)
            doctors = random.randint(1, 3)
            htype = "Health Post"
            struct = random.choice(STRUCTURAL_TYPES)
            
        features.append({
            "type": "Feature",
            "properties": {
                "id": i,
                "name": name,
                "type": "Hospital",
                "subtype": htype,
                "beds": beds,
                "doctors": doctors,
                "structure": struct
            },
            "geometry": mapping(p)
        })
        
    geojson_data = {
        "type": "FeatureCollection",
        "features": features
    }
    path = os.path.join(EXPOSURE_DIR, "hospitals.geojson")
    with open(path, "w") as f:
        json.dump(geojson_data, f, indent=2)
    print(f"Generated {count} hospitals in {path}.")

# 3. Generate Spatial Rasters (TIFFs) using numpy and rasterio
def generate_rasters():
    # Grid parameters dynamically computed from KAVRE_POLYGON bounds
    lon_min_real, lat_min_real, lon_max_real, lat_max_real = KAVRE_POLYGON.bounds
    # Add a buffer of 0.01 degrees (approx 1 km) to make sure edge pixels are fully captured
    lon_min = lon_min_real - 0.01
    lat_min = lat_min_real - 0.01
    lon_max = lon_max_real + 0.01
    lat_max = lat_max_real + 0.01
    
    res = 0.001  # Approx 100 meters
    
    width = int(np.ceil((lon_max - lon_min) / res))
    height = int(np.ceil((lat_max - lat_min) / res))
    
    transform = from_origin(lon_min, lat_max, res, res)
    
    # Generate coordinates grid
    lons = np.linspace(lon_min, lon_max, width)
    lats = np.linspace(lat_max, lat_min, height)
    lon_grid, lat_grid = np.meshgrid(lons, lats)
    
    # Create a mask for Kavre (cells outside Kavre boundary get 0 value or nodata)
    mask = np.zeros((height, width), dtype=np.uint8)
    for r in range(height):
        for c in range(width):
            pt = Point(lon_grid[r, c], lat_grid[r, c])
            if KAVRE_POLYGON.contains(pt):
                mask[r, c] = 1
                
    # A. Synthetic DEM (Elevation) to calculate slope for landslides
    # Mountains in the north and south-east, valley in the middle
    elev = np.zeros((height, width), dtype=np.float32)
    # Valley running NW to SE across the district
    for r in range(height):
        for c in range(width):
            lat = lat_grid[r, c]
            lon = lon_grid[r, c]
            
            # Simple elevation model relative to the district center
            dist_to_valley = abs((lat - 27.55) + 0.5 * (lon - 85.60))
            el = 800 + dist_to_valley * 4000 + np.sin(lon * 80) * 150 + np.cos(lat * 80) * 150
            elev[r, c] = max(600.0, float(el))
            
    # Calculate slope (simple gradient magnitude)
    dy, dx = np.gradient(elev)
    slope = np.sqrt(dx**2 + dy**2)
    # Normalize slope
    slope_min, slope_max = slope.min(), slope.max()
    slope_denom = (slope_max - slope_min) if (slope_max - slope_min) != 0 else 1.0
    slope_norm = (slope - slope_min) / slope_denom
    
    # Landslide Susceptibility raster
    # Heavily correlated with slope, plus some noise
    landslide = slope_norm * 0.85 + np.random.rand(height, width) * 0.15
    landslide = np.clip(landslide, 0, 1)
    landslide[mask == 0] = 0.0
    
    # B. Flood Susceptibility
    # High in low-elevation valley bottoms, close to rivers.
    # Model a major river running from NW (85.40, 27.70) to SE (85.85, 27.40)
    # River line equation: Lat = -0.667 * Lon + 84.667
    flood = np.zeros((height, width), dtype=np.float32)
    for r in range(height):
        for c in range(width):
            lat = lat_grid[r, c]
            lon = lon_grid[r, c]
            
            # Distance to the river line
            river_lat = -0.667 * lon + 84.667
            dist = abs(lat - river_lat)
            
            # Flood risk is high close to the river and at low elevations
            f_val = np.exp(-dist * 40.0) * (2000.0 / (elev[r, c] + 1.0))
            flood[r, c] = f_val
            
    # Normalize flood
    flood_denom = (flood.max() - flood.min()) if (flood.max() - flood.min()) != 0 else 1.0
    flood_norm = (flood - flood.min()) / flood_denom
    flood_norm = np.clip(flood_norm, 0, 1)
    flood_norm[mask == 0] = 0.0
    
    # C. Earthquake Hazard (PGA)
    # Model a fault line running East-West around 27.52N
    earthquake = np.zeros((height, width), dtype=np.float32)
    for r in range(height):
        for c in range(width):
            lat = lat_grid[r, c]
            lon = lon_grid[r, c]
            
            dist_to_fault = abs(lat - 27.52)
            # Attenuation with distance
            pga = 0.4 * np.exp(-dist_to_fault * 5.0)
            
            # Soft soil amplification (higher in river valleys, i.e., flood zones)
            pga += flood_norm[r, c] * 0.1
            earthquake[r, c] = pga
            
    # Normalize earthquake
    eq_denom = (earthquake.max() - earthquake.min()) if (earthquake.max() - earthquake.min()) != 0 else 1.0
    eq_norm = (earthquake - earthquake.min()) / eq_denom
    eq_norm = np.clip(eq_norm, 0, 1)
    eq_norm[mask == 0] = 0.0
    
    # D. Population Density
    # Clustered near Dhulikhel, Banepa, Panauti, Panchkhal, Mandandeupur, Roshi, Temal, Chauri Deurali, Bhumlu, Mahabharat, Khanikhola
    centers = [
        (85.55, 27.62, 800.0, 0.015),    # Dhulikhel
        (85.52, 27.63, 1500.0, 0.012),   # Banepa
        (85.51, 27.58, 600.0, 0.014),    # Panauti
        (85.62, 27.65, 400.0, 0.020),    # Panchkhal
        (85.50, 27.72, 350.0, 0.018),    # Mandandeupur
        (85.75, 27.48, 250.0, 0.015),    # Roshi
        (85.78, 27.58, 200.0, 0.015),    # Temal
        (85.80, 27.67, 180.0, 0.012),    # Chauri Deurali
        (85.73, 27.67, 190.0, 0.012),    # Bhumlu
        (85.55, 27.38, 220.0, 0.015),    # Mahabharat
        (85.42, 27.38, 170.0, 0.015)     # Khanikhola
    ]
    
    pop = np.zeros((height, width), dtype=np.float32)
    # Add baseline population along valley floor
    pop += flood_norm * 15.0
    
    for cx, cy, peak, scale in centers:
        dist_sq = (lon_grid - cx)**2 + (lat_grid - cy)**2
        pop += peak * np.exp(-dist_sq / (2 * scale**2))
        
    # Add minor noise
    pop += np.random.exponential(scale=2.0, size=(height, width))
    pop[mask == 0] = 0.0

    # Save rasters
    raster_configs = [
        ("flood.tif", HAZARD_DIR, flood_norm),
        ("landslide.tif", HAZARD_DIR, landslide),
        ("earthquake.tif", HAZARD_DIR, eq_norm),
        ("population.tif", EXPOSURE_DIR, pop)
    ]
    
    for fname, folder, data in raster_configs:
        path = os.path.join(folder, fname)
        with rasterio.open(
            path, 'w',
            driver='GTiff',
            height=height,
            width=width,
            count=1,
            dtype=rasterio.float32,
            crs='EPSG:4326',
            transform=transform
        ) as dst:
            dst.write(data.astype(np.float32), 1)
        print(f"Raster saved to {path}. Shape: {data.shape}")

def generate_all_data():
    print("--- STARTING SPATIAL DATA GENERATION ---")
    load_kavre_polygon()
    generate_schools()
    generate_hospitals()
    generate_rasters()
    print("--- SPATIAL DATA GENERATION COMPLETE ---")

if __name__ == "__main__":
    generate_all_data()
