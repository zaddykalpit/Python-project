-- Enable PostGIS spatial extension
CREATE EXTENSION IF NOT EXISTS postgis;

-- 1. Kavre District Boundary Table
DROP TABLE IF EXISTS kavre_boundary CASCADE;
CREATE TABLE kavre_boundary (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    code VARCHAR(10),
    province VARCHAR(100),
    area_sqkm NUMERIC,
    geom GEOMETRY(Polygon, 4326)
);

-- Create spatial index for boundary
CREATE INDEX idx_kavre_boundary_geom ON kavre_boundary USING GIST (geom);

-- 2. Schools Spatial Table
DROP TABLE IF EXISTS schools CASCADE;
CREATE TABLE schools (
    id INT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    subtype VARCHAR(50),
    students INT,
    teachers INT,
    structure VARCHAR(150),
    geom GEOMETRY(Point, 4326)
);

-- Create spatial index for schools
CREATE INDEX idx_schools_geom ON schools USING GIST (geom);

-- 3. Hospitals Spatial Table
DROP TABLE IF EXISTS hospitals CASCADE;
CREATE TABLE hospitals (
    id INT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    subtype VARCHAR(50),
    beds INT,
    doctors INT,
    structure VARCHAR(150),
    geom GEOMETRY(Point, 4326)
);

-- Create spatial index for hospitals
CREATE INDEX idx_hospitals_geom ON hospitals USING GIST (geom);
