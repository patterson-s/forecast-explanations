"""
Exports the static grid_cells.geojson asset consumed by the dashboard's map.
Geometry never changes between month/variant selections, so this is built once
(or re-run after a geometry reload) rather than queried from Postgres per-request.

Usage:
    python export_geojson.py
"""

import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import db

_OUTPUT_PATH = Path(__file__).parent.parent.parent / "dashboard" / "grid_cell" / "assets" / "grid_cells.geojson"


def main():
    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT gid, country_name, geom_geojson FROM grid_cells ORDER BY gid")
            rows = cur.fetchall()
    finally:
        conn.close()

    features = [
        {
            "type": "Feature",
            "properties": {"gid": gid, "country_name": country_name},
            "geometry": geom,
        }
        for gid, country_name, geom in rows
    ]

    feature_collection = {"type": "FeatureCollection", "features": features}

    _OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(feature_collection, f)

    print(f"Wrote {len(features):,} features to {_OUTPUT_PATH} ({_OUTPUT_PATH.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
