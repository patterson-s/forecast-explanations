"""
Loads forecast (baseline + climate) and historical observation data into Neon.

Loads ALL month_ids present in the parquet files (550-561), not just the 3
canonical horizons (552/555/561) used in the original Sept 2025 submission --
extra months are cheap to keep and may be useful later. The dashboard's default
horizon selector is responsible for only surfacing the canonical 3.

Usage:
    python load_forecasts.py
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import db

_DATA_DIR = Path(__file__).parent.parent.parent / "generation" / "vito" / "data"


def categorize_risk(probability: float) -> str:
    """Must match generation/vito/data_extractor.py's _categorize_risk exactly."""
    if probability >= 0.95:
        return "Near-certain conflict"
    elif probability >= 0.75:
        return "Highly probable conflict"
    elif probability >= 0.50:
        return "Probable conflict"
    elif probability >= 0.25:
        return "Possible conflict"
    elif probability >= 0.05:
        return "Unlikely conflict"
    else:
        return "Near-certain no conflict"


def build_forecast_rows(df: pd.DataFrame, variant: str) -> list:
    rows = []
    for _, row in df.iterrows():
        prob = float(row["outcome_p"])
        rows.append({
            "gid": int(row["priogrid_gid"]),
            "month_id": int(row["month_id"]),
            "variant": variant,
            "probability": prob,
            "predicted_fatalities": float(row["outcome_n"]),
            "risk_category": categorize_risk(prob),
        })
    return rows


def main():
    conn = db.get_connection()
    try:
        db.apply_schema(conn, Path(__file__).parent / "schema.sql")

        print("Loading dorazio_base.parquet (baseline)...")
        base = pd.read_parquet(_DATA_DIR / "dorazio_base.parquet")
        base_rows = build_forecast_rows(base, "baseline")

        print("Loading dorazio_climate.parquet (climate)...")
        climate = pd.read_parquet(_DATA_DIR / "dorazio_climate.parquet")
        climate_rows = build_forecast_rows(climate, "climate")

        all_forecast_rows = base_rows + climate_rows
        print(f"Upserting {len(all_forecast_rows):,} forecast rows...")
        batch_size = 5000
        for i in range(0, len(all_forecast_rows), batch_size):
            db.upsert_forecasts(conn, all_forecast_rows[i:i + batch_size])
            print(f"  upserted {min(i + batch_size, len(all_forecast_rows)):,}/{len(all_forecast_rows):,}")

        print("Loading pgm_data.parquet (historical observations)...")
        pgm = pd.read_parquet(_DATA_DIR / "pgm_data.parquet")
        hist_rows = [
            {"gid": int(r["priogrid_gid"]), "month_id": int(r["month_id"]), "fatalities": float(r["ged_sb"])}
            for _, r in pgm.iterrows()
        ]
        print(f"Upserting {len(hist_rows):,} historical_observations rows...")
        for i in range(0, len(hist_rows), batch_size):
            db.upsert_historical(conn, hist_rows[i:i + batch_size])
            print(f"  upserted {min(i + batch_size, len(hist_rows)):,}/{len(hist_rows):,}")
    finally:
        conn.close()

    print("Done.")


if __name__ == "__main__":
    main()
