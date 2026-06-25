# Data Sources

This document outlines the primary data sources used (or intended to be used) for the Disaster Risk Intelligence Dashboard.

## 📁 1. Boundaries (`data/boundaries/`)

| Dataset | Format | Link |
| :--- | :--- | :--- |
| **NepalAdminGIS (Official)** | Shapefile | [github.com/shravan-ghimire/NepalAdminGIS](https://github.com/shravan-ghimire/NepalAdminGIS) |
| Map of Nepal | GeoJSON | [github.com/opentechcommunity/map-of-nepal](https://github.com/opentechcommunity/map-of-nepal) |
| HDX Nepal Boundaries | GeoJSON/Shapefile | [data.humdata.org](https://data.humdata.org) |

**Note**: We are currently fetching the **Map of Nepal** Kavre boundary automatically.

## 📁 2. Hazard Data (`data/hazard/`)

| Hazard Type | Source | Format | Link |
| :--- | :--- | :--- | :--- |
| **Flood** | NASA Earthdata | GeoTIFF | [earthdata.nasa.gov](https://earthdata.nasa.gov/) |
| **Landslide** | Zenodo (1.9GB) | GeoTIFF | [zenodo.org](https://zenodo.org/) |
| **Earthquake** | METEOR Project | Raster/CSV | [meteor-project.org](https://meteor-project.org/) |

## 📁 3. Exposure Data (`data/exposure/`)

| Exposure Type | Source | Format | Link |
| :--- | :--- | :--- | :--- |
| **Population** | WorldPop Hub | GeoTIFF | [worldpop.org](https://www.worldpop.org/) |
| **Schools** | HDX (HOT OSM) | GeoJSON | [HDX Education Facilities](https://data.humdata.org/dataset/hotosm_npl_education_facilities) |
| **Hospitals** | HDX (HOT OSM) | GeoJSON | [HDX Health Facilities](https://data.humdata.org/dataset/hotosm_npl_health_facilities) |

## 📁 4. Kavre District (`data/kavre/`)

| Dataset | Source | Format |
| :--- | :--- | :--- |
| **Kavre District Extract** | Extract from map-of-nepal | GeoJSON |

---
*Note: If real raster datasets are not present in the respective `data/` subdirectories, the system's `src/data_loader.py` script will automatically generate synthetic baseline data constrained to the real Kavre boundary for demonstration purposes.*
