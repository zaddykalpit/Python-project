# backend/app.py
from flask import Flask, send_from_directory
from flask_cors import CORS
from backend.api.routes import api_bp
import os

def create_app():
    app = Flask(__name__)
    CORS(app)
    app.register_blueprint(api_bp)

    # Set the frontend directory (adjust if your folder structure differs)
    # This assumes backend/ is one level below the project root,
    # and frontend/ is at the same level as backend/.
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    frontend_dir = os.path.join(base_dir, "frontend")

    @app.route('/')
    def serve_index():
        return send_from_directory(frontend_dir, 'index.html')

    @app.route('/<path:path>')
    def serve_static(path):
        return send_from_directory(frontend_dir, path)

    return app