# backend/services/hazard_service.py
import rasterio
import geopandas as gpd
import numpy as np
from rasterio.mask import mask
from rasterio import features
from shapely.geometry import Polygon
import os
from backend.config import Config

class HazardService:
    @staticmethod
    def get_hazard_raster(hazard_type, district_geom):
        """Load hazard raster and clip to district"""
        hazard_map = {
            'flood': 'flood.tif',
            'landslide': 'landslide.tif',
            'earthquake': 'earthquake.tif'
        }
        file_path = os.path.join(Config.HAZARD_DIR, hazard_map.get(hazard_type, 'flood.tif'))
        
        try:
            with rasterio.open(file_path) as src:
                out_image, out_transform = mask(src, [district_geom], crop=True)
            return out_image[0], out_transform
        except Exception as e:
            print(f"Error loading hazard raster: {e}")
            # Return dummy data if raster not found
            dummy_arr = np.random.rand(100, 100)
            return dummy_arr, None

    @staticmethod
    def polygonize_hazard_above_threshold(hazard_type, district_geom, threshold):
        """
        Convert raster cells above threshold to polygons (GeoJSON).
        Returns dummy polygon if raster not available.
        """
        try:
            arr, transform = HazardService.get_hazard_raster(hazard_type, district_geom)
            if transform is None:
                return HazardService._get_dummy_polygon()
            
            mask_arr = (arr > threshold).astype(np.uint8)
            shapes = features.shapes(mask_arr, transform=transform)
            
            polygons = []
            for geom, val in shapes:
                if val == 1:
                    polygons.append({
                        'type': 'Feature',
                        'geometry': geom,
                        'properties': {'hazard_score': 1.0}
                    })
            
            return {
                'type': 'FeatureCollection',
                'features': polygons
            }
        except Exception as e:
            print(f"Error polygonizing hazard: {e}")
            return HazardService._get_dummy_polygon()
    
    @staticmethod
    def _get_dummy_polygon():
        """Return a dummy polygon for testing"""
        dummy_poly = Polygon([
            [85.3, 27.5],
            [85.7, 27.5],
            [85.7, 27.8],
            [85.3, 27.8],
            [85.3, 27.5]
        ])
        
        return {
            'type': 'FeatureCollection',
            'features': [{
                'type': 'Feature',
                'geometry': dummy_poly.__geo_interface__,
                'properties': {'hazard_score': 0.8}
            }]
        }

    @staticmethod
    def render_raster_to_png(tif_path, png_path, colormap_type="risk", min_val=0.0, max_val=1.0):
        """
        Renders a single-band GeoTIFF raster to an RGBA PNG using a colormap,
        and returns the Leaflet-compatible bounding box.
        """
        from PIL import Image
        
        with rasterio.open(tif_path) as src:
            data = src.read(1)
            bounds = src.bounds
            nodata = src.nodata
            
        # Handle nan / nodata
        if nodata is not None:
            mask_invalid = (data == nodata) | np.isnan(data)
        else:
            mask_invalid = np.isnan(data)
            
        mask_transparent = mask_invalid | (data <= 0.0)
        
        # Normalize data between 0 and 1
        actual_max = max_val
        if colormap_type == "population" and np.max(data) > actual_max:
            actual_max = float(np.max(data))
            
        norm_denom = (actual_max - min_val)
        if norm_denom == 0:
            norm_denom = 1.0
            
        norm_data = (data - min_val) / norm_denom
        norm_data = np.clip(norm_data, 0.0, 1.0)
        
        height, width = data.shape
        rgba = np.zeros((height, width, 4), dtype=np.uint8)
        
        # Vectorized color mapping for high performance
        valid = ~mask_transparent
        
        if colormap_type in ["risk", "landslide"]:
            c_low = np.array([16, 185, 129], dtype=np.float32)
            c_mid = np.array([245, 158, 11], dtype=np.float32)
            c_high = np.array([244, 63, 94], dtype=np.float32)
            a_val = 180
            
            # Lower half: norm_data < 0.5
            low_half = valid & (norm_data < 0.5)
            v_low = (norm_data[low_half] / 0.5)[:, np.newaxis]
            rgba[low_half, :3] = (c_low + v_low * (c_mid - c_low)).astype(np.uint8)
            rgba[low_half, 3] = a_val
            
            # Upper half: norm_data >= 0.5
            high_half = valid & (norm_data >= 0.5)
            v_high = ((norm_data[high_half] - 0.5) / 0.5)[:, np.newaxis]
            rgba[high_half, :3] = (c_mid + v_high * (c_high - c_mid)).astype(np.uint8)
            rgba[high_half, 3] = a_val
            
        elif colormap_type in ["flood", "earthquake", "population"]:
            if colormap_type == "flood":
                c_start, c_end = [103, 230, 255], [15, 23, 142]
            elif colormap_type == "earthquake":
                c_start, c_end = [224, 231, 255], [107, 33, 168]
            else:  # population
                c_start, c_end = [254, 240, 138], [153, 27, 27]
                
            c_start = np.array(c_start, dtype=np.float32)
            c_end = np.array(c_end, dtype=np.float32)
            a_start, a_end = 128, 230
            
            v = norm_data[valid][:, np.newaxis]
            
            rgba[valid, :3] = (c_start + v * (c_end - c_start)).astype(np.uint8)
            rgba[valid, 3] = (a_start + norm_data[valid] * (a_end - a_start)).astype(np.uint8)
        else:
            # Grayscale fallback
            v = (norm_data[valid] * 255).astype(np.uint8)
            rgba[valid, 0] = v
            rgba[valid, 1] = v
            rgba[valid, 2] = v
            rgba[valid, 3] = 180
            
        # Write to PNG
        img = Image.fromarray(rgba, 'RGBA')
        img.save(png_path)
        
        # Return bounds in Leaflet format: [[lat_min, lon_min], [lat_max, lon_max]]
        return [[bounds.bottom, bounds.left], [bounds.top, bounds.right]]

    @staticmethod
    def sample_raster_at_points(tif_path, points):
        """
        Samples a raster at a list of coordinate points.
        Returns a dictionary mapping point ID to sampled float value.
        """
        sampled = {}
        try:
            with rasterio.open(tif_path) as src:
                coords = [(p["lon"], p["lat"]) for p in points]
                for p, val in zip(points, src.sample(coords)):
                    sampled[p["id"]] = float(val[0])
        except Exception as e:
            print(f"Error sampling raster {tif_path}: {e}")
            for p in points:
                sampled[p["id"]] = 0.0
        return sampled