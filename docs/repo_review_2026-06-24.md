# Conflict Forecasting Explanation Pipelines — Repository Review

**Date:** 2026-06-24
**Scope:** Review of 10 repositories under `C:\Users\spatt\Desktop\` to establish a timeline, current status of country-month and grid-cell forecast explanations, and a proposed design for a new consolidated repository covering explanation generation + visualization only (not forecast modeling).

---

## 1. Executive Summary

- **Country-month (PTB/Brandt) side is essentially complete end-to-end**: forecast generation → BLUF text generation (Cohere) → 4-quadrant PDF/PNG rendering → live Dash dashboard (`FAST_map`). This was submitted to the competition on 2025-09-30 and is still running today as `FAST_map`.
- **Grid-cell (Vito/D'Orazio) side has forecasts and a one-time, partially-broken explanation run, but no dashboard at all.** Forecast numbers for Sept 2025 onward exist and are finalized. A full batch of ~37,215 chart+BLUF PNGs was generated and submitted, but ~2,109 grid-months are missing due to a regional-filter bug discovered on the day of the deadline (2025-09-30) and never fully fixed. No machine-readable BLUF text exists at full scale outside of what's burned into those PNG images.
- A more recent repo (`fast_pipelines`, May 2026) contains a cleaner rewrite of *just* the BLUF-text-generation logic for both sides, but it has only been run on 5-case smoke tests — the full-scale grid run has never been executed there.
- Three repos (`forecasting`, `forecasting-fast`, `forecasting-fast_2`) are pure forecast-modeling code (R, VIEWS pipeline) with **zero** explanation-related code — confirmed by direct grep — and are out of scope per the user's instruction to focus only on explanation generation/visualization.
- The highest-value source material for a new consolidated repo is: `fast_pipelines/{ptb,vito}` for text-generation code, `FAST/pdf_generator_03` for country-month chart rendering, `FAST/vito_01` for grid-cell chart rendering, and `FAST_map` for the dashboard architecture pattern to replicate for grid-cell.

---

## 2. Timeline

| Period | Repo | Role |
|---|---|---|
| May 2025 | `forecasting` | Earliest. R-based VIEWS demo, Brandt country-month groundwork. Out of scope (forecast modeling). |
| May–Jun 2025 | `forecasting_rep` | Research comparing Brandt (country-month GLMM) vs D'Orazio (grid-cell Auto-ML). Notebooks mention "explanation templates" as a future idea but implement none — pure data-structure inspection. |
| Jun–Jul 2025 | `forecast` | Minor early Jupyter exploration (`brandt_03.ipynb`). Superseded by later work. |
| Aug–Sep 2025 | `FAST_ptb` | Patrick Brandt's canonical **forecast-generation** repo (`FAST-cm`). Produces `FAST-Forecast-DATE.parquet`, the country-month forecast source of truth consumed by everything downstream. Out of scope (forecast modeling), but important for data provenance. |
| Sep 2025 | `forecasting-fast`, `forecasting-fast_2` | R-based VIEWS model training/evaluation pipeline (views1-4.R, job scripts, RMSE/CRPS evaluation). Pure forecast-generation; confirmed via grep to contain no explanation/LLM code. Out of scope. `forecasting-fast_2` is the later, near-identical snapshot (dated 2025-09-30 vs 2025-09-25). |
| 2025-08-27 → 2025-09-30 | **`FAST`** | **The main explanation-build repo for the competition.** Contains three PDF-generator iterations (v1 → v2 → v3/final, using ReportLab), the `vito_01` grid-cell explanation pipeline (matplotlib), `abtest_ptb` / `abtest_vito` (Cohere prompt A/B tests), `final_debug` (the Sept-30 regional-filter-bug crisis), and `submission/` containing the literal delivered package. |
| 2025-09-17 | `fast_evaluation` | Streamlit human-annotation side tool for rating explanation PDF quality. Minor, three test annotations only, not part of the core pipeline. |
| 2025-11-04 → 2026-03-11 | `FAST_map` | **Current production dashboard** (Dash/Plotly) — country-month only. Loads forecast parquet + historical violence xlsx + covariates JSON + pre-generated BLUF (`ptb_promptv2.json`) into a single `forecast_data.json`, then renders an interactive map, country detail pages, BLUF narrative text, and three charts (temporal trend, covariate percentile, regional comparison). No grid-cell equivalent exists anywhere in this repo. |
| 2026-05-13 → 2026-05-21 | **`fast_pipelines`** | **Most recent repo.** A clean rewrite of just the LLM BLUF-*text* generation layer (no chart rendering) for both `ptb/` and `vito/`, using the Cohere `ClientV2` API (`command-a-03-2025`, later `command-a-plus-05-2026` in a `rerun/` re-test). Single initial commit, no history before it — itself looks like a first attempt at "consolidation." Tested only at small scale (5 test cases per side); `vito/output/` is empty — the full ~49,600-case grid run has never been executed here. |

---

## 3. Per-Repo Dossier

| Repo | Status | In/Out of Scope |
|---|---|---|
| `forecasting` | Superseded by `forecasting_rep`/`FAST_ptb` | Out — forecast modeling (R/VIEWS) |
| `forecasting_rep` | Superseded; useful only as historical record of the Brandt-vs-D'Orazio decision | Out — research/modeling, no explanation code implemented |
| `forecast` | Superseded, minor | Out — exploratory modeling |
| `FAST_ptb` | Active as country-month forecast source-of-truth (produces the parquet consumed downstream) | Out — forecast modeling, though its *output file* is an in-scope input |
| `forecasting-fast` | Superseded by `forecasting-fast_2` | Out — pure VIEWS model training/eval, confirmed no explanation code |
| `forecasting-fast_2` | Latest VIEWS forecast pipeline snapshot (2025-09-30) | Out — same as above |
| **`FAST`** | **Primary explanation-build repo, Sept 2025 submission.** Mix of mature/final code (`pdf_generator_03`, `PTB_final` output) and buggy/incomplete code (`vito_01`, `final_debug`). | **In scope** — this is the main source for explanation generation/rendering code to migrate |
| `fast_evaluation` | One-off prototype, abandoned after Sept 17 2025 | Borderline — could inform an "evaluate explanation quality" feature later, not core |
| **`FAST_map`** | **Live production dashboard**, country-month only, actively maintained through March 2026 | **In scope** — template/architecture to extend to grid-cell |
| **`fast_pipelines`** | **Most recent, cleanest BLUF-generation code**, but only smoke-tested | **In scope** — preferred source for text-generation logic over `FAST/abtest_*` |

---

## 4. Grid-Cell Deep Dive (priority area)

**Forecast data** (all in `FAST/data/` and duplicated in `fast_pipelines/vito/`):
- `pgm_data.parquet` (~5 MB / 5.2 MB, dated 2025-09-23) — historical PRIO-GRID monthly fatalities, ~12,400 grids across Africa/Middle East.
- `dorazio_base.parquet` (~423–432 KB, dated 2025-09-29) — baseline-model forecasts for month_ids 552/555/558/561.
- `dorazio_climate.parquet` (~403–412 KB, dated 2025-09-29) — climate-adjusted forecast variant, same month_ids.
- Month ID mapping: `month_id = 481 + (year-2020)*12 + (month-1)` → 552 = Dec 2025, 555 = Mar 2026, 558 = Jun 2026, 561 = Sep 2026. All finalized by 2025-09-29, i.e. ready in time for the Sept 2025 competition.

**Text explanations (BLUF):**
- No standalone full-scale BLUF JSON exists. The Sept-2025 submission run baked BLUF text directly into PNG images (`FAST/vito_01/{552,555,561}_complete/pg_<gridid>_<monthid>.png`).
- `fast_pipelines/vito/` has the cleaner, rewritten generation code (`run.py`, `data_provider.py`, `data_extractor.py`, `bluf_generator.py`, `grid_spatial_module.py`) using Cohere, with rich context: risk category (6-level), historical trend (12-month polyfit slope), 8-neighbor spatial comparison, within-country rank, climate-model delta. Only 5-case test runs exist (`rerun/vito/vito_blufs_20260521_103834/`); never run at full scale.

**Visual explanations (charts):**
- `FAST/vito_01` is the only place with the actual chart-rendering code: `GridTemporalModule`, `GridComparisonModule`, `GridSpatialModule`, plus an optimized variant (`grid_modules_optimized.py`, dated 2025-09-30).
- Real rendered output exists on disk: `FAST/vito_01/552_complete/`, `555_complete/`, `561_complete/` — ~37,215 PNGs total (300 DPI).
- **Known bug**: `GridDataProvider`'s regional filter (`in_africa=1 OR in_middle_east=1`) excluded valid forecast grids that lack historical regional flags, causing ~2,109 grid-month combinations to be missing from the final Sept-30 submission. Documented in `FAST/final_debug/` (`analyze_grid_discrepancy.py`, `demonstrate_regional_flag_bug.py`, `complete_missing_reports.csv`). Patch attempts (`generate_missing_blufs.py`, `generate_missing_pngs.py`) exist but resolution status at deadline was partial.
- Output path in `vito_01`'s generator (`grid_final_generator.py`) was hardcoded to a Google Drive path (`G:\My Drive\UdeM\fall2025\forecasting\vito`) — needs parameterizing for any re-run.

**Dashboard:** none exists. No code anywhere reads vito output (PNG or BLUF JSON) into an interactive web app.

**What's reusable vs. needs rework:**
- Reuse as-is: forecast parquet files, the rich context-extraction logic in `fast_pipelines/vito/data_extractor.py` (more complete than `FAST`'s version), the chart-module *logic* in `FAST/vito_01` (needs the regional-filter bug fixed and the output path parameterized before any re-run).
- Needs a decision: whether to re-run the full ~49,600-case Cohere batch fresh (clean BLUF JSON, fixed filter, current model) or to reuse/extract text already embedded in the ~37,215 existing PNGs to avoid re-incurring LLM cost/time. See Open Questions.

---

## 5. Country-Month Deep Dive (for parity reference)

- **Forecast generation**: `FAST_ptb` → `FAST-Forecast-2025-09-23.parquet` (67 countries, Africa/Middle East).
- **Text generation**: `FAST/abtest_ptb` ran a v1/v2 Cohere prompt A/B test, settled on v2 → `ptb_promptv2.json` (201 entries, 100% success). `fast_pipelines/ptb` has a newer rewrite of the same logic (used by `FAST_map` for its live BLUF text), with one recurring bug (Angola, June 2026 case fails in both the original and May-2026 rerun — minor, isolated).
- **Chart/PDF rendering**: `FAST/pdf_generator_03` is the mature, final iteration (4-quadrant landscape PNG: BLUF + temporal + covariate + regional-comparison charts). Output retained locally in `FAST/PTB_final/` (201 PNGs, dated 2025-09-26).
- **Dashboard**: `FAST_map`, live, Dash-based, architecture = `data_loader.py` (singleton data access) → `callbacks.py` (routing/interaction) → `layout.py` (page/component construction) → three `*_viz.py` chart modules. This is the pattern to replicate for grid-cell.

---

## 6. Proposed New Repo Design

**Name/location:** suggest `forecast-explanations` (new repo, separate from `forecast_consolidated`, which is just where this report and future planning docs live). Final location and name are the user's call.

**Principle:** the new repo holds *only* explanation generation and visualization — no forecast modeling code, consistent with the user's explicit scope instruction. It treats `FAST_ptb`'s and `FAST`'s/vito's forecast parquet files as inputs delivered from elsewhere, not something it produces.

**Proposed structure:**
```
forecast-explanations/
├── generation/
│   ├── ptb/         # ported from fast_pipelines/ptb (most current Cohere BLUF logic)
│   └── vito/        # ported from fast_pipelines/vito (most current Cohere BLUF logic),
│                     # plus chart-rendering modules ported from FAST/vito_01/Grid*Module.py
│                     # (regional-filter bug fixed before/at port time)
├── rendering/
│   ├── ptb/         # ported from FAST/pdf_generator_03 (mature, final PDF/PNG renderer)
│   └── vito/        # ported from FAST/vito_01 chart modules (paired with generation/vito)
├── dashboard/
│   ├── country_month/   # ported from FAST_map (data_loader/callbacks/layout/*_viz.py pattern)
│   └── grid_cell/        # NEW — same architectural pattern, built against vito BLUF + chart output
├── data/             # input parquet/xlsx/json snapshots (or pointers to where they live, if too large for git)
└── docs/              # this report + architecture notes
```

**Explicit source attribution** (every ported piece traceable to its origin):
- BLUF text generation (both sides): `fast_pipelines/{ptb,vito}/*.py` — chosen over `FAST/abtest_*` because it's newer, cleaner, and already validated against an upgraded model.
- Country-month chart/PDF rendering: `FAST/pdf_generator_03/*.py` — the final, mature iteration; v1/v2 superseded.
- Grid-cell chart rendering: `FAST/vito_01/Grid*Module.py` (+ `grid_modules_optimized.py`) — only place this logic exists; needs the regional-filter fix.
- Dashboard architecture: `FAST_map/{data_loader,callbacks,layout}.py` and `*_viz.py` — proven pattern, to be duplicated/parameterized for a grid-cell view rather than rewritten from scratch.

**Open decisions for the user (flagged, not resolved here):**
1. Fix the regional-filter bug *before* porting `vito_01`'s chart code, or port as-is and fix in the new repo? (Recommend: fix in new repo, since it's a quick, well-documented fix per `FAST/final_debug/demonstrate_regional_flag_bug.py`.)
2. Re-run the full ~49,600-case grid Cohere batch fresh for clean machine-readable BLUF JSON (cost/time: per `fast_pipelines/rerun/instructions.md`, est. several hours with 10 parallel workers), or extract/OCR text already rendered into the ~37,215 existing PNGs to avoid the LLM cost? (Recommend: rerun fresh — it's cheap relative to the value of having structured JSON instead of text baked into images, and it lets you pick up the fixed regional filter and current data simultaneously.)
3. Should the grid-cell dashboard show every grid cell individually, or aggregate/cluster for performance given ~12,400 grids vs. 67 countries? (FAST_map's map rendering pattern was built for ~67 entities; grid-cell at full resolution is two orders of magnitude larger and may need a different rendering strategy, e.g. a heatmap/raster layer instead of per-feature choropleth, plus click-through to a single-grid detail view reusing the BLUF/chart content.)
4. What to do with `FAST_ptb`/forecast-generation repos going forward — keep them as-is (separate, out of scope) or also tidy them later? (Out of scope for this task either way, per your instruction.)

---

## 7. Open Questions / Risks

- **Google Drive path dependency**: `FAST/vito_01/grid_final_generator.py` writes to a hardcoded `G:\My Drive\...` path — needs parameterizing for the new repo regardless of which path forward is chosen on Open Decision #2.
- **Numeric code mapping**: the actual submitted files use numeric country IDs (`c_119_12.png`) and PRIO-GRID IDs (`pg_152235_12.png`) rather than ISO/human-readable names — a mapping table needs to be preserved/rebuilt for dashboard display.
- **Data volume**: the full submission zip (`InnovatorSubmissions_umontreal.zip`) is ~17.3 GB — should not go into git; the new repo's `data/` should hold only what's needed to *regenerate* explanations (the parquet/xlsx/json inputs, which are small — tens of KB to ~5 MB each) rather than the rendered output archive.
- **API key management**: `fast_pipelines/.env` holds a live Cohere API key — confirm it's excluded from any new repo's git history (`.gitignore`), consistent with the user's "always load API keys from environment variables" preference.
- **Cost of a full rerun**: if Open Decision #2 favors a fresh batch run, budget for ~49,600 Cohere calls (grid) + ~268 (country) — worth a quick cost estimate from Cohere's pricing before committing.
