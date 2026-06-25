# backend/api/routes.py
from flask import Blueprint, jsonify, request
import os
import json
from backend.config import Config
from backend.services.exposure_service import ExposureService

api_bp = Blueprint('api', __name__, url_prefix='/api')

@api_bp.route('/boundary', methods=['GET'])
def get_boundary():
    """
    Return the district boundary as GeoJSON.
    Tries database first, then local GeoJSON file.
    """
    # Try database first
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
                        'name', name,
                        'code', code,
                        'province', province,
                        'area_sqkm', area_sqkm
                    )
                  ) AS feature
                  FROM kavre_boundary
                ) features;
            """)
            row = cursor.fetchone()
            cursor.close()
            conn.close()
            if row and row[0]:
                return jsonify(row[0])
        except Exception as e:
            print(f"Database query error in get_boundary: {e}")
            
    # Fallback to local file
    file_path = os.path.join(Config.BOUNDARIES_DIR, "kavre_boundary.geojson")
    if not os.path.exists(file_path):
        return jsonify({'error': 'District boundary file not found'}), 404
        
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return jsonify(data)

@api_bp.route('/exposure/<feature_type>', methods=['GET'])
def get_exposure_features(feature_type):
    """
    Return all schools or hospitals as GeoJSON.
    Expects feature_type = 'schools' or 'hospitals'
    """
    if feature_type not in ['schools', 'hospitals']:
        return jsonify({'error': 'Invalid feature type'}), 400
        
    try:
        if feature_type == 'schools':
            data = ExposureService.get_schools()
        else:
            data = ExposureService.get_hospitals()
        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@api_bp.route('/exposure/nearest-hospitals', methods=['GET'])
def get_nearest_hospitals():
    """
    Return list of schools with their nearest hospital.
    """
    try:
        data = ExposureService.get_nearest_hospitals()
        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@api_bp.route('/hazards/<hazard_type>/map', methods=['GET'])
def get_hazard_overlay(hazard_type):
    """
    Render hazard raster to transparent PNG and return path/bounds.
    """
    if hazard_type not in ['flood', 'landslide', 'earthquake', 'population']:
        return jsonify({'error': 'Invalid hazard type'}), 400
        
    temp_png_name = f"{hazard_type}.png"
    temp_png_path = os.path.join(Config.TEMP_DIR, temp_png_name)
    
    if hazard_type == 'population':
        tif_path = Config.POPULATION_RASTER
    else:
        tif_path = Config.HAZARDS.get(hazard_type)
        
    if not tif_path or not os.path.exists(tif_path):
        return jsonify({'error': f'Source raster for {hazard_type} not found. Run data loader first.'}), 404
        
    try:
        from backend.services.hazard_service import HazardService
        leaflet_bounds = HazardService.render_raster_to_png(
            tif_path,
            temp_png_path,
            colormap_type=hazard_type,
            min_val=0.0,
            max_val=1.0
        )
        return jsonify({
            "overlay_url": f"/static/temp/{temp_png_name}",
            "bounds": leaflet_bounds,
            "type": hazard_type
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Failed to render raster: {str(e)}'}), 500

@api_bp.route('/risk/calculate', methods=['POST'])
def calculate_risk():
    """
    Trigger weighted hazard risk overlay calculation and get vulnerability stats.
    """
    data = request.get_json() or {}
    
    flood_w = float(data.get('flood_weight', 0.333))
    landslide_w = float(data.get('landslide_weight', 0.333))
    earthquake_w = float(data.get('earthquake_weight', 0.334))
    
    try:
        from backend.services.risk_calculator import RiskCalculator
        results = RiskCalculator.calculate_multi_hazard_risk(
            flood_w, landslide_w, earthquake_w, output_name="risk_combined"
        )
        return jsonify(results)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Risk calculation failed: {str(e)}'}), 500