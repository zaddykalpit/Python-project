/**
 * UI Controller - Manages user input, slider balancing, charts, tables, and application state.
 */
const UIController = {
    // Current weights (must sum to 100)
    weights: {
        flood: 40,
        landslide: 40,
        earthquake: 20
    },

    // Chart.js instances
    charts: {
        area: null,
        population: null,
        facilities: null
    },

    // Cache vector data once loaded to avoid repeatedly querying
    boundaryGeoJSON: null,
    schoolsGeoJSON: null,
    hospitalsGeoJSON: null,

    /**
     * Initializes UI bindings, event listeners, and default charts.
     */
    async init() {
        // Initialize Lucide Icons
        lucide.createIcons();

        this.setupSliderBalancing();
        this.setupEventListeners();
        this.initializeDefaultCharts();
        
        // Show loading spinner
        this.setMapLoader(true, "Loading Kavre district baseline data...");

        try {
            // 1. Fetch district boundary
            this.boundaryGeoJSON = await ApiClient.getBoundary();
            MapController.renderBoundary(this.boundaryGeoJSON);

            // 2. Fetch schools and hospitals
            this.schoolsGeoJSON = await ApiClient.getSchools();
            this.hospitalsGeoJSON = await ApiClient.getHospitals();
            
            // Render baseline markers (default all low risk until calculated)
            MapController.renderSchools(this.schoolsGeoJSON);
            MapController.renderHospitals(this.hospitalsGeoJSON);
            
            console.log("Baseline spatial data loaded and rendered.");
        } catch (error) {
            console.error("Initialization failed:", error);
            alert("Failed to load baseline spatial data from database. Check console for details.");
        } finally {
            this.setMapLoader(false);
        }
    },

    /**
     * Slider Auto-Balancing Algorithm.
     * Keeps the sum of flood, landslide, and earthquake weights exactly 100%.
     */
    setupSliderBalancing() {
        const sliders = {
            flood: document.getElementById("weight-flood"),
            landslide: document.getElementById("weight-landslide"),
            earthquake: document.getElementById("weight-earthquake")
        };

        const labels = {
            flood: document.getElementById("val-flood"),
            landslide: document.getElementById("val-landslide"),
            earthquake: document.getElementById("val-earthquake")
        };

        const self = this;

        // Balance sliders proportionally when one is dragged
        const handleSliderInput = (activeKey, event) => {
            const newValue = parseInt(event.target.value);
            const oldValue = self.weights[activeKey];
            const diff = newValue - oldValue;

            const otherKeys = Object.keys(self.weights).filter(k => k !== activeKey);
            const otherValSum = self.weights[otherKeys[0]] + self.weights[otherKeys[1]];

            if (otherValSum > 0) {
                // Proportional reduction
                self.weights[otherKeys[0]] = Math.round(self.weights[otherKeys[0]] - diff * (self.weights[otherKeys[0]] / otherValSum));
                self.weights[otherKeys[1]] = Math.round(self.weights[otherKeys[1]] - diff * (self.weights[otherKeys[1]] / otherValSum));
            } else {
                // Split difference equally if others are zero
                self.weights[otherKeys[0]] = Math.round(self.weights[otherKeys[0]] - diff / 2);
                self.weights[otherKeys[1]] = Math.round(self.weights[otherKeys[1]] - diff / 2);
            }

            self.weights[activeKey] = newValue;

            // Ensure weights are strictly in bounds [0, 100]
            Object.keys(self.weights).forEach(k => {
                self.weights[k] = Math.max(0, Math.min(100, self.weights[k]));
            });

            // Adjust rounding errors to ensure sum is EXACTLY 100
            let currentSum = self.weights.flood + self.weights.landslide + self.weights.earthquake;
            let safetyCheck = 0;
            while (currentSum !== 100 && safetyCheck < 10) {
                const diffSum = 100 - currentSum;
                // Add/subtract difference to the slider with the largest value (excluding active slider if possible)
                let targetKey = otherKeys[0];
                if (self.weights[otherKeys[1]] > self.weights[otherKeys[0]]) {
                    targetKey = otherKeys[1];
                }
                
                self.weights[targetKey] += diffSum;
                // Clip again
                self.weights[targetKey] = Math.max(0, Math.min(100, self.weights[targetKey]));
                currentSum = self.weights.flood + self.weights.landslide + self.weights.earthquake;
                safetyCheck++;
            }

            // Sync values back to HTML controls and labels
            Object.keys(sliders).forEach(k => {
                sliders[k].value = self.weights[k];
                labels[k].innerText = `${self.weights[k]}%`;
            });
        };

        // Bind input event for smooth dragging
        Object.keys(sliders).forEach(key => {
            sliders[key].addEventListener("input", (e) => handleSliderInput(key, e));
        });
    },

    /**
     * Binds general click, checkbox, and radio inputs.
     */
    setupEventListeners() {
        // Compute Button
        document.getElementById("btn-calculate").addEventListener("click", () => this.executeRiskCalculation());

        // Vector Toggles
        document.getElementById("layer-boundary").addEventListener("change", (e) => {
            if (MapController.boundaryLayer) {
                if (e.target.checked) {
                    MapController.boundaryLayer.addTo(MapController.map);
                } else {
                    MapController.boundaryLayer.remove();
                }
            }
        });

        document.getElementById("layer-schools").addEventListener("change", (e) => {
            MapController.toggleVectorLayer("schools", e.target.checked);
        });

        document.getElementById("layer-hospitals").addEventListener("change", (e) => {
            MapController.toggleVectorLayer("hospitals", e.target.checked);
        });

        // Raster Toggles (Radio buttons)
        const rasterRadios = ["none", "flood", "landslide", "earthquake", "population", "risk"];
        rasterRadios.forEach(r => {
            document.getElementById(`raster-${r}`).addEventListener("change", async (e) => {
                if (e.target.checked) {
                    if (r === "none") {
                        MapController.setRasterOverlay(null);
                    } else if (r === "risk") {
                        // Combined risk is handled via the Compute button. If selected, trigger compute.
                        this.executeRiskCalculation();
                    } else {
                        // Load individual static rasters from backend
                        this.setMapLoader(true, `Loading ${r.toUpperCase()} hazard overlay...`);
                        try {
                            const res = await ApiClient.getHazardOverlay(r);
                            MapController.setRasterOverlay(res.overlay_url, res.bounds, r);
                        } catch (err) {
                            alert(`Failed to load ${r} hazard overlay.`);
                        } finally {
                            this.setMapLoader(false);
                        }
                    }
                }
            });
        });
    },

    /**
     * Enables / disables map loading spinner.
     */
    setMapLoader(show, text = "Processing Spatial Analysis...") {
        const loader = document.getElementById("map-loader");
        const loaderText = loader.querySelector("span");
        loaderText.innerText = text;
        
        if (show) {
            loader.classList.add("active");
        } else {
            loader.classList.remove("active");
        }
    },

    /**
     * Executes multi-hazard risk calculation via API.
     */
    async executeRiskCalculation() {
        this.setMapLoader(true, "Executing weighted overlay calculations in PostGIS & NumPy...");
        
        // Convert integer percentage weights to floats
        const apiWeights = {
            flood_weight: this.weights.flood / 100,
            landslide_weight: this.weights.slide || this.weights.landslide / 100, // accommodate either slide or landslide
            earthquake_weight: this.weights.earthquake / 100
        };
        
        // Compensate if sliders were renamed
        apiWeights.landslide_weight = this.weights.landslide / 100;

        try {
            const results = await ApiClient.calculateRisk(apiWeights);
            
            // 1. Overlay Risk Raster on Map
            MapController.setRasterOverlay(results.risk_map_url, results.bounds, "risk");
            
            // Select the "risk" radio button in UI
            document.getElementById("raster-risk").checked = true;

            // 2. Re-render markers with updated color codes reflecting their new risk values
            MapController.renderSchools(this.schoolsGeoJSON, results.all_schools_risk);
            MapController.renderHospitals(this.hospitalsGeoJSON, results.all_hospitals_risk);

            // 3. Update Statistics Cards
            document.getElementById("stat-high-area").innerText = `${results.statistics.area_percentage.high.toFixed(1)}%`;
            document.getElementById("stat-high-pop").innerText = results.statistics.population_exposed.high.toLocaleString();

            // 4. Update Chart.js Charts
            this.updateCharts(results.statistics);

            // 5. Populate Vulnerability Table
            this.populateVulnerabilityTable(results.top_vulnerable_schools, results.top_vulnerable_hospitals);
            
            console.log("Risk overlay and analytics updated successfully.");
        } catch (error) {
            alert("Risk calculation failed. Verify backend services are running.");
        } finally {
            this.setMapLoader(false);
        }
    },

    /**
     * Draws dummy charts on initial page load.
     */
    initializeDefaultCharts() {
        const themeColors = ["#10b981", "#f59e0b", "#f43f5e"]; // Emerald, Amber, Rose
        
        // Advanced Donut Options
        const getDonutOptions = (titleText) => ({
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: 'rgba(17, 24, 39, 0.9)',
                    titleFont: { family: 'Outfit', size: 13, weight: 600 },
                    bodyFont: { family: 'Inter', size: 12 },
                    padding: 10,
                    cornerRadius: 8,
                    borderColor: 'rgba(255, 255, 255, 0.1)',
                    borderWidth: 1,
                    displayColors: true,
                    boxPadding: 4
                },
                title: {
                    display: true,
                    text: titleText,
                    color: "#f3f4f6",
                    font: { family: "Outfit", size: 11, weight: 600 },
                    padding: { bottom: 2 }
                }
            },
            cutout: "70%",
            animation: { animateScale: true, animateRotate: true }
        });

        const getDonutDataset = () => [{
            data: [0, 0, 0],
            backgroundColor: [
                'rgba(16, 185, 129, 0.85)',
                'rgba(245, 158, 11, 0.85)',
                'rgba(244, 63, 94, 0.85)'
            ],
            hoverBackgroundColor: themeColors,
            borderWidth: 2,
            borderColor: "rgba(31, 41, 55, 1)", // Match card background
            hoverOffset: 6,
            borderRadius: 4,
            spacing: 2
        }];

        // A. Area Distribution (Doughnut)
        const ctxArea = document.getElementById("chart-area").getContext("2d");
        this.charts.area = new Chart(ctxArea, {
            type: "doughnut",
            data: {
                labels: ["Low Risk", "Medium Risk", "High Risk"],
                datasets: getDonutDataset()
            },
            options: {
                ...getDonutOptions("Risk Area %"),
                layout: {
                    padding: {
                        top: 2,
                        bottom: 12,
                        left: 12,
                        right: 12
                    }
                }
            }
        });

        // B. Population Exposure (Doughnut)
        const ctxPop = document.getElementById("chart-population").getContext("2d");
        this.charts.population = new Chart(ctxPop, {
            type: "doughnut",
            data: {
                labels: ["Low Risk", "Medium Risk", "High Risk"],
                datasets: getDonutDataset()
            },
            options: getDonutOptions("Exposed Population")
        });

        // C. Infrastructure Exposure (Bar)
        const ctxFac = document.getElementById("chart-facilities").getContext("2d");
        this.charts.facilities = new Chart(ctxFac, {
            type: "bar",
            data: {
                labels: ["Low Risk", "Medium Risk", "High Risk"],
                datasets: [
                    {
                        label: "Schools",
                        data: [0, 0, 0],
                        backgroundColor: "rgba(59, 130, 246, 0.7)", // Blue
                        borderColor: "#3b82f6",
                        borderWidth: 1,
                        borderRadius: 4
                    },
                    {
                        label: "Hospitals",
                        data: [0, 0, 0],
                        backgroundColor: "rgba(244, 63, 94, 0.7)", // Rose Red
                        borderColor: "#f43f5e",
                        borderWidth: 1,
                        borderRadius: 4
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        labels: {
                            color: "#9ca3af",
                            font: { family: "Inter", size: 10 }
                        }
                    }
                },
                scales: {
                    x: {
                        ticks: { color: "#9ca3af", font: { family: "Inter", size: 10 } },
                        grid: { color: "rgba(255,255,255,0.04)" }
                    },
                    y: {
                        ticks: { color: "#9ca3af", font: { family: "Inter", size: 10 } },
                        grid: { color: "rgba(255,255,255,0.04)" }
                    }
                }
            }
        });
    },

    /**
     * Updates Chart.js datasets with real calculated values.
     */
    updateCharts(stats) {
        // Update Area Chart
        this.charts.area.data.datasets[0].data = [
            stats.area_percentage.low,
            stats.area_percentage.medium,
            stats.area_percentage.high
        ];
        this.charts.area.update();

        // Update Population Chart
        this.charts.population.data.datasets[0].data = [
            stats.population_exposed.low,
            stats.population_exposed.medium,
            stats.population_exposed.high
        ];
        this.charts.population.update();

        // Update Facilities Chart
        this.charts.facilities.data.datasets[0].data = [
            stats.facilities_count.schools.low,
            stats.facilities_count.schools.medium,
            stats.facilities_count.schools.high
        ];
        this.charts.facilities.data.datasets[1].data = [
            stats.facilities_count.hospitals.low,
            stats.facilities_count.hospitals.medium,
            stats.facilities_count.hospitals.high
        ];
        this.charts.facilities.update();
    },

    /**
     * Populates the Top Vulnerable Facilities Table.
     * Merges top 3 schools and top 2 hospitals to show the top 5 critical facilities.
     */
    populateVulnerabilityTable(schools, hospitals) {
        const tbody = document.querySelector("#table-vulnerable tbody");
        tbody.innerHTML = ""; // Clear
        
        // Merge and sort
        const merged = [
            ...schools.map(s => ({ ...s, isSchool: true })),
            ...hospitals.map(h => ({ ...h, isSchool: false }))
        ];
        
        // Sort by risk score descending
        merged.sort((a, b) => b.risk_score - a.risk_score);
        
        // Take top 5
        const top5 = merged.slice(0, 5);

        if (top5.length === 0) {
            tbody.innerHTML = `<tr><td colspan="4" class="text-center text-muted py-4">No vulnerable facilities detected.</td></tr>`;
            return;
        }

        top5.forEach(f => {
            const tr = document.createElement("tr");
            
            const nameCell = `<td><strong>${f.name}</strong></td>`;
            const typeCell = `<td><span class="text-muted" style="font-size:11px;">${f.isSchool ? "🏫 School" : "🏥 Hospital"}</span></td>`;
            const riskCell = `<td><span class="badge-risk ${f.risk_category}">${(f.risk_score * 100).toFixed(0)}%</span></td>`;
            const capCell = `<td>${f.isSchool ? f.students + ' studs' : f.beds + ' beds'}</td>`;
            
            tr.innerHTML = nameCell + typeCell + riskCell + capCell;
            tbody.appendChild(tr);
        });
    }
};

// Start application when DOM is loaded
window.addEventListener("DOMContentLoaded", () => {
    MapController.init("map");
    UIController.init();
});
