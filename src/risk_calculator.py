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

def run_offline_overlay(flood_w, landslide_w, earthquake_w, output_path):
    print("--- STARTING OFFLINE MULTI-HAZARD RISK CALCULATION ---")
    print(f"Weights: Flood={flood_w:.3f}, Landslide={landslide_w:.3f}, Earthquake={earthquake_w:.3f}")
    
    # Paths
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    flood_path = os.path.join(base_dir, "data", "hazard", "flood.tif")
    landslide_path = os.path.join(base_dir, "data", "hazard", "landslide.tif")
    earthquake_path = os.path.join(base_dir, "data", "hazard", "earthquake.tif")
    
    # Normalize weights
    total = flood_w + landslide_w + earthquake_w
    if total == 0:
        flood_w, landslide_w, earthquake_w = 0.333, 0.333, 0.334
    else:
        flood_w /= total
        landslide_w /= total
        earthquake_w /= total

    if not (os.path.exists(flood_path) and os.path.exists(landslide_path) and os.path.exists(earthquake_path)):
        print("Error: One or more hazard TIFF rasters are missing. Run data loader first.")
        return

    # Read data
    with rasterio.open(flood_path) as f_src:
        flood_data = np.nan_to_num(f_src.read(1))
        meta = f_src.meta.copy()
        
    with rasterio.open(landslide_path) as l_src:
        landslide_data = np.nan_to_num(l_src.read(1))
        
    with rasterio.open(earthquake_path) as e_src:
        earthquake_data = np.nan_to_num(e_src.read(1))
        
    mask = (flood_data > 0) | (landslide_data > 0) | (earthquake_data > 0)
    
    # Calculate Risk
    risk = (flood_data * flood_w) + (landslide_data * landslide_w) + (earthquake_data * earthquake_w)
    risk[~mask] = 0.0
    
    # Save output GeoTIFF
    meta.update({
        'dtype': 'float32',
        'count': 1
    })
    
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with rasterio.open(output_path, 'w', **meta) as dst:
        dst.write(risk.astype(np.float32), 1)
    
    # Statistical analysis
    valid_risk = risk[mask]
    total_cells = len(valid_risk)
    
    low_cells = np.sum(valid_risk < 0.33)
    mid_cells = np.sum((valid_risk >= 0.33) & (valid_risk < 0.66))
    high_cells = np.sum(valid_risk >= 0.66)
    
    print("\n--- ANALYSIS RESULTS ---")
    print(f"Combined risk raster saved to: {output_path}")
    print(f"Total analyzed area cells: {total_cells}")
    print(f"Minimum Risk Score: {valid_risk.min():.4f}")
    print(f"Maximum Risk Score: {valid_risk.max():.4f}")
    print(f"Mean Risk Score: {valid_risk.mean():.4f}")
    print(f"Risk Classifications:")
    print(f"  - Low Risk (< 0.33):  {low_cells} cells ({low_cells/total_cells*100:.2f}%)")
    print(f"  - Medium Risk (0.33 - 0.66): {mid_cells} cells ({mid_cells/total_cells*100:.2f}%)")
    print(f"  - High Risk (>= 0.66): {high_cells} cells ({high_cells/total_cells*100:.2f}%)")
    print("-------------------------------------------------------")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Offline Multi-Hazard Weighted Risk Overlay Calculator")
    parser.add_argument("--flood", type=float, default=0.4, help="Weight for flood hazard")
    parser.add_argument("--landslide", type=float, default=0.4, help="Weight for landslide hazard")
    parser.add_argument("--earthquake", type=float, default=0.2, help="Weight for earthquake hazard")
    parser.add_argument("--output", type=str, default=None, help="Output path for combined TIFF")
    
    args = parser.parse_args()
    
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    output_path = args.output or os.path.join(base_dir, "data", "hazard", "risk_overlay_offline.tif")
    
    run_offline_overlay(args.flood, args.landslide, args.earthquake, output_path)
