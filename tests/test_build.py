#!/usr/bin/env python3
"""Schema and guard tests for tools/build_data.py, on tiny synthetic input.

The guards keep three things out of the bucket: an FDW field with no
description, a record whose data usage policy is not Public, and a value
outside the phase scale.

    python3 tests/test_build.py
"""
from __future__ import annotations

import gzip
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import fews  # noqa: E402

failures = []


def check(cond: bool, msg: str) -> None:
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        failures.append(msg)


api = [c[0] for c in fews.API_COLUMNS]
derived = [c[0] for c in fews.DERIVED_COLUMNS]
check(len(set(api)) == len(api), "API columns are unique")
check(sorted(fews.OUTPUT_ORDER) == sorted(api + derived),
      "OUTPUT_ORDER holds every API and derived column once")
check(all(d for _, _, d in fews.API_COLUMNS + fews.DERIVED_COLUMNS + fews.REGIONAL_COLUMNS),
      "every column has a description")
check([v[0] for v in fews.PHASES.values()] == ["Minimal", "Stressed", "Crisis", "Emergency",
                                               "Famine"], "the five area-level IPC names")

import importlib.util  # noqa: E402

if importlib.util.find_spec("duckdb") is None:
    print("skip  duckdb is not installed; the guards are not exercised")
    sys.exit(1 if failures else 0)


import build_data  # noqa: E402

BASE = {
    "id": 1, "country_code": "TD", "country": "Chad", "fewsnet_region": "West Africa",
    "geographic_group": "Middle Africa", "scenario": "CS", "scenario_name": "Current Situation",
    "projection_start": "2026-10-01", "projection_end": "2026-10-31",
    "reporting_date": "2026-10-01", "value": 3.0, "description": "Crisis",
    "is_allowing_for_assistance": False, "classification_scale": "IPC 3.1",
    "status": "Collected", "unit_type": "fsc_admin_lhz", "geographic_unit": 7, "fnid": "TD1",
    "data_usage_policy": "Public",
}


def guard(records: list[dict]) -> str | None:
    with tempfile.TemporaryDirectory() as d:
        raw = Path(d) / "raw" / "ipcphase"
        raw.mkdir(parents=True)
        with gzip.open(raw / "TD.ndjson.gz", "wt") as fh:
            for r in records:
                fh.write(json.dumps(r) + "\n")
        con = build_data.connect("1GB")
        try:
            build_data.load_phases(con, Path(d) / "raw")
        except SystemExit as exc:
            return str(exc)
    return None


check(guard([BASE]) is None, "a valid record loads")
check("does not describe" in (guard([{**BASE, "new_field": 1}]) or ""),
      "an undescribed API field stops the build")
check("Public" in (guard([{**BASE, "data_usage_policy": "FEWS NET Only"}]) or ""),
      "a record that is not Public stops the build")
check("outside 0 to 5" in (guard([{**BASE, "value": 7.0}]) or ""),
      "a value outside the phase scale stops the build")
check("scenario" in (guard([{**BASE, "scenario": "ML9"}]) or ""),
      "an unknown scenario stops the build")
check("repeated" in (guard([BASE, BASE]) or ""), "a repeated id stops the build")
sys.exit(1 if failures else 0)
