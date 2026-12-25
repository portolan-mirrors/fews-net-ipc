#!/usr/bin/env python3
"""Unit tests for the parts of tools/sync.py that decide what publishes.

    python3 tests/test_sync.py
"""
from __future__ import annotations

import json
import sys
import tempfile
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

# merge_reports: unchanged rows keep the published file and checksum.
def report(h2026: str, h2027: str, latest: str, regional: str) -> dict:
    part = lambda h: {"row_hash": h, "file:checksum": "new-" + h, "file:size": 1}  # noqa: E731
    return {"acute-food-insecurity": {"partitions": {"2026": part(h2026), "2027": part(h2027)},
                                      "latest": {"row_hash": latest, "file:checksum": "new-l",
                                                 "file:size": 2}},
            "regional-current-situation": {"row_hash": regional, "parquet": {"c": "new-r"},
                                           "pmtiles": {"c": "new-rp"}}}


old = report("a", "b", "l", "r")
for part in old["acute-food-insecurity"]["partitions"].values():
    part["file:checksum"] = "old-" + part["row_hash"]
old["acute-food-insecurity"]["latest"]["file:checksum"] = "old-l"
old["regional-current-situation"]["parquet"] = {"c": "old-r"}
new = report("a", "B", "l", "r")
years, latest, regional = sync.merge_reports(old, new, do_fdw=True, do_arch=True)
newp = new["acute-food-insecurity"]["partitions"]
check(years == ["2027"], "only the partition whose rows changed is republished")
check(newp["2026"]["file:checksum"] == "old-a", "an unchanged partition keeps its published checksum")
check(newp["2027"]["file:checksum"] == "new-B", "a changed partition takes the rebuilt checksum")
check(not latest and new["acute-food-insecurity"]["latest"]["file:checksum"] == "old-l",
      "unchanged map tiles keep their published checksum")
check(not regional and new["regional-current-situation"]["parquet"] == {"c": "old-r"},
      "an unchanged regional file keeps its published checksum")
try:
    sync.merge_reports(old, {**report("a", "b", "l", "r"), "acute-food-insecurity": {
        "partitions": {"2027": {"row_hash": "b"}}, "latest": {"row_hash": "l"}}}, True, False)
    check(False, "a vanished partition stops the run")
except SystemExit:
    check(True, "a vanished partition stops the run")

# archive_partition: archive only the bytes the item describes.
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    item_dir = d / "catalog" / "acute-food-insecurity" / "2026"
    item_dir.mkdir(parents=True)
    (item_dir / "2026.json").write_text(json.dumps({"assets": {"data": {"file:checksum": "want"}}}))
    rebuilt = d / "rebuilt.parquet"
    rebuilt.write_bytes(b"x")

    def archive(answers: dict, same_rows: bool):
        def fake_download(url, dest):
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(b"y")
            return answers["versions" if "/versions/" in url else "live"]
        with mock.patch.object(sync, "CATALOG", d / "catalog"), \
                mock.patch.object(sync, "download", fake_download), \
                mock.patch.object(sync.build_data, "connect", return_value=None), \
                mock.patch.object(sync.build_data, "table_hash",
                                  side_effect=lambda con, path: "h" if same_rows else str(path)):
            return sync.archive_partition("2026", "2026-11-08T054100Z", d / "stage", rebuilt)

    got = archive({"live": "want"}, same_rows=False)
    check(got == d / "stage" / "acute-food-insecurity" / "2026" / "versions" / "2026-11-08T054100Z.parquet",
          "a partition that matches its item is staged as versions/<label>.parquet")
    check(archive({"live": "other", "versions": "want"}, same_rows=True).exists(),
          "a resumed run accepts the bucket's rebuilt rows when the archive it uploaded matches")
    for answers, same, why in (({"live": "other", "versions": "want"}, False, "rows that differ"),
                               ({"live": "other", "versions": None}, True, "no earlier archive"),
                               ({"live": None}, False, "a missing partition")):
        try:
            archive(answers, same)
            check(False, f"a bucket mismatch with {why} stops the run")
        except SystemExit:
            check(True, f"a bucket mismatch with {why} stops the run")

sys.exit(1 if failures else 0)
