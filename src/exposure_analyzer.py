import os
import psycopg2

# DB Settings (matching config.py)
DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = os.environ.get("DB_PORT", "5432")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "12345678")
DB_NAME = os.environ.get("DB_NAME", "risk_dashboard")

def get_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME
    )

def print_table(title, headers, rows):
    print("=" * 70)
    print(f" {title.upper()}")
    print("=" * 70)
    
    # Calculate column widths
    widths = [len(h) for h in headers]
    for row in rows:
        for idx, val in enumerate(row):
            widths[idx] = max(widths[idx], len(str(val)))
            
    # Print headers
    header_line = " | ".join(f"{str(headers[i]).ljust(widths[i])}" for i in range(len(headers)))
    print(header_line)
    print("-" * (sum(widths) + 3 * (len(headers) - 1)))
    
    # Print rows
    for row in rows:
        row_line = " | ".join(f"{str(row[i]).ljust(widths[i])}" for i in range(len(row)))
        print(row_line)
    print("=" * 70 + "\n")

def run_spatial_diagnostics():
    try:
        conn = get_connection()
        cursor = conn.cursor()
    except Exception as e:
        print(f"Error connecting to database: {e}")
        print("Ensure PostgreSQL is running and load_data.py has been executed.")
        return

    # 1. Nearest Hospital Query
    print("Executing Spatial Nearest-Neighbor (KNN) Analysis...")
    knn_query = """
        SELECT 
            s.name AS school_name,
            s.students AS students,
            h.name AS hospital_name,
            ROUND(ST_Distance(s.geom::geography, h.geom::geography)::numeric, 1) AS distance_meters
        FROM 
            schools s
        CROSS JOIN LATERAL (
            SELECT name, geom 
            FROM hospitals 
            ORDER BY geom <-> s.geom 
            LIMIT 1
        ) h
        ORDER BY distance_meters DESC
        LIMIT 10;
    """
    cursor.execute(knn_query)
    rows = cursor.fetchall()
    print_table(
        "Top 10 Schools Furthest from Nearest Hospital (Emergency Risk)",
        ["School Name", "Students", "Nearest Hospital", "Distance (m)"],
        rows
    )

    # 2. Proximity Buffering (within 1.5km of critical hospitals)
    print("Executing Buffer Proximity Analysis (DWithin)...")
    buffer_query = """
        SELECT 
            s.name AS school_name,
            s.students AS student_count,
            h.name AS hospital_name,
            ROUND(ST_Distance(s.geom::geography, h.geom::geography)::numeric, 1) AS distance_meters
        FROM 
            schools s,
            hospitals h
        WHERE 
            ST_DWithin(s.geom::geography, h.geom::geography, 1500)
            AND h.subtype IN ('District Hospital', 'Primary Health Center')
        ORDER BY distance_meters ASC
        LIMIT 10;
    """
    cursor.execute(buffer_query)
    rows = cursor.fetchall()
    print_table(
        "Schools Within 1.5km of Major Emergency Hospital",
        ["School Name", "Students", "Hospital Name", "Distance (m)"],
        rows
    )

    # 3. Structural Vulnerability Assessment
    print("Executing Structural Vulnerability Aggregation...")
    struct_query = """
        SELECT 
            'School' AS facility_type,
            structure,
            COUNT(*) AS total_facilities,
            SUM(students) AS total_capacity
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
            facility_type, total_facilities DESC;
    """
    cursor.execute(struct_query)
    rows = cursor.fetchall()
    print_table(
        "Infrastructure Building Structure Vulnerability Assessment",
        ["Facility Type", "Building Structure Type", "Count", "Total Capacity (Students/Beds)"],
        rows
    )

    cursor.close()
    conn.close()

if __name__ == "__main__":
    run_spatial_diagnostics()
