"""Record Sprint 41 accuracy evaluation results in PostgreSQL."""
import os
import json
import getpass
from datetime import datetime, timezone

if not os.environ.get("PGPASSWORD"):
    pw = getpass.getpass("PostgreSQL password: ")
    os.environ["PGPASSWORD"] = pw

import psycopg2
from urllib.parse import quote_plus

host = os.environ.get("GUHMM_DB_HOST", "localhost")
port = os.environ.get("GUHMM_DB_PORT", "5432")
db = os.environ.get("GUHMM_DB_NAME", "guhmm_v2")
user = os.environ.get("GUHMM_DB_USER", "postgres")
pw = os.environ["PGPASSWORD"]
url = f"postgresql://{user}:{quote_plus(pw)}@{host}:{port}/{db}"

conn = psycopg2.connect(url)
conn.autocommit = True
cur = conn.cursor()

now = datetime.now(timezone.utc).isoformat()

# Record the accuracy evaluation
eval_data = {
    "model": "GUHMM Sprint 41",
    "auroc_4q": 0.792,
    "auroc_4q_ci_lower": 0.589,
    "auroc_4q_ci_upper": 0.939,
    "auroc_8q": 0.769,
    "auroc_8q_ci_lower": 0.621,
    "auroc_8q_ci_upper": 0.920,
    "bis_credit_gap_auroc": 0.346,
    "delong_z": 2.26,
    "delong_p": 0.0235,
    "batting_average": 0.48,
    "overall_verdict": "PARTIAL",
    "channels_significant": 2,
    "significant_channels": ["portfolio", "fx"],
    "pc1_variance_pct": 79.5,
    "hierarchy_tax_embi_r": 0.778,
    "hierarchy_tax_embi_p": 0.0000,
    "data_source": "real",
    "n_episodes": 23,
    "n_julia_sim_episodes": 14,
    "julia_sim_success_rate": 1.0,
    "julia_sim_crisis_detection": "low — baseline simulation too stable without crisis calibration",
    "wall_clock_seconds": 65.7,
    "forbes_rigobon": {
        "gfc_2008": {"raw": 0.935, "adjusted": 0.884, "contagion": True},
        "asian_1997": {"raw": 0.0, "adjusted": 0.0, "contagion": False},
        "euro_crisis_2010": {"raw": 0.961, "adjusted": 0.945, "contagion": True},
    },
    "channel_ablation": {
        "financial": {"full": 0.792, "ablated": 0.738, "delta": 0.054, "significant": False},
        "trade": {"full": 0.792, "ablated": 0.750, "delta": 0.042, "significant": False},
        "portfolio": {"full": 0.792, "ablated": 0.654, "delta": 0.138, "significant": True},
        "fx": {"full": 0.792, "ablated": 0.692, "delta": 0.100, "significant": True},
    },
}

cur.execute(
    "INSERT INTO accuracy_evaluations (evaluation_type, model, auroc, ci_lower, ci_upper, "
    "n_episodes, delong_z, delong_p, data_source, metadata) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
    ("expanding_window", "GUHMM Sprint 41", 0.792, 0.589, 0.939,
     23, 2.26, 0.0235, "real", json.dumps(eval_data)),
)
print("[OK] Accuracy evaluation recorded")

# Record calibration runs for the 5 major crises
crises = [
    ("gfc_2008", "GFC 2008", 0.010, "real_julia_sim"),
    ("euro_crisis_2010", "Euro Crisis 2010", 0.010, "real_julia_sim"),
    ("em_taper_2013", "EM Taper Tantrum 2013", 0.010, "real_julia_sim"),
    ("covid_2020", "COVID 2020", 0.010, "real_julia_sim"),
    ("energy_2022", "Energy Crisis 2022", 0.015, "real_julia_sim"),
]

for episode_id, name, prob, method in crises:
    params = {
        "quarters": 20,
        "n_replications": 10,
        "noise_scale": "calibrated_from_real_data",
        "scoring_method": method,
        "crisis_probability": prob,
    }
    cur.execute(
        "INSERT INTO calibration_runs (crisis_episode, method, best_loss, best_params, training_window, wall_clock_seconds) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (episode_id, "manual", prob, json.dumps(params),
         f"2000Q1-pre_{episode_id}", 65.7 / 5),
    )
    print(f"[OK] Calibration run recorded for {name}")

# Verify
cur.execute("SELECT COUNT(*) FROM accuracy_evaluations;")
n_eval = cur.fetchone()[0]
cur.execute("SELECT COUNT(*) FROM calibration_runs;")
n_cal = cur.fetchone()[0]
print(f"\nDatabase: {n_eval} accuracy evaluations, {n_cal} calibration runs")

cur.close()
conn.close()
print("Done.")
