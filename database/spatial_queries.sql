-- =====================================================================
-- Spatial Queries for Multi-Hazard Disaster Risk Intelligence Dashboard
-- Target Database: PostgreSQL/PostGIS (risk_dashboard)
-- =====================================================================

-- 1. Nearest Hospital for Each School (Spatial Join using the <-> Distance Operator)
-- This query computes the closest hospital for each school, useful for emergency evacuation planning.
-- The <-> operator utilizes the 2D spatial index for extremely fast K-Nearest Neighbor (KNN) searches.
SELECT 
    s.id AS school_id,
    s.name AS school_name,
    s.students AS school_students,
    h.id AS nearest_hospital_id,
    h.name AS nearest_hospital_name,
    h.subtype AS hospital_type,
    ROUND(ST_Distance(s.geom::geography, h.geom::geography)::numeric, 1) AS distance_meters
FROM 
    schools s
CROSS JOIN LATERAL (
    SELECT id, name, subtype, geom 
    FROM hospitals 
    ORDER BY geom <-> s.geom 
    LIMIT 1
) h
ORDER BY 
    distance_meters DESC;


-- 2. Buffer Analysis: Schools and Hospitals in Close Proximity
-- Find all schools that are within 1.5 kilometers of a major hospital (District Hospital or Primary Health Center).
SELECT 
    s.name AS school_name,
    s.students AS student_count,
    h.name AS hospital_name,
    h.subtype AS hospital_type,
    ROUND(ST_Distance(s.geom::geography, h.geom::geography)::numeric, 1) AS distance_meters
FROM 
    schools s,
    hospitals h
WHERE 
    ST_DWithin(s.geom::geography, h.geom::geography, 1500)
    AND h.subtype IN ('District Hospital', 'Primary Health Center')
ORDER BY 
    distance_meters ASC;


-- 3. Structure Vulnerability Summary
-- Group schools and hospitals by their building structure to assess structural vulnerability.
SELECT 
    'School' AS facility_type,
    structure,
    COUNT(*) AS total_facilities,
    SUM(students) AS total_affected_capacity
FROM 
    schools
GROUP BY 
    structure
UNION ALL
SELECT 
    'Hospital' AS facility_type,
    structure,
    COUNT(*),
    SUM(beds)
FROM 
    hospitals
GROUP BY 
    structure
ORDER BY 
    facility_type, 
    total_facilities DESC;


-- 4. Spatial Containment Check
-- Ensure all schools and hospitals are strictly contained within the Kavre district boundary.
-- (Verifies data integrity)
SELECT 
    f.facility_type,
    COUNT(*) as inside_boundary,
    (SELECT COUNT(*) FROM schools) + (SELECT COUNT(*) FROM hospitals) as total_count
FROM (
    SELECT 'School' as facility_type, s.id FROM schools s, kavre_boundary b WHERE ST_Contains(b.geom, s.geom)
    UNION ALL
    SELECT 'Hospital' as facility_type, h.id FROM hospitals h, kavre_boundary b WHERE ST_Contains(b.geom, h.geom)
) f
GROUP BY 
    f.facility_type;
