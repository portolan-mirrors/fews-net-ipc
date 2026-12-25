#!/usr/bin/env python3
"""Build the year-partitioned GeoParquet, the latest-period PMTiles and the
regional archive GeoParquet from the raw FDW and ALL_HFIC downloads.

    python3 tools/build_data.py --work ../fews-net-ipc-work [--only-years 2026,2027]
                                [--skip-regional] [--memory 12GB]

Inputs (written by tools/fetch_fdw.py and tools/fetch_archive.py):

- <work>/raw/ipcphase/<CC>.ndjson.gz every /api/ipcphase/ record per country
- <work>/raw/features/*.geojson.gz   the unit geometries from /api/feature/
- <work>/sources/ALL_HFIC.zip        the regional current-situation archive

Outputs, built in a private staging directory and moved into
<work>/publish/ only after every guard passed:

- acute-food-insecurity/<YYYY>/<YYYY>.parquet  one partition per year of
  projection_start: every API field, the derived columns in tools/fews.py,
  and the unit geometry, sorted by country, unit, period and scenario so
  that the repeated geometry of a unit sits in one row group;
- acute-food-insecurity/latest.pmtiles  the newest analysis of each country
  (see latest_sql) for the map;
- regional-current-situation/regional-current-situation.parquet and .pmtiles.

Guards stop the build on: an API field tools/fews.py does not describe, a
record whose data_usage_policy is not Public, an unknown scenario, scale,
status or unit type, a value outside 0 to 5, a repeated id, a style class
absent from the data, or a row count that differs between the raw records
and the partitions.

tools/build_report.json records the counts, the per-partition row hash
(order independent, geometry normalized) and file checksum, the extents and
the value profiles that tools/make_catalog.py and tools/sync.py read.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fews  # noqa: E402

import duckdb  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "tools" / "build_report.json"
MARKER = ".promotion-incomplete"
COLL = "acute-food-insecurity"
REGIONAL = "regional-current-situation"
TILE_MAXZOOM = 10
LATEST_WINDOW_MONTHS = 12
LATEST_TILE_COLUMNS = [
    "country_code", "country", "scenario", "scenario_group", "projection_start",
    "projection_end", "reporting_date", "phase", "phase_name", "description",
    "is_allowing_for_assistance", "classification_scale", "unit_type", "fnid",
    "geographic_unit_full_name",
]
REGIONAL_TILE_COLUMNS = ["region", "period", "scale", "cs", "phase", "phase_name", "ha0", "idp"]


def lit(value) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def check(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit(f"guard failed: {msg}")


def file_multihash(path: Path) -> str:
    """sha2-256 multihash of a file, as file:checksum holds it."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return "1220" + h.hexdigest()


def connect(memory: str = "12GB", tmp: Path | None = None):
    con = duckdb.connect()
    con.execute(f"SET memory_limit={lit(memory)}")
    if tmp:
        con.execute(f"SET temp_directory={lit(tmp)}")
    con.execute("SET preserve_insertion_order=false")
    con.execute("INSTALL spatial; LOAD spatial")
    con.execute("SET geometry_always_xy = true")
    return con


def table_hash(con, path: Path) -> str:
    """Order-independent hash of a GeoParquet's rows, geometry normalized
    (automated-catalog-updates skill)."""
    return con.execute(f"""
        SELECT coalesce(sum(hash(t)::HUGEINT), 0)::VARCHAR || ':' || count(*)
        FROM (SELECT * EXCLUDE (bbox) REPLACE (ST_AsWKB(ST_Normalize(geometry)) AS geometry)
              FROM read_parquet({lit(path)})) t""").fetchone()[0]


def relation_hash(con, rel: str) -> str:
    """The same hash over a table whose geometry column is GEOMETRY."""
    return con.execute(f"""
        SELECT coalesce(sum(hash(t)::HUGEINT), 0)::VARCHAR || ':' || count(*)
        FROM (SELECT * REPLACE (ST_AsWKB(ST_Normalize(geometry)) AS geometry) FROM {rel}) t
    """).fetchone()[0]


def geo_metadata(types: list[str], bbox: list[float]) -> str:
    return json.dumps({
        "version": "1.1.0", "primary_column": "geometry",
        "columns": {"geometry": {
            "encoding": "WKB", "geometry_types": sorted(types), "bbox": bbox,
            "covering": {"bbox": {k: ["bbox", k] for k in ("xmin", "ymin", "xmax", "ymax")}}}}})


BBOX_SQL = """CASE WHEN geometry IS NOT NULL THEN struct_pack(
    xmin := ST_XMin(geometry)::DOUBLE, ymin := ST_YMin(geometry)::DOUBLE,
    xmax := ST_XMax(geometry)::DOUBLE, ymax := ST_YMax(geometry)::DOUBLE) END"""

GEOJSON_TYPES = {"POINT": "Point", "LINESTRING": "LineString", "POLYGON": "Polygon",
                 "MULTIPOINT": "MultiPoint", "MULTILINESTRING": "MultiLineString",
                 "MULTIPOLYGON": "MultiPolygon"}


def write_geoparquet(con, select_sql: str, order_sql: str, dest: Path,
                     row_group_size: int = 65536) -> None:
    """COPY a query with a geometry column to GeoParquet 1.1 with a bbox covering."""
    con.execute(f"CREATE OR REPLACE TEMP VIEW _w AS {select_sql}")
    types = [GEOJSON_TYPES[r[0]] for r in con.execute(
        "SELECT DISTINCT ST_GeometryType(geometry)::VARCHAR FROM _w WHERE geometry IS NOT NULL"
    ).fetchall()]
    ext = con.execute("""SELECT min(ST_XMin(geometry)), min(ST_YMin(geometry)),
                                max(ST_XMax(geometry)), max(ST_YMax(geometry)) FROM _w""").fetchone()
    bbox = [float(v) for v in ext] if ext[0] is not None else []  # exact: never shrink it
    dest.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"""
        COPY (SELECT * EXCLUDE (geometry), ST_AsWKB(geometry) AS geometry, {BBOX_SQL} AS bbox
              FROM _w ORDER BY {order_sql})
        TO {lit(dest)} (FORMAT parquet, COMPRESSION zstd, COMPRESSION_LEVEL 9,
                        ROW_GROUP_SIZE {row_group_size}, GEOPARQUET_VERSION 'NONE',
                        KV_METADATA {{geo: {lit(geo_metadata(types, bbox))}}})""")


def gpio_check(path: Path) -> None:
    res = subprocess.run(["gpio", "check", "all", "--spec-details", str(path)], capture_output=True,
                         text=True)
    check(res.returncode == 0, f"gpio check failed on {path}:\n{res.stdout}{res.stderr}")


def tile_columns(cols: list[str]) -> str:
    """Tile attributes; dates as ISO text, which tippecanoe keeps as strings."""
    dates = {"projection_start", "projection_end", "reporting_date", "period"}
    return ", ".join(f"{q(c)}::VARCHAR AS {q(c)}" if c in dates else q(c) for c in cols)


def tiles(con, select_sql: str, layer: str, dest: Path, extra: list[str]) -> None:
    fgb = dest.with_suffix(".fgb")
    con.execute(f"""COPY ({select_sql}) TO {lit(fgb)}
                    (FORMAT gdal, DRIVER 'FlatGeobuf', SRS 'EPSG:4326')""")
    subprocess.run(["tippecanoe", "-o", str(dest), "--force", "-q", "-l", layer,
                    "-Z0", f"-z{TILE_MAXZOOM}", "--no-feature-limit", "--no-tile-size-limit",
                    "--detect-shared-borders", "--coalesce-densest-as-needed", *extra,
                    str(fgb)], check=True)
    fgb.unlink()


# ------------------------------------------------------------------ FDW

def known_api_keys() -> set[str]:
    return {c[0] for c in fews.API_COLUMNS}


def load_phases(con, raw: Path) -> int:
    files = sorted((raw / "ipcphase").glob("*.ndjson.gz"))
    check(files, f"no raw records in {raw / 'ipcphase'}")
    glob = lit(str(raw / "ipcphase" / "*.ndjson.gz"))
    seen = {r[0] for r in con.execute(
        f"DESCRIBE SELECT * FROM read_json({glob}, format='newline_delimited', "
        f"sample_size=-1, union_by_name=true)").fetchall()}
    extra = sorted(seen - known_api_keys())
    check(not extra, f"the API returns fields tools/fews.py does not describe: {extra}")
    spec = "{" + ", ".join(f"{lit(n)}: {lit(t)}" for n, t, _ in fews.API_COLUMNS) + "}"
    con.execute(f"""CREATE OR REPLACE TABLE src AS SELECT * FROM read_json({glob},
                    format='newline_delimited', columns={spec})""")
    n, ids = con.execute("SELECT count(*), count(DISTINCT id) FROM src").fetchone()
    check(n == ids, f"{n - ids} repeated ids")

    def bad(col: str, allowed) -> list:
        vals = [r[0] for r in con.execute(f"SELECT DISTINCT {q(col)} FROM src").fetchall()]
        return sorted((v for v in vals if v not in allowed), key=str)

    check(not bad("data_usage_policy", {"Public"}),
          "records with a data usage policy other than Public: "
          f"{bad('data_usage_policy', {'Public'})}; do not publish them")
    check(not bad("scenario", fews.SCENARIOS), f"unknown scenarios {bad('scenario', fews.SCENARIOS)}")
    check(not bad("classification_scale", fews.CLASSIFICATION_SCALES),
          f"unknown scales {bad('classification_scale', fews.CLASSIFICATION_SCALES)}")
    check(not bad("status", fews.STATUSES), f"unknown statuses {bad('status', fews.STATUSES)}")
    check(not bad("unit_type", fews.UNIT_TYPES), f"unknown unit types {bad('unit_type', fews.UNIT_TYPES)}")
    check(not bad("value", {None, 0.0, 1.0, 2.0, 3.0, 4.0, 5.0}),
          f"values outside 0 to 5: {bad('value', {None, 0.0, 1.0, 2.0, 3.0, 4.0, 5.0})}")
    nulls = con.execute("SELECT count(*) FROM src WHERE projection_start IS NULL").fetchone()[0]
    check(nulls == 0, f"{nulls} records without projection_start cannot be partitioned")
    return n


def load_units(con, raw: Path, work: Path) -> int:
    """The unit geometries, one row per FDW geographic unit id."""
    nd = work / ".units.ndjson"
    seen: set[int] = set()
    with nd.open("w") as out:
        for path in sorted((raw / "features").glob("*.geojson.gz")):
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                fc = json.load(fh)
            for ft in fc.get("features", []):
                p = ft["properties"]
                if p["id"] in seen:
                    continue
                seen.add(p["id"])
                out.write(json.dumps({
                    "unit_id": p["id"],
                    "geom": json.dumps(ft["geometry"]) if ft.get("geometry") else None,
                    "unit_layer_name": p.get("layer_name"),
                    "unit_set_version": p.get("geographicunitsetversion_name"),
                    "unit_start_date": p.get("start_date"),
                    "unit_end_date": p.get("end_date"),
                }) + "\n")
    con.execute(f"""CREATE OR REPLACE TABLE units AS
        SELECT unit_id, CASE WHEN geom IS NOT NULL THEN ST_GeomFromGeoJSON(geom) END AS geometry,
               unit_layer_name, unit_set_version, unit_start_date, unit_end_date
        FROM read_json({lit(nd)}, format='newline_delimited', columns={{
            'unit_id': 'BIGINT', 'geom': 'VARCHAR', 'unit_layer_name': 'VARCHAR',
            'unit_set_version': 'VARCHAR', 'unit_start_date': 'DATE', 'unit_end_date': 'DATE'}})""")
    nd.unlink()
    return len(seen)


def phase_case(expr: str) -> str:
    return "CASE " + " ".join(f"WHEN {expr} = {k} THEN {lit(v[0])}"
                              for k, v in fews.PHASES.items()) + " END"


def build_table(con) -> None:
    scen = "CASE scenario " + " ".join(f"WHEN {lit(k)} THEN {lit(v[1])}"
                                       for k, v in fews.SCENARIOS.items()) + " END"
    cols = []
    for name in fews.OUTPUT_ORDER:
        if name == "year":
            cols.append("year(s.projection_start)::INTEGER AS year")
        elif name == "scenario_group":
            cols.append(f"{scen} AS scenario_group")
        elif name == "phase":
            cols.append("CASE WHEN s.value BETWEEN 1 AND 5 THEN s.value::INTEGER END AS phase")
        elif name == "phase_name":
            cols.append(f"{phase_case('s.value')} AS phase_name")
        elif name.startswith("unit_") and name != "unit_type":
            cols.append(f"u.{q(name)}")
        else:
            cols.append(f"s.{q(name)}")
    con.execute(f"""CREATE OR REPLACE TABLE phases AS
        SELECT {', '.join(cols)}, u.geometry
        FROM src s LEFT JOIN units u ON u.unit_id = s.geographic_unit""")


ORDER = "country_code, geographic_unit, projection_start, scenario, is_allowing_for_assistance, id"


def latest_sql() -> str:
    """The newest analysis per country and scenario, for the map.

    For each country and each of CS, ML1 and ML2: the rows of the newest
    reporting_date that has that scenario, area classifications only (no
    IPC Highest Household rows), collected values only. A country whose
    newest such report is more than LATEST_WINDOW_MONTHS older than the
    newest report in the table is left off the map: FEWS NET no longer
    classifies it, and an old map would read as current. Where FDW holds both
    an 'allowing for assistance' and a 'not allowing' row for one unit and
    period, the map keeps the 'allowing' row; the GeoParquet keeps both.
    """
    return f"""
        WITH area AS (
            SELECT * FROM phases
            WHERE scenario IN ('CS', 'ML1', 'ML2') AND classification_scale <> 'IPC Highest Household'
              AND phase IS NOT NULL AND geometry IS NOT NULL),
        newest AS (
            SELECT country_code, scenario, max(reporting_date) AS reporting_date
            FROM area GROUP BY ALL
            HAVING max(reporting_date) > (SELECT max(reporting_date) FROM area)
                                         - INTERVAL {LATEST_WINDOW_MONTHS} MONTH),
        picked AS (
            SELECT a.*, row_number() OVER (
                PARTITION BY a.geographic_unit, a.scenario, a.projection_start
                ORDER BY a.is_allowing_for_assistance DESC NULLS LAST, a.id DESC) AS rn
            FROM area a JOIN newest n USING (country_code, scenario, reporting_date))
        SELECT * EXCLUDE (rn) FROM picked WHERE rn = 1"""


def profile(con, rel: str, col: str) -> list:
    return [[v, c] for v, c in con.execute(
        f"SELECT {q(col)}, count(*) FROM {rel} GROUP BY 1 ORDER BY 2 DESC, 1 NULLS LAST").fetchall()]


def build_fdw(con, work: Path, staging: Path, only_years: set[int] | None) -> dict:
    raw = work / "raw"
    n = load_phases(con, raw)
    n_units = load_units(con, raw, work)
    build_table(con)
    m = con.execute("SELECT count(*) FROM phases").fetchone()[0]
    check(m == n, f"the join changed the row count ({n} records, {m} rows)")
    missing = [r[0] for r in con.execute(
        "SELECT DISTINCT geographic_unit FROM phases WHERE geometry IS NULL ORDER BY 1").fetchall()]
    rows_no_geom = con.execute("SELECT count(*) FROM phases WHERE geometry IS NULL").fetchone()[0]
    invalid = con.execute("SELECT count(*) FROM units WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry)").fetchone()[0]
    years = [r[0] for r in con.execute("SELECT DISTINCT year FROM phases ORDER BY 1").fetchall()]
    parts = {}
    total = 0
    for y in years:
        dest = staging / COLL / str(y) / f"{y}.parquet"
        cnt = con.execute(f"SELECT count(*) FROM phases WHERE year = {y}").fetchone()[0]
        total += cnt
        if only_years is not None and y not in only_years:
            continue
        write_geoparquet(con, f"SELECT * FROM phases WHERE year = {y}", ORDER, dest)
        gpio_check(dest)
        t = f"read_parquet({lit(dest)})"
        rows, first, last, end = con.execute(
            f"SELECT count(*), min(projection_start), max(projection_start), max(projection_end) FROM {t}").fetchone()
        check(rows == cnt, f"{y}: wrote {rows} rows of {cnt}")
        ext = con.execute(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM {t}").fetchone()
        parts[str(y)] = {
            "rows": rows, "row_hash": table_hash(con, dest),
            "file:size": dest.stat().st_size, "file:checksum": file_multihash(dest),
            "first_period": str(first), "last_period": str(last), "end": str(end),
            "bbox": [round(float(v), 6) for v in ext],
            "countries": con.execute(f"SELECT count(DISTINCT country_code) FROM {t}").fetchone()[0],
        }
        print(f"   {y}: {rows} rows, {dest.stat().st_size / 1e6:.1f} MB", flush=True)
    check(total == n, f"partitions hold {total} rows, raw records {n}")

    # The map: the newest analysis per country and scenario.
    con.execute(f"CREATE OR REPLACE TABLE latest AS {latest_sql()}")
    latest_profile = {c: profile(con, "latest", c) for c in ("scenario", "phase_name", "reporting_date")}
    styled = {v for v, _ in latest_profile["phase_name"]}
    for s in ("CS", "ML1", "ML2"):
        present = {r[0] for r in con.execute(
            f"SELECT DISTINCT phase_name FROM latest WHERE scenario = {lit(s)}").fetchall()}
        check(present, f"the latest map has no {s} rows")
    per_scenario = {r[0]: {"rows": r[1], "countries": r[2], "phases": sorted(r[3])}
                    for r in con.execute("""SELECT scenario, count(*), count(DISTINCT country_code),
                                                   list(DISTINCT phase) FROM latest GROUP BY 1""").fetchall()}
    pm = staging / COLL / "latest.pmtiles"
    pm.parent.mkdir(parents=True, exist_ok=True)
    tiles(con, f"SELECT {tile_columns(LATEST_TILE_COLUMNS)}, geometry FROM latest", "latest", pm, [])

    whole = {c: profile(con, "phases", c) for c in (
        "scenario", "classification_scale", "status", "unit_type", "phase_name", "description",
        "is_allowing_for_assistance", "source_organization", "data_usage_policy",
        "preference_rating", "value")}
    newest_cs = con.execute("SELECT max(projection_start) FROM phases WHERE scenario = 'CS' "
                           "AND classification_scale <> 'IPC Highest Household'").fetchone()[0]
    newest_report = con.execute("SELECT max(reporting_date) FROM phases").fetchone()[0]
    ext = con.execute("""SELECT min(ST_XMin(geometry)), min(ST_YMin(geometry)),
                                max(ST_XMax(geometry)), max(ST_YMax(geometry)) FROM phases""").fetchone()
    return {
        "rows": n, "units": n_units, "units_without_geometry": missing,
        "rows_without_geometry": rows_no_geom, "invalid_unit_geometries": invalid,
        "countries": con.execute("SELECT count(DISTINCT country_code) FROM phases").fetchone()[0],
        "first_period": str(con.execute("SELECT min(projection_start) FROM phases").fetchone()[0]),
        "last_end": str(con.execute("SELECT max(projection_end) FROM phases").fetchone()[0]),
        "newest_current_situation": str(newest_cs), "newest_report": str(newest_report),
        "bbox": [round(float(v), 6) for v in ext],
        "years": years, "partitions": parts,
        "columns": [[r[0], r[1]] for r in con.execute("DESCRIBE SELECT * FROM phases").fetchall()],
        "profiles": whole,
        "latest": {"rows": con.execute("SELECT count(*) FROM latest").fetchone()[0],
                   "row_hash": relation_hash(con, "latest"),
                   "scenarios": per_scenario, "profiles": latest_profile,
                   "phase_names": sorted(styled, key=str),
                   "file:size": pm.stat().st_size, "file:checksum": file_multihash(pm),
                   "tile_columns": LATEST_TILE_COLUMNS, "maxzoom": TILE_MAXZOOM},
    }


# ------------------------------------------------------------------ regional archive

SHP = re.compile(r"^(?P<code>[A-Za-z]+)_(?P<ym>\d{6})_CS(?P<idp>_IDP)?\.shp$")


def build_regional(con, work: Path, staging: Path) -> dict:
    zpath = work / "sources" / "ALL_HFIC.zip"
    check(zpath.exists(), f"{zpath} is missing; run tools/fetch_archive.py")
    with zipfile.ZipFile(zpath) as z:
        shps = sorted(n for n in z.namelist() if n.lower().endswith(".shp"))
        prjs = {n[:-4] for n in z.namelist() if n.lower().endswith(".prj")}
    parts = []
    no_prj = []
    for n in shps:
        base = n.rsplit("/", 1)[-1]
        m = SHP.match(base)
        check(m is not None, f"unexpected shapefile name {n}")
        check(m["code"] in fews.REGIONS, f"unknown region prefix in {n}")
        folder = n.split("/")[-2]
        src = f"/vsizip/{zpath}/{n}"
        cols = {r[0] for r in con.execute(f"DESCRIBE SELECT * FROM ST_Read({lit(src)})").fetchall()}
        geom = "geom"
        if n[:-4] not in prjs:
            no_prj.append(n)
        ha0 = "TRY_CAST(HA0 AS INTEGER)" if "HA0" in cols else "NULL::INTEGER"
        y, mo = int(m["ym"][:4]), int(m["ym"][4:])
        scale = "FNFIS" if (y, mo) < (2011, 3) else "IPC"
        names = fews.FNFIS_NAMES if scale == "FNFIS" else {k: v[0] for k, v in fews.PHASES.items()}
        name_sql = "CASE TRY_CAST(CS AS INTEGER) " + " ".join(
            f"WHEN {k} THEN {lit(v)}" for k, v in names.items()) + " END"
        parts.append(f"""SELECT {lit(m['code'])} AS region_code, {lit(folder)} AS region,
            make_date({y}, {mo}, 1) AS period, {y} AS year, {lit(scale)} AS scale,
            TRY_CAST(CS AS INTEGER) AS cs,
            CASE WHEN TRY_CAST(CS AS INTEGER) BETWEEN 1 AND 5 THEN TRY_CAST(CS AS INTEGER) END AS phase,
            {name_sql} AS phase_name,
            {ha0} AS ha0, {str(bool(m['idp'])).upper()} AS idp, {lit(n)} AS source_file,
            {geom} AS geometry FROM ST_Read({lit(src)})""")
    con.execute("CREATE OR REPLACE TABLE regional AS " + " UNION ALL ".join(parts))
    # A shapefile without a .prj: accept it only when its coordinates are degrees.
    for n in no_prj:
        ext = con.execute(f"""SELECT min(ST_XMin(geometry)), min(ST_YMin(geometry)),
                                     max(ST_XMax(geometry)), max(ST_YMax(geometry))
                              FROM regional WHERE source_file = {lit(n)}""").fetchone()
        check(-180 <= ext[0] <= ext[2] <= 180 and -90 <= ext[1] <= ext[3] <= 90,
              f"{n} has no .prj and coordinates outside degrees: {ext}")
    dest = staging / REGIONAL / f"{REGIONAL}.parquet"
    # Sorted by period in small row groups: the polygons are large (about 75 kB
    # each), and a reader filtering one period then fetches only its groups.
    write_geoparquet(con, "SELECT * FROM regional", "period, region_code, idp, cs, source_file", dest,
                     row_group_size=128)
    gpio_check(dest)
    pm = staging / REGIONAL / f"{REGIONAL}.pmtiles"
    tiles(con, f"SELECT {tile_columns(REGIONAL_TILE_COLUMNS)}, geometry FROM regional",
          REGIONAL, pm, [])
    t = f"read_parquet({lit(dest)})"
    periods = [str(r[0]) for r in con.execute(f"SELECT DISTINCT period FROM {t} ORDER BY 1").fetchall()]
    by_period = {r[0]: r[1] for r in con.execute(
        f"SELECT period::VARCHAR, list(DISTINCT region_code ORDER BY region_code) FROM {t} GROUP BY 1").fetchall()}
    ext = con.execute(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM {t}").fetchone()
    return {
        "rows": con.execute(f"SELECT count(*) FROM {t}").fetchone()[0],
        "shapefiles": len(shps), "shapefiles_without_prj": no_prj,
        "periods": periods, "regions_by_period": by_period,
        "bbox": [round(float(v), 6) for v in ext],
        "row_hash": table_hash(con, dest),
        "profiles": {c: profile(con, t, c) for c in ("region", "scale", "cs", "phase", "phase_name",
                                                     "ha0", "idp")},
        "period_phase_names": {r[0]: sorted(r[1]) for r in con.execute(
            f"""SELECT period::VARCHAR, list(DISTINCT phase_name) FILTER (WHERE phase_name IS NOT NULL)
                FROM {t} GROUP BY 1""").fetchall()},
        "columns": [[r[0], r[1]] for r in con.execute(f"DESCRIBE SELECT * FROM {t}").fetchall()],
        "parquet": {"file:size": dest.stat().st_size, "file:checksum": file_multihash(dest)},
        "pmtiles": {"file:size": pm.stat().st_size, "file:checksum": file_multihash(pm)},
        "tile_columns": REGIONAL_TILE_COLUMNS, "maxzoom": TILE_MAXZOOM,
        "archive": json.loads((work / "sources" / "ALL_HFIC.json").read_text())
        if (work / "sources" / "ALL_HFIC.json").exists() else None,
    }


# ------------------------------------------------------------------ main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--only-years", default="", help="write only these partitions (others keep their report)")
    ap.add_argument("--skip-regional", action="store_true", help="keep the regional report")
    ap.add_argument("--skip-fdw", action="store_true", help="keep the FDW report")
    ap.add_argument("--memory", default="12GB")
    args = ap.parse_args(argv)
    work = args.work.resolve()
    only = {int(y) for y in args.only_years.split(",") if y} or None
    staging = Path(tempfile.mkdtemp(prefix=".build-", dir=work))
    con = connect(args.memory, staging / ".duckdb-tmp")
    old = json.loads(REPORT.read_text()) if REPORT.exists() else {}
    report = dict(old)
    publish = work / "publish"
    try:
        if not args.skip_fdw:
            print("== acute-food-insecurity", flush=True)
            fdw = build_fdw(con, work, staging, only)
            if only is not None:  # keep the partitions this run did not write
                kept = old.get(COLL, {}).get("partitions", {})
                fdw["partitions"] = {**{k: v for k, v in kept.items() if int(k) in fdw["years"]},
                                     **fdw["partitions"]}
            check(set(fdw["partitions"]) == {str(y) for y in fdw["years"]},
                  "the report lacks partitions; rebuild without --only-years")
            report[COLL] = fdw
        if not args.skip_regional:
            print("== regional-current-situation", flush=True)
            report[REGIONAL] = build_regional(con, work, staging)
        con.close()
        shutil.rmtree(staging / ".duckdb-tmp", ignore_errors=True)
        publish.mkdir(parents=True, exist_ok=True)
        marker = publish / MARKER
        marker.write_text("promotion started\n")
        for f in sorted(p for p in staging.rglob("*") if p.is_file()):
            dest = publish / f.relative_to(staging)
            dest.parent.mkdir(parents=True, exist_ok=True)
            f.replace(dest)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    REPORT.write_text(json.dumps(report, indent=1, default=str, sort_keys=True) + "\n")
    (publish / MARKER).unlink()
    print(f"wrote {REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
