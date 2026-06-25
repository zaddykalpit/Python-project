import os
import importlib.util

# Override PROJ database path to avoid conflicts with system-wide PostgreSQL/PostGIS settings
spec = importlib.util.find_spec('rasterio')
if spec and spec.submodule_search_locations:
    r_dir = spec.submodule_search_locations[0]
    proj_path = os.path.join(r_dir, 'proj_data')
    os.environ['PROJ_LIB'] = proj_path
    os.environ['PROJ_DATA'] = proj_path

import numpy as np
import rasterio
from backend.config import Config
from backend.services.hazard_service import HazardService
from backend.services.exposure_service import ExposureService

class RiskCalculator:
    @staticmethod
    def calculate_multi_hazard_risk(flood_w, landslide_w, earthquake_w, output_name="risk_combined"):
        """
        Calculates the weighted overlay of flood, landslide, and earthquake hazards.
        Saves a temporary GeoTIFF, renders it to PNG, and computes exposure analytics.
        """
        # 1. Normalize weights
        total_w = flood_w + landslide_w + earthquake_w
        if total_w == 0:
            flood_w, landslide_w, earthquake_w = 0.333, 0.333, 0.334
        else:
            flood_w /= total_w
            landslide_w /= total_w
            earthquake_w /= total_w

        # Paths
        flood_path = Config.HAZARDS["flood"]
        landslide_path = Config.HAZARDS["landslide"]
        earthquake_path = Config.HAZARDS["earthquake"]
        pop_path = Config.POPULATION_RASTER
        
        # Output paths
        temp_tiff_path = os.path.join(Config.TEMP_DIR, f"{output_name}.tif")
        temp_png_path = os.path.join(Config.TEMP_DIR, f"{output_name}.png")
        
        if not (os.path.exists(flood_path) and os.path.exists(landslide_path) and os.path.exists(earthquake_path)):
            raise FileNotFoundError("One or more hazard rasters are missing. Run data loader first.")

        # 2. Read rasters and compute overlay
        with rasterio.open(flood_path) as f_src:
            flood_data = f_src.read(1)
            meta = f_src.meta.copy()
            transform = f_src.transform
            bounds = f_src.bounds
            
        with rasterio.open(landslide_path) as l_src:
            landslide_data = l_src.read(1)
            
        with rasterio.open(earthquake_path) as e_src:
            earthquake_data = e_src.read(1)
            
        with rasterio.open(pop_path) as p_src:
            pop_data = p_src.read(1)

        # Fill NaNs
        flood_data = np.nan_to_num(flood_data)
        landslide_data = np.nan_to_num(landslide_data)
        earthquake_data = np.nan_to_num(earthquake_data)
        pop_data = np.nan_to_num(pop_data)
        
        # Determine valid district mask (areas where any hazard is > 0)
        mask = (flood_data > 0) | (landslide_data > 0) | (earthquake_data > 0)
        
        # Calculate combined risk
        risk_data = (flood_data * flood_w) + (landslide_data * landslide_w) + (earthquake_data * earthquake_w)
        # Apply mask
        risk_data[~mask] = 0.0
        
        # Write temporary risk GeoTIFF
        meta.update({
            'dtype': 'float32',
            'count': 1
        })
        with rasterio.open(temp_tiff_path, 'w', **meta) as dst:
            dst.write(risk_data.astype(np.float32), 1)
            
        # Render to transparent PNG
        leaflet_bounds = HazardService.render_raster_to_png(
            temp_tiff_path, 
            temp_png_path, 
            colormap_type="risk", 
            min_val=0.0, 
            max_val=1.0
        )
        
        # 3. Zonal Statistics: Area and Population
        total_cells = np.sum(mask)
        if total_cells == 0:
            total_cells = 1 # Avoid division by zero
            
        # Risk classification masks
        low_risk_mask = mask & (risk_data < 0.33)
        mid_risk_mask = mask & (risk_data >= 0.33) & (risk_data < 0.66)
        high_risk_mask = mask & (risk_data >= 0.66)
        
        area_stats = {
            "low": float(np.sum(low_risk_mask) / total_cells * 100),
            "medium": float(np.sum(mid_risk_mask) / total_cells * 100),
            "high": float(np.sum(high_risk_mask) / total_cells * 100)
        }
        
        pop_stats = {
            "low": int(np.sum(pop_data[low_risk_mask])),
            "medium": int(np.sum(pop_data[mid_risk_mask])),
            "high": int(np.sum(pop_data[high_risk_mask])),
            "total": int(np.sum(pop_data[mask]))
        }
        
        # 4. Exposure Analysis: Point sampling for schools & hospitals
        schools = ExposureService.get_schools()["features"]
        hospitals = ExposureService.get_hospitals()["features"]
        
        school_points = []
        for s in schools:
            coords = s["geometry"]["coordinates"]
            school_points.append({
                "id": s["properties"]["id"],
                "name": s["properties"]["name"],
                "students": s["properties"]["students"],
                "structure": s["properties"]["structure"],
                "subtype": s["properties"]["subtype"],
                "lon": coords[0],
                "lat": coords[1]
            })
            
        hospital_points = []
        for h in hospitals:
            coords = h["geometry"]["coordinates"]
            hospital_points.append({
                "id": h["properties"]["id"],
                "name": h["properties"]["name"],
                "beds": h["properties"]["beds"],
                "structure": h["properties"]["structure"],
                "subtype": h["properties"]["subtype"],
                "lon": coords[0],
                "lat": coords[1]
            })
            
        # Sample risk values
        sampled_schools_risk = HazardService.sample_raster_at_points(temp_tiff_path, school_points)
        sampled_hospitals_risk = HazardService.sample_raster_at_points(temp_tiff_path, hospital_points)
        
        # Sample individual hazard values for detailed breakdown
        sampled_schools_flood = HazardService.sample_raster_at_points(flood_path, school_points)
        sampled_schools_landslide = HazardService.sample_raster_at_points(landslide_path, school_points)
        sampled_schools_earthquake = HazardService.sample_raster_at_points(earthquake_path, school_points)
        
        sampled_hospitals_flood = HazardService.sample_raster_at_points(flood_path, hospital_points)
        sampled_hospitals_landslide = HazardService.sample_raster_at_points(landslide_path, hospital_points)
        sampled_hospitals_earthquake = HazardService.sample_raster_at_points(earthquake_path, hospital_points)
        
        # Process and classify facilities
        exposed_schools = []
        school_counts = {"low": 0, "medium": 0, "high": 0}
        for s in school_points:
            sid = s["id"]
            risk_val = sampled_schools_risk[sid]
            
            if risk_val < 0.33:
                risk_cat = "low"
            elif risk_val < 0.66:
                risk_cat = "medium"
            else:
                risk_cat = "high"
                
            school_counts[risk_cat] += 1
            
            exposed_schools.append({
                "id": sid,
                "name": s["name"],
                "subtype": s["subtype"],
                "students": s["students"],
                "structure": s["structure"],
                "risk_score": float(round(risk_val, 3)),
                "risk_category": risk_cat,
                "hazards": {
                    "flood": float(round(sampled_schools_flood[sid], 3)),
                    "landslide": float(round(sampled_schools_landslide[sid], 3)),
                    "earthquake": float(round(sampled_schools_earthquake[sid], 3))
                }
            })
            
        exposed_hospitals = []
        hospital_counts = {"low": 0, "medium": 0, "high": 0}
        for h in hospital_points:
            hid = h["id"]
            risk_val = sampled_hospitals_risk[hid]
            
            if risk_val < 0.33:
                risk_cat = "low"
            elif risk_val < 0.66:
                risk_cat = "medium"
            else:
                risk_cat = "high"
                
            hospital_counts[risk_cat] += 1
            
            exposed_hospitals.append({
                "id": hid,
                "name": h["name"],
                "subtype": h["subtype"],
                "beds": h["beds"],
                "structure": h["structure"],
                "risk_score": float(round(risk_val, 3)),
                "risk_category": risk_cat,
                "hazards": {
                    "flood": float(round(sampled_hospitals_flood[hid], 3)),
                    "landslide": float(round(sampled_hospitals_landslide[hid], 3)),
                    "earthquake": float(round(sampled_hospitals_earthquake[hid], 3))
                }
            })
            
        # Sort by risk score descending
        exposed_schools.sort(key=lambda x: x["risk_score"], reverse=True)
        exposed_hospitals.sort(key=lambda x: x["risk_score"], reverse=True)
        
        # Get top 5 vulnerable for each
        top_vulnerable_schools = exposed_schools[:5]
        top_vulnerable_hospitals = exposed_hospitals[:5]
        
        return {
            "weights": {
                "flood": float(round(flood_w, 3)),
                "landslide": float(round(landslide_w, 3)),
                "earthquake": float(round(earthquake_w, 3))
            },
            "risk_map_url": f"/static/temp/{output_name}.png",
            "bounds": leaflet_bounds,
            "statistics": {
                "area_percentage": area_stats,
                "population_exposed": pop_stats,
                "facilities_count": {
                    "schools": school_counts,
                    "hospitals": hospital_counts
                }
            },
            "top_vulnerable_schools": top_vulnerable_schools,
            "top_vulnerable_hospitals": top_vulnerable_hospitals,
            "all_schools_risk": exposed_schools,
            "all_hospitals_risk": exposed_hospitals
        }
