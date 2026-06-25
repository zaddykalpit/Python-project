/**
 * API Client wrapper to communicate with Flask backend spatial services.
 */
const ApiClient = {
    // Relative API base since frontend and backend are served from the same Flask server
    BASE_URL: "/api",

    /**
     * Helper to perform fetch requests and handle errors.
     */
    async _request(endpoint, options = {}) {
        const url = `${this.BASE_URL}${endpoint}`;
        
        try {
            const response = await fetch(url, {
                headers: {
                    "Content-Type": "application/json",
                    ...options.headers
                },
                ...options
            });

            if (!response.ok) {
                const errData = await response.json().catch(() => ({}));
                throw new Error(errData.error || `HTTP error! status: ${response.status}`);
            }

            return await response.json();
        } catch (error) {
            console.error(`API Request failed for [${url}]:`, error);
            throw error;
        }
    },

    /**
     * Fetches the Kavre District boundary GeoJSON.
     */
    async getBoundary() {
        return this._request("/boundary");
    },

    /**
     * Fetches all school points inside Kavre.
     */
    async getSchools() {
        return this._request("/exposure/schools");
    },

    /**
     * Fetches all hospital points inside Kavre.
     */
    async getHospitals() {
        return this._request("/exposure/hospitals");
    },

    /**
     * Fetches nearest hospital calculations.
     */
    async getNearestHospitals() {
        return this._request("/exposure/nearest-hospitals");
    },

    /**
     * Triggers backend rendering of a hazard raster to a PNG overlay.
     * Returns { overlay_url, bounds, type }
     */
    async getHazardOverlay(hazardType) {
        return this._request(`/hazards/${hazardType}/map`);
    },

    /**
     * Computes the combined weighted overlay and returns exposure analytics.
     * @param {Object} weights { flood_weight, landslide_weight, earthquake_weight }
     */
    async calculateRisk(weights) {
        return this._request("/risk/calculate", {
            method: "POST",
            body: JSON.stringify(weights)
        });
    }
};
