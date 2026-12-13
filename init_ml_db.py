import sqlite3
import os
import json
import random
from datetime import datetime, timedelta

DB_PATH = "skywatch.sqlite"
DATA_DIR = os.path.join("data", "ml_datasets")
os.makedirs(DATA_DIR, exist_ok=True)

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# 1. Create tables
cur.executescript("""
CREATE TABLE IF NOT EXISTS ml_datasets (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    file_type TEXT DEFAULT 'CSV',
    file_path TEXT,
    row_count INTEGER DEFAULT 0,
    column_count INTEGER DEFAULT 0,
    missing_count INTEGER DEFAULT 0,
    columns_json TEXT,
    schema_json TEXT,
    validation_status TEXT DEFAULT 'Ready',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ml_models (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    algorithm_type TEXT NOT NULL,
    version TEXT DEFAULT 'v1.0',
    configuration_json TEXT,
    status TEXT DEFAULT 'Available',
    purpose TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ml_analyses (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    model_id TEXT,
    algorithm TEXT NOT NULL,
    feature_columns TEXT,
    parameters TEXT,
    date_from TEXT,
    date_to TEXT,
    status TEXT DEFAULT 'Pending',
    progress REAL DEFAULT 0.0,
    records_processed INTEGER DEFAULT 0,
    flagged_records INTEGER DEFAULT 0,
    metrics_json TEXT,
    error_message TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS ml_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id TEXT NOT NULL,
    flight_id TEXT,
    timestamp TEXT,
    anomaly_score REAL,
    model_label TEXT,
    severity TEXT DEFAULT 'Review',
    supporting_features TEXT,
    review_status TEXT DEFAULT 'Needs Review',
    raw_data_json TEXT,
    FOREIGN KEY(analysis_id) REFERENCES ml_analyses(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS ml_experiments (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    dataset_id TEXT NOT NULL,
    algorithms TEXT,
    evaluation_method TEXT DEFAULT 'unsupervised',
    status TEXT DEFAULT 'Pending',
    summary_json TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS ml_experiment_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    experiment_id TEXT NOT NULL,
    algorithm TEXT NOT NULL,
    parameters TEXT,
    metrics_json TEXT,
    runtime_seconds REAL,
    flagged_count INTEGER,
    status TEXT DEFAULT 'Completed',
    error_message TEXT,
    FOREIGN KEY(experiment_id) REFERENCES ml_experiments(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS ml_review_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id INTEGER NOT NULL,
    review_status TEXT NOT NULL,
    notes TEXT,
    reviewer TEXT DEFAULT 'Operator',
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(result_id) REFERENCES ml_results(id) ON DELETE CASCADE
);
""")

print("Database tables created successfully.")

# 2. Seed Default Models
default_models = [
    (
        "MDL-IF-01",
        "Isolation Forest",
        "isolation_forest",
        "v1.0",
        json.dumps({"n_estimators": 200, "contamination": "auto", "max_samples": "auto", "random_state": 42}),
        "Available",
        "Primary baseline for mixed flight-operation features."
    ),
    (
        "MDL-LOF-01",
        "Local Outlier Factor",
        "lof",
        "v1.0",
        json.dumps({"n_neighbors": 20, "contamination": 0.02, "novelty": False}),
        "Available",
        "Finds records that differ from their local neighbourhood."
    ),
    (
        "MDL-OCSVM-01",
        "One-Class SVM",
        "one_class_svm",
        "v1.0",
        json.dumps({"kernel": "rbf", "nu": 0.05, "gamma": "scale"}),
        "Available",
        "Learns a boundary around expected operating patterns; requires careful scaling and tuning."
    )
]

for m in default_models:
    cur.execute("""
        INSERT INTO ml_models (id, name, algorithm_type, version, configuration_json, status, purpose)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            name=excluded.name,
            algorithm_type=excluded.algorithm_type,
            configuration_json=excluded.configuration_json,
            purpose=excluded.purpose
    """, m)

print("Default models seeded.")

# 3. Generate Realistic Aviation Datasets
airlines = ["AIC", "IGO", "SEJ", "VTI", "AXB", "EMR", "QTR", "BAW", "SIA", "GOW"]

def generate_runway_dataset(filepath, n_rows=2418):
    headers = ["flight_id", "timestamp", "runway", "altitude", "groundspeed", "vertical_rate", "track", "occupancy_sec", "wind_kt"]
    rows = []
    base_time = datetime(2026, 11, 10, 6, 0, 0)
    
    for i in range(n_rows):
        dt = base_time + timedelta(minutes=i * 4 + random.randint(0, 120))
        fid = f"{random.choice(airlines)}{random.randint(100, 9999)}"
        rwy = random.choice(["27", "09"])
        
        # 98% normal approach/landing, 2% anomalies
        is_anom = random.random() < 0.015
        if not is_anom:
            alt = random.randint(1800, 3200) # ft AGL around approach
            gs = random.randint(125, 160) # knots
            vr = random.randint(-850, -500) # ft/min
            track = 268 + random.randint(-4, 4) if rwy == "27" else 88 + random.randint(-4, 4)
            occ = random.randint(45, 68)
            wind = random.randint(4, 14)
        else:
            # anomaly: unstable approach, fast descent, or long occupancy
            anom_type = random.choice(["high_sink", "high_speed", "long_occupancy", "tail_approach"])
            if anom_type == "high_sink":
                alt = random.randint(1500, 2400)
                gs = random.randint(155, 185)
                vr = random.randint(-1600, -1200) # Rapid altitude drop!
                track = 270 if rwy == "27" else 90
                occ = random.randint(55, 75)
                wind = random.randint(8, 18)
            elif anom_type == "high_speed":
                alt = random.randint(1800, 2600)
                gs = random.randint(195, 230) # Way too fast for final approach!
                vr = random.randint(-900, -600)
                track = 270 if rwy == "27" else 90
                occ = random.randint(50, 70)
                wind = random.randint(6, 15)
            elif anom_type == "long_occupancy":
                alt = 2024
                gs = random.randint(15, 35)
                vr = 0
                track = 270 if rwy == "27" else 90
                occ = random.randint(110, 180) # Runway blocked too long!
                wind = random.randint(5, 12)
            else:
                alt = random.randint(2200, 3000)
                gs = random.randint(140, 170)
                vr = random.randint(-700, -500)
                track = 315 # Track deviation
                occ = random.randint(50, 65)
                wind = random.randint(16, 26)
        
        rows.append([fid, dt.strftime("%Y-%m-%d %H:%M:%S"), rwy, alt, gs, vr, track, occ, wind])
        
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(",".join(headers) + "\n")
        for r in rows:
            f.write(",".join(str(x) for x in r) + "\n")
    return len(rows), len(headers), headers

def generate_atc_dataset(filepath, n_rows=1830):
    headers = ["flight_id", "timestamp", "sector", "altitude", "groundspeed", "vertical_rate", "track", "squawk"]
    rows = []
    base_time = datetime(2026, 11, 10, 0, 0, 0)
    sectors = ["HYD_APP_NORTH", "HYD_APP_SOUTH", "HYD_DIR", "HYD_TWR"]
    
    for i in range(n_rows):
        dt = base_time + timedelta(minutes=i * 5 + random.randint(0, 90))
        fid = f"{random.choice(airlines)}{random.randint(100, 9999)}"
        sector = random.choice(sectors)
        is_anom = random.random() < 0.012
        if not is_anom:
            alt = random.randint(3000, 18000)
            gs = random.randint(220, 380)
            vr = random.randint(-1200, 1200)
            track = random.randint(0, 359)
            squawk = f"{random.randint(2000, 6500):04d}"
        else:
            anom_type = random.choice(["squawk_emergency", "level_bust", "holding_extended"])
            if anom_type == "squawk_emergency":
                alt = random.randint(6000, 14000)
                gs = random.randint(200, 300)
                vr = random.randint(-1800, -800)
                track = random.randint(0, 359)
                squawk = random.choice(["7700", "7600", "7500"]) # Emergency squawk
            elif anom_type == "level_bust":
                alt = random.randint(4000, 10000)
                gs = random.randint(280, 420)
                vr = random.randint(2800, 4200) # Unusually steep climb
                track = random.randint(0, 359)
                squawk = f"{random.randint(2000, 6500):04d}"
            else:
                alt = random.randint(7000, 9000)
                gs = random.randint(190, 230)
                vr = random.randint(-200, 200)
                track = random.randint(0, 359)
                squawk = f"{random.randint(2000, 6500):04d}"
        rows.append([fid, dt.strftime("%Y-%m-%d %H:%M:%S"), sector, alt, gs, vr, track, squawk])
        
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(",".join(headers) + "\n")
        for r in rows:
            f.write(",".join(str(x) for x in r) + "\n")
    return len(rows), len(headers), headers

def generate_trajectory_dataset(filepath, n_rows=960):
    headers = ["flight_id", "timestamp", "altitude", "groundspeed", "vertical_rate", "track", "distance_nm", "glidepath_dev_deg", "flaps_deg", "pitch_deg", "bank_deg"]
    rows = []
    base_time = datetime(2026, 11, 12, 8, 0, 0)
    for i in range(n_rows):
        dt = base_time + timedelta(minutes=i * 7 + random.randint(0, 50))
        fid = f"{random.choice(airlines)}{random.randint(100, 9999)}"
        is_anom = random.random() < 0.018
        if not is_anom:
            dist = round(random.uniform(2.0, 15.0), 1)
            alt = int(dist * 318 + 2024 + random.randint(-100, 100))
            gs = random.randint(130, 165)
            vr = random.randint(-850, -600)
            track = 270 + random.randint(-3, 3)
            dev = round(random.uniform(-0.3, 0.3), 2)
            flaps = random.choice([25, 30, 40])
            pitch = round(random.uniform(1.5, 3.5), 1)
            bank = round(random.uniform(-3.0, 3.0), 1)
        else:
            dist = round(random.uniform(2.0, 12.0), 1)
            alt = int(dist * 318 + 2024 + random.choice([-600, 800]))
            gs = random.randint(170, 220)
            vr = random.randint(-1800, -1100)
            track = 270 + random.randint(-18, 18)
            dev = round(random.choice([-1.2, 1.4]), 2)
            flaps = 15
            pitch = round(random.uniform(-2.0, 6.5), 1)
            bank = round(random.choice([-16.0, 18.0]), 1)
        rows.append([fid, dt.strftime("%Y-%m-%d %H:%M:%S"), alt, gs, vr, track, dist, dev, flaps, pitch, bank])
        
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(",".join(headers) + "\n")
        for r in rows:
            f.write(",".join(str(x) for x in r) + "\n")
    return len(rows), len(headers), headers

# Create the CSV files
ds1_path = os.path.join(DATA_DIR, "Runway_Operations_Sample.csv")
r1, c1, cols1 = generate_runway_dataset(ds1_path, 2418)

ds2_path = os.path.join(DATA_DIR, "ATC_Movements_Sample.csv")
r2, c2, cols2 = generate_atc_dataset(ds2_path, 1830)

ds3_path = os.path.join(DATA_DIR, "Flight_Trajectories_Sample.csv")
r3, c3, cols3 = generate_trajectory_dataset(ds3_path, 960)

# Seed datasets in sqlite
datasets = [
    (
        "ds-runway-demo",
        "Runway Operations Sample.csv",
        "Runway approach speed, vertical rate, occupancy time and track alignment records for VOHS RWY 09/27.",
        "CSV",
        ds1_path,
        r1,
        c1,
        0,
        json.dumps(cols1),
        json.dumps({"numeric_columns": ["altitude", "groundspeed", "vertical_rate", "track", "occupancy_sec", "wind_kt"]}),
        "Ready"
    ),
    (
        "ds-atc-demo",
        "ATC Movements Sample.csv",
        "Terminal radar surveillance records containing squawk codes, sector handoffs, and altitude profiles.",
        "CSV",
        ds2_path,
        r2,
        c2,
        0,
        json.dumps(cols2),
        json.dumps({"numeric_columns": ["altitude", "groundspeed", "vertical_rate", "track"]}),
        "Ready"
    ),
    (
        "ds-trajectory-demo",
        "Flight Trajectories Sample.csv",
        "Precision final approach telemetry including glidepath deviation, pitch, bank and flap configuration.",
        "CSV",
        ds3_path,
        r3,
        c3,
        0,
        json.dumps(cols3),
        json.dumps({"numeric_columns": ["altitude", "groundspeed", "vertical_rate", "track", "distance_nm", "glidepath_dev_deg", "flaps_deg", "pitch_deg", "bank_deg"]}),
        "Ready"
    )
]

for d in datasets:
    cur.execute("""
        INSERT INTO ml_datasets (id, name, description, file_type, file_path, row_count, column_count, missing_count, columns_json, schema_json, validation_status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            name=excluded.name,
            description=excluded.description,
            file_path=excluded.file_path,
            row_count=excluded.row_count,
            column_count=excluded.column_count,
            missing_count=excluded.missing_count,
            columns_json=excluded.columns_json,
            schema_json=excluded.schema_json,
            validation_status=excluded.validation_status
    """, d)

print("Sample datasets created and seeded.")

conn.commit()
conn.close()
