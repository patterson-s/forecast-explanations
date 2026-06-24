import os
import json
from pathlib import Path
from typing import Iterable, Sequence

import psycopg2
from psycopg2.extras import execute_values
from dotenv import dotenv_values

_ENV_PATH = Path(__file__).parent.parent.parent / ".env"


def get_database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if url:
        return url
    env = dotenv_values(_ENV_PATH)
    url = env.get("DATABASE_URL")
    if not url:
        raise ValueError(f"DATABASE_URL not set in environment or {_ENV_PATH}")
    return url


def get_connection():
    return psycopg2.connect(get_database_url())


def apply_schema(conn, schema_path: Path):
    with open(schema_path, "r", encoding="utf-8") as f:
        sql = f.read()
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()


def upsert_grid_cells(conn, rows: Sequence[dict]):
    if not rows:
        return
    sql = """
        INSERT INTO grid_cells
            (gid, centroid_lon, centroid_lat, grid_col, grid_row,
             country_name, country_id, in_africa, in_middle_east,
             geom_geojson, neighbor_gids, updated_at)
        VALUES %s
        ON CONFLICT (gid) DO UPDATE SET
            centroid_lon = EXCLUDED.centroid_lon,
            centroid_lat = EXCLUDED.centroid_lat,
            grid_col = EXCLUDED.grid_col,
            grid_row = EXCLUDED.grid_row,
            country_name = EXCLUDED.country_name,
            country_id = EXCLUDED.country_id,
            in_africa = EXCLUDED.in_africa,
            in_middle_east = EXCLUDED.in_middle_east,
            geom_geojson = EXCLUDED.geom_geojson,
            neighbor_gids = EXCLUDED.neighbor_gids,
            updated_at = now()
    """
    values = [
        (
            r["gid"], r["centroid_lon"], r["centroid_lat"], r["grid_col"], r["grid_row"],
            r["country_name"], r["country_id"], r["in_africa"], r["in_middle_east"],
            json.dumps(r["geom_geojson"]), r["neighbor_gids"],
        )
        for r in rows
    ]
    with conn.cursor() as cur:
        execute_values(cur, sql, values, template="(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now())")
    conn.commit()


def upsert_forecasts(conn, rows: Sequence[dict]):
    if not rows:
        return
    sql = """
        INSERT INTO forecasts (gid, month_id, variant, probability, predicted_fatalities, risk_category)
        VALUES %s
        ON CONFLICT (gid, month_id, variant) DO UPDATE SET
            probability = EXCLUDED.probability,
            predicted_fatalities = EXCLUDED.predicted_fatalities,
            risk_category = EXCLUDED.risk_category
    """
    values = [(r["gid"], r["month_id"], r["variant"], r["probability"], r["predicted_fatalities"], r["risk_category"]) for r in rows]
    with conn.cursor() as cur:
        execute_values(cur, sql, values)
    conn.commit()


def upsert_historical(conn, rows: Sequence[dict]):
    if not rows:
        return
    sql = """
        INSERT INTO historical_observations (gid, month_id, fatalities)
        VALUES %s
        ON CONFLICT (gid, month_id) DO UPDATE SET fatalities = EXCLUDED.fatalities
    """
    values = [(r["gid"], r["month_id"], r["fatalities"]) for r in rows]
    with conn.cursor() as cur:
        execute_values(cur, sql, values)
    conn.commit()


def upsert_explanations(conn, rows: Sequence[dict]):
    if not rows:
        return
    sql = """
        INSERT INTO explanations (gid, month_id, bluf_text, model_used, prompt_variant, context, generated_at)
        VALUES %s
        ON CONFLICT (gid, month_id, prompt_variant) DO UPDATE SET
            bluf_text = EXCLUDED.bluf_text,
            model_used = EXCLUDED.model_used,
            context = EXCLUDED.context,
            generated_at = EXCLUDED.generated_at
    """
    values = [
        (r["gid"], r["month_id"], r["bluf_text"], r["model_used"], r["prompt_variant"], json.dumps(r["context"]), r["generated_at"])
        for r in rows
    ]
    with conn.cursor() as cur:
        execute_values(cur, sql, values)
    conn.commit()


def get_existing_explanation_keys(conn, prompt_variant: str = "grid_bluf_v1") -> set:
    with conn.cursor() as cur:
        cur.execute("SELECT gid, month_id FROM explanations WHERE prompt_variant = %s", (prompt_variant,))
        return set(cur.fetchall())


def get_neighbor_lookup(conn) -> dict:
    with conn.cursor() as cur:
        cur.execute("SELECT gid, neighbor_gids FROM grid_cells")
        return {gid: list(neighbors) for gid, neighbors in cur.fetchall()}
