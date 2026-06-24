"""
Loads PRIO-GRID geometry + precomputed neighbor adjacency into the grid_cells table.

The relevant grid set is derived from the forecast files (dorazio_base/dorazio_climate
priogrid_gid union, ~13,110 grids) rather than pgm_data's in_africa/in_middle_east flags.
Those flags exclude 703 grids the forecast model actually covers (e.g. Bulgaria, Georgia,
Greece) -- this is what caused ~2,109 missing grid-months (703 grids x 3 horizons) in the
original Sept 2025 submission. Filtering by forecast-file presence instead fixes that.

Usage:
    python load_grid_geometry.py
"""

import json
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import mapping

sys.path.insert(0, str(Path(__file__).parent))
import db

_VITO_DIR = Path(__file__).parent.parent.parent / "generation" / "vito"
_SHAPEFILE_PATH = _VITO_DIR / "dataprep" / "shapes" / "priogrid_cell.shp"
_DATA_DIR = _VITO_DIR / "data"


def main():
    print("Loading forecast files to determine relevant grid set...")
    base = pd.read_parquet(_DATA_DIR / "dorazio_base.parquet")
    climate = pd.read_parquet(_DATA_DIR / "dorazio_climate.parquet")
    relevant_gids = set(base["priogrid_gid"].unique()) | set(climate["priogrid_gid"].unique())
    print(f"Relevant grids: {len(relevant_gids):,}")

    print("Loading shapefile...")
    gdf = gpd.read_file(_SHAPEFILE_PATH)
    gdf = gdf[gdf["gid"].isin(relevant_gids)].reset_index(drop=True)
    print(f"Filtered shapefile to {len(gdf):,} rows")

    print("Loading country/region attributes from pgm_data...")
    pgm = pd.read_parquet(_DATA_DIR / "pgm_data.parquet")
    attrs = pgm[["priogrid_gid", "name", "country_id", "in_africa", "in_middle_east"]].drop_duplicates("priogrid_gid")
    attrs = attrs.set_index("priogrid_gid")

    print("Computing 8-neighbor spatial adjacency (one-time, filtered-set only)...")
    sindex = gdf.sindex
    neighbor_map = {}
    for _, row in gdf.iterrows():
        possible = list(sindex.query(row.geometry, predicate="touches"))
        neighbor_map[int(row["gid"])] = gdf.iloc[possible]["gid"].astype(int).tolist()

    print("Building rows for upsert...")
    rows = []
    for _, row in gdf.iterrows():
        gid = int(row["gid"])
        attr = attrs.loc[gid] if gid in attrs.index else None

        rows.append({
            "gid": gid,
            "centroid_lon": float(row["xcoord"]),
            "centroid_lat": float(row["ycoord"]),
            "grid_col": int(row["col"]),
            "grid_row": int(row["row"]),
            "country_name": attr["name"] if attr is not None else None,
            "country_id": int(attr["country_id"]) if attr is not None and pd.notna(attr["country_id"]) else None,
            "in_africa": bool(attr["in_africa"]) if attr is not None else False,
            "in_middle_east": bool(attr["in_middle_east"]) if attr is not None else False,
            "geom_geojson": mapping(row.geometry),
            "neighbor_gids": neighbor_map[gid],
        })

    print(f"Upserting {len(rows):,} grid_cells rows into Neon...")
    conn = db.get_connection()
    try:
        db.apply_schema(conn, Path(__file__).parent / "schema.sql")
        batch_size = 2000
        for i in range(0, len(rows), batch_size):
            db.upsert_grid_cells(conn, rows[i:i + batch_size])
            print(f"  upserted {min(i + batch_size, len(rows)):,}/{len(rows):,}")
    finally:
        conn.close()

    print("Done.")


if __name__ == "__main__":
    main()
