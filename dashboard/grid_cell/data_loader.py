import os
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import psycopg2
from dotenv import dotenv_values

_ENV_PATH = Path(__file__).parent.parent.parent / ".env"
_GEOJSON_PATH = Path(__file__).parent / "assets" / "grid_cells.geojson"

# The 3 horizons actually used in the Sept 2025 submission (3/6/12 months out).
CANONICAL_MONTH_IDS = [552, 555, 561]
MONTH_LABELS = {
    552: "December 2025 (3-month horizon)",
    555: "March 2026 (6-month horizon)",
    561: "September 2026 (12-month horizon)",
}


def month_id_to_date(month_id: int) -> Tuple[int, int]:
    months_since_jan_2020 = month_id - 481
    year = 2020 + (months_since_jan_2020 // 12)
    month = (months_since_jan_2020 % 12) + 1
    return year, month


def _get_database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if url:
        return url
    env = dotenv_values(_ENV_PATH)
    url = env.get("DATABASE_URL")
    if not url:
        raise ValueError(f"DATABASE_URL not set in environment or {_ENV_PATH}")
    return url


class GridForecastDataLoader:
    def __init__(self):
        self.database_url = _get_database_url()
        self._geojson: Optional[dict] = None
        self._historical: Optional[pd.DataFrame] = None
        self._grid_meta: Optional[pd.DataFrame] = None
        self._forecast_cache: Dict[Tuple[int, str], pd.DataFrame] = {}

    def _connect(self):
        return psycopg2.connect(self.database_url)

    def get_geojson(self) -> dict:
        if self._geojson is None:
            with open(_GEOJSON_PATH, "r", encoding="utf-8") as f:
                self._geojson = json.load(f)
        return self._geojson

    def _load_grid_meta(self) -> pd.DataFrame:
        if self._grid_meta is None:
            conn = self._connect()
            try:
                self._grid_meta = pd.read_sql(
                    "SELECT gid, centroid_lon, centroid_lat, country_name, neighbor_gids FROM grid_cells",
                    conn,
                )
            finally:
                conn.close()
        return self._grid_meta

    def _load_historical(self) -> pd.DataFrame:
        if self._historical is None:
            conn = self._connect()
            try:
                self._historical = pd.read_sql(
                    "SELECT gid, month_id, fatalities FROM historical_observations ORDER BY gid, month_id",
                    conn,
                )
            finally:
                conn.close()
        return self._historical

    def get_available_month_ids(self) -> List[int]:
        return CANONICAL_MONTH_IDS

    def get_grid_summary(self, month_id: int, variant: str) -> pd.DataFrame:
        key = (month_id, variant)
        if key in self._forecast_cache:
            return self._forecast_cache[key]

        grid_meta = self._load_grid_meta()
        conn = self._connect()
        try:
            df = pd.read_sql(
                "SELECT gid, probability, predicted_fatalities, risk_category FROM forecasts "
                "WHERE month_id = %(month_id)s AND variant = %(variant)s",
                conn, params={"month_id": month_id, "variant": variant},
            )
        finally:
            conn.close()

        df = df.merge(grid_meta[["gid", "country_name"]], on="gid", how="left")
        self._forecast_cache[key] = df
        return df

    def get_grid_detail(self, gid: int, month_id: int) -> Optional[Dict]:
        grid_meta = self._load_grid_meta()
        meta_row = grid_meta[grid_meta["gid"] == gid]
        if meta_row.empty:
            return None
        meta_row = meta_row.iloc[0]

        conn = self._connect()
        try:
            forecasts = pd.read_sql(
                "SELECT month_id, variant, probability, predicted_fatalities, risk_category FROM forecasts "
                "WHERE gid = %(gid)s AND month_id = ANY(%(month_ids)s)",
                conn, params={"gid": gid, "month_ids": CANONICAL_MONTH_IDS},
            )
            explanation = pd.read_sql(
                "SELECT bluf_text, context, generated_at FROM explanations WHERE gid = %(gid)s AND month_id = %(month_id)s",
                conn, params={"gid": gid, "month_id": month_id},
            )
        finally:
            conn.close()

        historical = self._load_historical()
        grid_historical = historical[historical["gid"] == gid].sort_values("month_id")

        neighbor_gids = list(meta_row["neighbor_gids"]) if meta_row["neighbor_gids"] is not None else []
        neighbor_summary = self.get_grid_summary(month_id, "baseline")
        neighbor_rows = neighbor_summary[neighbor_summary["gid"].isin(neighbor_gids)]
        neighbor_coords = grid_meta[grid_meta["gid"].isin(neighbor_gids)].set_index("gid")
        neighbor_values = {}
        for _, r in neighbor_rows.iterrows():
            gid_n = int(r["gid"])
            coord = neighbor_coords.loc[gid_n] if gid_n in neighbor_coords.index else None
            neighbor_values[gid_n] = {
                "predicted_fatalities": r["predicted_fatalities"],
                "country_name": r["country_name"],
                "centroid_lon": float(coord["centroid_lon"]) if coord is not None else None,
                "centroid_lat": float(coord["centroid_lat"]) if coord is not None else None,
            }

        all_horizon_forecasts = {}
        for m_id in CANONICAL_MONTH_IDS:
            row = forecasts[forecasts["month_id"] == m_id]
            baseline_row = row[row["variant"] == "baseline"]
            climate_row = row[row["variant"] == "climate"]
            all_horizon_forecasts[m_id] = {
                "baseline": float(baseline_row.iloc[0]["predicted_fatalities"]) if not baseline_row.empty else None,
                "climate": float(climate_row.iloc[0]["predicted_fatalities"]) if not climate_row.empty else None,
            }

        target_row = forecasts[(forecasts["month_id"] == month_id) & (forecasts["variant"] == "baseline")]

        return {
            "gid": gid,
            "country_name": meta_row["country_name"],
            "centroid_lon": meta_row["centroid_lon"],
            "centroid_lat": meta_row["centroid_lat"],
            "neighbor_gids": neighbor_gids,
            "neighbor_values": neighbor_values,
            "target_month_id": month_id,
            "target_probability": float(target_row.iloc[0]["probability"]) if not target_row.empty else None,
            "target_fatalities": float(target_row.iloc[0]["predicted_fatalities"]) if not target_row.empty else None,
            "target_risk_category": target_row.iloc[0]["risk_category"] if not target_row.empty else None,
            "all_horizon_forecasts": all_horizon_forecasts,
            "historical": grid_historical[["month_id", "fatalities"]].to_dict("records"),
            "bluf_text": explanation.iloc[0]["bluf_text"] if not explanation.empty else None,
            "explanation_context": explanation.iloc[0]["context"] if not explanation.empty else None,
        }


_loader: Optional[GridForecastDataLoader] = None


def get_loader() -> GridForecastDataLoader:
    global _loader
    if _loader is None:
        _loader = GridForecastDataLoader()
    return _loader
