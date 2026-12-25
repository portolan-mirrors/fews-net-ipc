#!/usr/bin/env python3
"""Unit tests for the parts of tools/sync.py that decide what publishes.

    python3 tests/test_sync.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

failures = []


def check(cond: bool, msg: str) -> None:
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        failures.append(msg)


try:
    import sync  # noqa: E402
except ImportError as exc:  # duckdb missing in a bare checkout
    print(f"skip  {exc}")
    sys.exit(0)

check(sync.version_label("2026-12-25T03:00:00Z") == "2026-12-25T030000Z",
      "version labels are colon-free and sortable")

rows = [{"id": 1, "modified": "2026-12-01T10:00:00"}, {"id": 2, "modified": "2026-12-02T00:00:00"}]
with mock.patch("fdw.get_json", return_value=rows) as get:
    got = sync.fdw_changes("2026-12-01T10:00:00")
check([r["id"] for r in got] == [2], "records modified exactly at the mark are not changes")
check("modified_after=2026-12-01T10%3A00%3A00" in get.call_args.args[0],
      "the probe asks FDW for modified_after the mark")

up = json.loads((ROOT / "tools" / "upstream.json").read_text())
check("modified_max" in up["acute-food-insecurity"], "upstream.json records the FDW mark")
check({"etag", "last_modified", "content_length"} <= set(up["regional-current-situation"]["archive"]),
      "upstream.json records the archive's HEAD")
report = json.loads((ROOT / "tools" / "build_report.json").read_text())
parts = up["acute-food-insecurity"]["partitions"]
check(sorted(parts) == sorted(report["acute-food-insecurity"]["partitions"]),
      "every partition has a sync record")
check(all(parts[y]["row_hash"] == report["acute-food-insecurity"]["partitions"][y]["row_hash"]
          for y in parts), "each sync record names the rows the report describes")
gen = [p.relative_to(ROOT).as_posix() for p in sync.generated_files()]
check(not any(p.endswith("AGENTS.md") for p in gen), "a rollback never touches an AGENTS.md")
sys.exit(1 if failures else 0)
