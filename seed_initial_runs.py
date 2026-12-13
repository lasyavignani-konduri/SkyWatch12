import sqlite3
import json
from datetime import datetime

conn = sqlite3.connect("skywatch.sqlite")
cur = conn.cursor()

# 1. Seed Initial Analyses
analyses = [
    (
        "AN-2026-001",
        "Runway Occupancy Anomaly Scan",
        "ds-runway-demo",
        "MDL-IF-01",
        "Isolation Forest",
        json.dumps(["altitude", "groundspeed", "vertical_rate", "track", "occupancy_sec", "wind_kt"]),
        json.dumps({"n_estimators": 200, "contamination": "auto", "max_samples": "auto"}),
        "2026-11-10",
        "2026-11-18",
        "Pending"
    ),
    (
        "AN-2026-002",
        "Traffic Pattern Review",
        "ds-atc-demo",
        "MDL-LOF-01",
        "Local Outlier Factor",
        json.dumps(["altitude", "groundspeed", "vertical_rate", "track"]),
        json.dumps({"n_neighbors": 20, "contamination": "0.02"}),
        "2026-11-10",
        "2026-11-18",
        "Pending"
    ),
    (
        "AN-2026-003",
        "Flight Trajectory Boundary Scan",
        "ds-trajectory-demo",
        "MDL-OCSVM-01",
        "One-Class SVM",
        json.dumps(["altitude", "groundspeed", "vertical_rate", "distance_nm", "glidepath_dev_deg"]),
        json.dumps({"kernel": "rbf", "nu": 0.05, "gamma": "scale"}),
        "2026-11-12",
        "2026-11-18",
        "Pending"
    )
]

for a in analyses:
    cur.execute("""
        INSERT INTO ml_analyses (
            id, name, dataset_id, model_id, algorithm, feature_columns, parameters, date_from, date_to, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            name=excluded.name,
            algorithm=excluded.algorithm,
            status='Pending'
    """, a)

# 2. Seed Initial Experiment
cur.execute("""
    INSERT INTO ml_experiments (
        id, name, description, dataset_id, algorithms, evaluation_method, status
    ) VALUES (
        'EXP-001',
        'Runway Anomaly Baseline Comparison',
        'Compare Isolation Forest vs Local Outlier Factor on runway occupancy and speed vectors.',
        'ds-runway-demo',
        ?,
        'unsupervised',
        'Pending'
    )
    ON CONFLICT(id) DO UPDATE SET
        name=excluded.name,
        status='Pending'
""", (json.dumps(["isolation_forest", "lof", "one_class_svm"]),))

conn.commit()
conn.close()
print("Analyses and experiment seeded.")
