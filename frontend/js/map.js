/**
 * Map Controller - Manages Leaflet initialization, vector layers, raster overlays, and popups.
 */
const MapController = {
    map: null,
    boundaryLayer: null,
    schoolsLayer: null,
    hospitalsLayer: null,
    
    // Active raster overlays
    activeRasterOverlay: null,
    rasterOverlays: {
        flood: null,
        landslide: null,
        earthquake: null,
        population: null,
        risk: null
    },

    // Bounding boxes and configurations
    boundaryGeoJSON: null,
    
    /**
     * Initializes the Leaflet map.
     */
    init(mapId) {
        // Center of Kavre District: 27.55 N, 85.55 E
        this.map = L.map(mapId, {
            center: [27.55, 85.55],
            zoom: 11,
            minZoom: 10,
            maxZoom: 14,
            zoomControl: false // Position zoom control elsewhere to look cleaner
        });

        // Add Zoom Control to the top-right
        L.control.zoom({
            position: 'topright'
        }).addTo(this.map);

        // Define Base Layers
        const cartoDark = L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>',
            subdomains: 'abcd',
            maxZoom: 20
        });

        const osmLayer = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
            maxZoom: 19
        });

        const googleStreets = L.tileLayer('http://{s}.google.com/vt/lyrs=m&x={x}&y={y}&z={z}', {
            maxZoom: 20,
            subdomains: ['mt0','mt1','mt2','mt3'],
            attribution: '&copy; <a href="https://www.google.com/maps">Google</a>'
        });
        
        const googleSatellite = L.tileLayer('http://{s}.google.com/vt/lyrs=s&x={x}&y={y}&z={z}', {
            maxZoom: 20,
            subdomains: ['mt0','mt1','mt2','mt3'],
            attribution: '&copy; <a href="https://www.google.com/maps">Google</a>'
        });

        // Add default layer
        cartoDark.addTo(this.map);

        // Add Layer Control
        const baseMaps = {
            "Dark Map (Carto)": cartoDark,
            "OpenStreetMap": osmLayer,
            "Google Streets": googleStreets,
            "Google Satellite": googleSatellite
        };

        L.control.layers(baseMaps, null, { position: 'topleft' }).addTo(this.map);
        
        console.log("Leaflet map initialized with multiple basemaps.");
    },

    /**
     * Loads and renders the district boundary.
     */
    renderBoundary(geojson) {
        this.boundaryGeoJSON = geojson;
        
        // Remove existing if present
        if (this.boundaryLayer) {
            this.boundaryLayer.remove();
        }

        // Style: sleek, semi-transparent purple border with no fill
        this.boundaryLayer = L.geoJSON(geojson, {
            style: {
                color: "#818cf8", // Indigo
                weight: 2,
                opacity: 0.8,
                fillColor: "#818cf8",
                fillOpacity: 0.03,
                dashArray: "4, 4"
            }
        }).addTo(this.map);

        // Zoom to fit boundary
        this.map.fitBounds(this.boundaryLayer.getBounds(), {
            padding: [20, 20]
        });
    },

    /**
     * Renders schools with custom HTML icons and popups.
     */
    renderSchools(geojson, sampledRisk = null) {
        if (this.schoolsLayer) {
            this.schoolsLayer.remove();
        }

        // Create a lookup map for sampled risk if available
        const riskLookup = {};
        if (sampledRisk) {
            sampledRisk.forEach(s => {
                riskLookup[s.id] = s;
            });
        }

        // Custom HTML marker for schools
        const createSchoolIcon = (feature) => {
            let riskClass = "low";
            const id = feature.properties.id;
            if (riskLookup[id]) {
                riskClass = riskLookup[id].risk_category;
            }
            
            return L.divIcon({
                className: 'custom-marker-container',
                html: `<div class="marker-pin marker-school marker-risk-${riskClass}">
                         <i class="marker-inner-icon">📖</i>
                       </div>`,
                iconSize: [28, 28],
                iconAnchor: [14, 28]
            });
        };

        this.schoolsLayer = L.geoJSON(geojson, {
            pointToLayer: (feature, latlng) => {
                return L.marker(latlng, { icon: createSchoolIcon(feature) });
            },
            onEachFeature: (feature, layer) => {
                const props = feature.properties;
                const rData = riskLookup[props.id];
                
                let riskHTML = "";
                if (rData) {
                    riskHTML = `
                        <tr>
                            <td class="label">Multi-Hazard Risk</td>
                            <td class="value"><span class="badge-risk ${rData.risk_category}">${(rData.risk_score*100).toFixed(0)}% (${rData.risk_category})</span></td>
                        </tr>
                        <tr>
                            <td class="label">Flood Susceptibility</td>
                            <td class="value">${(rData.hazards.flood*100).toFixed(0)}%</td>
                        </tr>
                        <tr>
                            <td class="label">Landslide Susceptibility</td>
                            <td class="value">${(rData.hazards.landslide*100).toFixed(0)}%</td>
                        </tr>
                        <tr>
                            <td class="label">Earthquake Hazard</td>
                            <td class="value">${(rData.hazards.earthquake*100).toFixed(0)}%</td>
                        </tr>
                    `;
                }

                const popupContent = `
                    <div class="map-popup">
                        <h4 style="margin-bottom:4px; font-weight:700; color:#3b82f6;">🏫 ${props.name}</h4>
                        <span style="font-size:10px; text-transform:uppercase; color:#9ca3af; font-weight:600;">${props.subtype} School</span>
                        <table class="popup-table">
                            <tr>
                                <td class="label">Students / Teachers</td>
                                <td class="value">${props.students} / ${props.teachers}</td>
                            </tr>
                            <tr>
                                <td class="label">Building Structure</td>
                                <td class="value" style="font-size:9px; max-width:120px; white-space:normal;">${props.structure}</td>
                            </tr>
                            ${riskHTML}
                        </table>
                    </div>
                `;
                layer.bindPopup(popupContent);
            }
        });

        // Add to map if checkbox is checked
        if (document.getElementById("layer-schools").checked) {
            this.schoolsLayer.addTo(this.map);
        }
    },

    /**
     * Renders hospitals with custom HTML icons and popups.
     */
    renderHospitals(geojson, sampledRisk = null) {
        if (this.hospitalsLayer) {
            this.hospitalsLayer.remove();
        }

        const riskLookup = {};
        if (sampledRisk) {
            sampledRisk.forEach(h => {
                riskLookup[h.id] = h;
            });
        }

        // Custom HTML marker for hospitals
        const createHospitalIcon = (feature) => {
            let riskClass = "low";
            const id = feature.properties.id;
            if (riskLookup[id]) {
                riskClass = riskLookup[id].risk_category;
            }
            
            return L.divIcon({
                className: 'custom-marker-container',
                html: `<div class="marker-pin marker-hospital marker-risk-${riskClass}">
                         <i class="marker-inner-icon">➕</i>
                       </div>`,
                iconSize: [28, 28],
                iconAnchor: [14, 28]
            });
        };

        this.hospitalsLayer = L.geoJSON(geojson, {
            pointToLayer: (feature, latlng) => {
                return L.marker(latlng, { icon: createHospitalIcon(feature) });
            },
            onEachFeature: (feature, layer) => {
                const props = feature.properties;
                const rData = riskLookup[props.id];
                
                let riskHTML = "";
                if (rData) {
                    riskHTML = `
                        <tr>
                            <td class="label">Multi-Hazard Risk</td>
                            <td class="value"><span class="badge-risk ${rData.risk_category}">${(rData.risk_score*100).toFixed(0)}% (${rData.risk_category})</span></td>
                        </tr>
                        <tr>
                            <td class="label">Flood Susceptibility</td>
                            <td class="value">${(rData.hazards.flood*100).toFixed(0)}%</td>
                        </tr>
                        <tr>
                            <td class="label">Landslide Susceptibility</td>
                            <td class="value">${(rData.hazards.landslide*100).toFixed(0)}%</td>
                        </tr>
                        <tr>
                            <td class="label">Earthquake Hazard</td>
                            <td class="value">${(rData.hazards.earthquake*100).toFixed(0)}%</td>
                        </tr>
                    `;
                }

                const popupContent = `
                    <div class="map-popup">
                        <h4 style="margin-bottom:4px; font-weight:700; color:#ef4444;">🏥 ${props.name}</h4>
                        <span style="font-size:10px; text-transform:uppercase; color:#9ca3af; font-weight:600;">${props.subtype}</span>
                        <table class="popup-table">
                            <tr>
                                <td class="label">Beds / Doctors</td>
                                <td class="value">${props.beds} / ${props.doctors}</td>
                            </tr>
                            <tr>
                                <td class="label">Building Structure</td>
                                <td class="value" style="font-size:9px; max-width:120px; white-space:normal;">${props.structure}</td>
                            </tr>
                            ${riskHTML}
                        </table>
                    </div>
                `;
                layer.bindPopup(popupContent);
            }
        });

        // Add to map if checkbox is checked
        if (document.getElementById("layer-hospitals").checked) {
            this.hospitalsLayer.addTo(this.map);
        }
    },

    /**
     * Toggles vector layers based on UI checkboxes.
     */
    toggleVectorLayer(layerName, show) {
        const layer = layerName === "schools" ? this.schoolsLayer : this.hospitalsLayer;
        if (!layer) return;
        
        if (show) {
            layer.addTo(this.map);
        } else {
            layer.remove();
        }
    },

    /**
     * Loads and renders a raster overlay on the map.
     */
    setRasterOverlay(overlayUrl, bounds, type) {
        // Clear active raster overlay
        if (this.activeRasterOverlay) {
            this.activeRasterOverlay.remove();
            this.activeRasterOverlay = null;
        }

        if (!overlayUrl) {
            this.updateLegend(null);
            return; // Clean basemap only
        }

        // Create L.imageOverlay
        // Note: bounds is [[lat_min, lon_min], [lat_max, lon_max]]
        this.activeRasterOverlay = L.imageOverlay(overlayUrl, bounds, {
            opacity: 0.75,
            interactive: false
        }).addTo(this.map);

        // Update Legend Styling
        this.updateLegend(type);
    },

    /**
     * Updates the map legend based on active overlay type.
     */
    updateLegend(type) {
        const legend = document.getElementById("map-legend");
        const title = document.getElementById("legend-title");
        const gradient = document.getElementById("legend-gradient");
        
        if (!type) {
            legend.style.display = "none";
            return;
        }

        legend.style.display = "block";
        
        // Remove all gradient classes
        gradient.className = "legend-gradient";
        
        // Setup titles and classes
        if (type === "flood") {
            title.innerText = "Flood Susceptibility";
            gradient.classList.add("flood-gradient");
        } else if (type === "landslide") {
            title.innerText = "Landslide Susceptibility";
            gradient.classList.add("landslide-gradient");
        } else if (type === "earthquake") {
            title.innerText = "Earthquake PGA";
            gradient.classList.add("earthquake-gradient");
        } else if (type === "population") {
            title.innerText = "Population Density";
            gradient.classList.add("population-gradient");
        } else if (type === "risk") {
            title.innerText = "Combined Multi-Hazard Risk";
            gradient.classList.add("risk-gradient");
        }
    }
};
