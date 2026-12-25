"""Download every FEWS NET IPC-compatible phase record and its geometry from FDW.

Writes, under ``<work>/raw``:

- ``ipcphase/<CC>.ndjson.gz``: every ``/api/ipcphase/`` record for one
  country, one JSON object a line, de-duplicated on ``id`` and sorted by it.
- ``features/<CC>__<unit_type>.geojson.gz``: the geometry of every unit of
  one type in one country, one ``/api/feature.geojson`` request per
  (country, unit type) the phases use. Any unit those miss is fetched from
  ``/api/feature/<id>.geojson`` into ``features/by_id.geojson.gz``.
- ``manifest.json``: per-file record and feature counts and the request plan.

A country whose full history the server cannot return in one response (the
unfiltered global request fails with HTTP 500 after about 30 s) is fetched in
calendar-year windows instead. FDW's ``start_date``/``end_date`` filter keeps
records whose projection period overlaps the window, so a record spanning New
Year arrives twice and the ``id`` de-duplication removes the copy.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fdw  # noqa: E402

FIRST_YEAR = 2005  # earliest window probed; FEWS NET classifications start in 2009


def write_ndjson_gz(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=6) as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":"), sort_keys=True) + "\n")
    tmp.replace(path)


def write_gz(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=6) as fh:
        json.dump(obj, fh, separators=(",", ":"), sort_keys=True)
    tmp.replace(path)


def fetch_country(cc: str, last_year: int) -> tuple[list[dict], str]:
    url = fdw.url_for("ipcphase/", format="json", country_code=cc)
    try:
        return fdw.get_json(url, retries=2), "full"
    except fdw.HTTPFailure as exc:
        if exc.status is not None and exc.status < 500:
            raise
    rows: dict[int, dict] = {}
    for year in range(FIRST_YEAR, last_year + 1):
        part = fdw.get_json(
            fdw.url_for(
                "ipcphase/",
                format="json",
                country_code=cc,
                start_date=f"{year}-01-01",
                end_date=f"{year}-12-31",
            )
        )
        for r in part:
            rows[r["id"]] = r
    return list(rows.values()), "yearly"


def fetch_features(cc: str, unit_type: str) -> dict:
    return fdw.get_json(
        fdw.url_for("feature.geojson", country_code=cc, unit_type=unit_type)
    )


def feature_list(doc: dict, gid: int) -> list[dict]:
    """The features of a /feature/<id>.geojson answer: a collection or a bare Feature."""
    if doc.get("type") == "Feature":
        return [doc]
    if doc.get("type") == "FeatureCollection":
        return doc.get("features", [])
    raise SystemExit(f"unit {gid}: /feature/ answered neither a Feature nor a FeatureCollection")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--countries", help="comma-separated ISO alpha-2 codes (default: all FDW countries)")
    args = ap.parse_args(argv)
    raw = args.work / "raw"
    last_year = dt.date.today().year + 2  # projections run up to about 8 months ahead

    if args.countries:
        codes = sorted(set(args.countries.split(",")))
    else:
        codes = sorted(c["iso3166a2"] for c in fdw.get_json(fdw.url_for("country/", format="json")))

    manifest: dict = {"fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                      "user_agent": fdw.USER_AGENT, "countries": {}, "features": {}}
    phase_rows: dict[str, list[dict]] = {}
    with cf.ThreadPoolExecutor(max_workers=fdw.MAX_WORKERS) as pool:
        futs = {pool.submit(fetch_country, cc, last_year): cc for cc in codes}
        for fut in cf.as_completed(futs):
            cc = futs[fut]
            rows, mode = fut.result()
            if not rows:
                continue
            rows.sort(key=lambda r: r["id"])
            phase_rows[cc] = rows
            write_ndjson_gz(raw / "ipcphase" / f"{cc}.ndjson.gz", rows)
            manifest["countries"][cc] = {"records": len(rows), "mode": mode}
            print(f"ipcphase {cc}: {len(rows)} records ({mode})", flush=True)

    # Geometry: one request per (country, unit type) that the phases use.
    pairs = sorted({(r["country_code"] or cc, r["unit_type"]) for cc, rows in phase_rows.items() for r in rows})
    needed = {r["geographic_unit"] for rows in phase_rows.values() for r in rows}
    have: set[int] = set()
    with cf.ThreadPoolExecutor(max_workers=fdw.MAX_WORKERS) as pool:
        futs = {pool.submit(fetch_features, cc, ut): (cc, ut) for cc, ut in pairs}
        for fut in cf.as_completed(futs):
            cc, ut = futs[fut]
            fc = fut.result()
            feats = fc.get("features", [])
            write_gz(raw / "features" / f"{cc}__{ut}.geojson.gz", fc)
            have.update(f["properties"]["id"] for f in feats)
            manifest["features"][f"{cc}__{ut}"] = len(feats)
            print(f"features {cc} {ut}: {len(feats)}", flush=True)

    missing = sorted(needed - have)
    by_id = []
    for gid in missing:
        try:
            fc = fdw.get_json(f"{fdw.API}/feature/{gid}.geojson")
        except fdw.HTTPFailure as exc:
            if exc.status != 404:
                raise  # an outage stops the run; the next sync retries
            print(f"warning: FDW answers 404 for the geometry of unit {gid}", file=sys.stderr)
            continue
        by_id.extend(feature_list(fc, gid))
    if by_id:
        write_gz(raw / "features" / "by_id.geojson.gz", {"type": "FeatureCollection", "features": by_id})
    manifest["features"]["by_id"] = len(by_id)
    manifest["units_needed"] = len(needed)
    manifest["units_missing_after_by_id"] = len(set(missing) - {f["properties"]["id"] for f in by_id})
    (raw / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: manifest[k] for k in ("units_needed", "units_missing_after_by_id")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
