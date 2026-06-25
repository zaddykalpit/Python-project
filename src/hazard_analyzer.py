import os
import argparse
import importlib.util

# Override PROJ database path to avoid conflicts with system-wide settings
spec = importlib.util.find_spec('rasterio')
if spec and spec.submodule_search_locations:
    r_dir = spec.submodule_search_locations[0]
    proj_path = os.path.join(r_dir, 'proj_data')
    os.environ['PROJ_LIB'] = proj_path
    os.environ['PROJ_DATA'] = proj_path

import numpy as np
import rasterio

def analyze_raster(raster_type):
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    
    # Map type to path
    if raster_type in ["flood", "landslide", "earthquake"]:
        file_path = os.path.join(base_dir, "data", "hazard", f"{raster_type}.tif")
    elif raster_type == "population":
        file_path = os.path.join(base_dir, "data", "exposure", "population.tif")
    else:
        # Check if direct file path is supplied
        file_path = raster_type

    if not os.path.exists(file_path):
        print(f"Error: Raster file not found at: {file_path}")
        return

    print("=======================================================")
    print(f"RASTER DIAGNOSTIC ANALYSIS: {os.path.basename(file_path)}")
    print("=======================================================")
    
    with rasterio.open(file_path) as src:
        bounds = src.bounds
        transform = src.transform
        data = src.read(1)
        
        print("1. Spatial Metadata:")
        print(f"   - Dimensions: {src.width} columns x {src.height} rows")
        print(f"   - Total Pixels: {src.width * src.height}")
        print(f"   - CRS (Spatial Reference): {src.crs}")
        print(f"   - Pixel Resolution: Lon={transform[0]:.6f} deg, Lat={-transform[4]:.6f} deg (~100m)")
        print(f"   - Bounds (BBOX):")
        print(f"       West (Min Lon): {bounds.left:.4f}")
        print(f"       East (Max Lon): {bounds.right:.4f}")
        print(f"       South (Min Lat): {bounds.bottom:.4f}")
        print(f"       North (Max Lat): {bounds.top:.4f}")
        
        # Calculate statistics
        # We replace NaNs
        data_clean = np.nan_to_num(data)
        mask = data_clean > 0.0001
        valid_cells = data_clean[mask]
        
        print("\n2. Cell Values Statistics:")
        print(f"   - Active (In-District) Cells: {len(valid_cells)} ({len(valid_cells)/(src.width * src.height)*100:.2f}%)")
        
        if len(valid_cells) > 0:
            print(f"   - Minimum Active Value: {valid_cells.min():.6f}")
            print(f"   - Maximum Active Value: {valid_cells.max():.6f}")
            print(f"   - Mean Active Value:    {valid_cells.mean():.6f}")
            print(f"   - Std Deviation:         {valid_cells.std():.6f}")
            
            # Show a small histogram summary
            bins = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
            counts, _ = np.histogram(valid_cells, bins=bins)
            print("\n3. Value Range Distribution:")
            for i in range(len(counts)):
                pct = counts[i] / len(valid_cells) * 100
                bar = "#" * int(pct / 4)
                print(f"   [{bins[i]:.1f} - {bins[i+1]:.1f}]: {counts[i]:4d} ({pct:5.1f}%) {bar}")
        else:
            print("   - No active cells found inside the district mask.")
    print("=======================================================\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Standalone Raster Diagnostic Analyzer")
    parser.add_argument("raster", type=str, choices=["flood", "landslide", "earthquake", "population"],
                        help="The hazard/exposure raster type to analyze")
    args = parser.parse_args()
    
    analyze_raster(args.raster)
