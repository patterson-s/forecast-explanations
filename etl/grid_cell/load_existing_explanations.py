"""
Loads the REAL Sept 2025 BLUF explanation text (already generated for the actual
competition submission) into the explanations table. This does NOT call any LLM --
it reads the existing per-grid JSON files that were used to produce the final
submitted PNGs.

Sources (in precedence order -- later sources overwrite earlier ones for the same
gid/month_id, since blufs_missing is the deliberate patch for the regional-filter
bug that excluded 703 grids from the original month552/output generation pass):
    1. FAST/abtest_vito/month552/bluf_*.json        (month_id 552, ~12,404 files)
    2. FAST/abtest_vito/output/bluf_*.json           (month_id 555/558/561, ~12,407 each)
    3. FAST/final_debug/blufs_missing/bluf_*.json    (patch, 703 grids x 3 months = 2,109 files)

Only month_ids 552, 555, 561 (the 3 canonical submission horizons) are loaded by
default -- 558 is excluded (it was never part of the final submission and the
regional-bug patch was never generated for it, so it's incomplete: 12,407/13,110).

Usage:
    python load_existing_explanations.py
    python load_existing_explanations.py --include-558
"""

import sys
import json
import argparse
import re
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).parent))
import db

_FAST_DIR = Path(r"C:\Users\spatt\Desktop\FAST")
_SOURCES = [
    _FAST_DIR / "abtest_vito" / "month552",
    _FAST_DIR / "abtest_vito" / "output",
    _FAST_DIR / "final_debug" / "blufs_missing",
]
_FILENAME_RE = re.compile(r"^bluf_(\d+)_(\d+)\.json$")
_MODEL_USED = "command-a-03-2025"
_PROMPT_VARIANT = "grid_bluf_v1_sept2025"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--include-558", action="store_true", help="Also load month_id 558 (incomplete, not part of the final submission)")
    parser.add_argument("--batch-size", type=int, default=2000)
    args = parser.parse_args()

    canonical_months = {552, 555, 561}
    if args.include_558:
        canonical_months.add(558)

    by_key = {}
    for source_dir in _SOURCES:
        files = sorted(source_dir.glob("bluf_*.json"))
        print(f"Scanning {source_dir} ({len(files):,} files)...")
        for path in files:
            m = _FILENAME_RE.match(path.name)
            if not m:
                continue
            gid, month_id = int(m.group(1)), int(m.group(2))
            if month_id not in canonical_months:
                continue

            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)

            by_key[(gid, month_id)] = {
                "gid": gid,
                "month_id": month_id,
                "bluf_text": data["bluf_text"],
                "model_used": _MODEL_USED,
                "prompt_variant": _PROMPT_VARIANT,
                "context": {k: v for k, v in data.items() if k not in ("grid_id", "month_id", "bluf_text")},
                "generated_at": data.get("generated_at", datetime.now(timezone.utc).isoformat()),
            }

    print(f"\nTotal unique (gid, month_id) explanations found: {len(by_key):,}")
    by_month = {}
    for (gid, month_id) in by_key:
        by_month[month_id] = by_month.get(month_id, 0) + 1
    for month_id in sorted(by_month):
        print(f"  month_id {month_id}: {by_month[month_id]:,}")

    rows = list(by_key.values())
    conn = db.get_connection()
    try:
        print(f"\nUpserting {len(rows):,} rows into explanations...")
        for i in range(0, len(rows), args.batch_size):
            db.upsert_explanations(conn, rows[i:i + args.batch_size])
            print(f"  upserted {min(i + args.batch_size, len(rows)):,}/{len(rows):,}")
    finally:
        conn.close()

    print("Done.")


if __name__ == "__main__":
    main()
