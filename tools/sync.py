#!/usr/bin/env python3
"""Keep the mirror in step with the FEWS NET Data Warehouse and ALL_HFIC.zip.

    python3 tools/sync.py --work ../fews-net-ipc-work [--force] [--dry-run]

1. Probe, cheaply. FDW: one request for the records modified since the
   newest `modified` this mirror holds
   (`/api/ipcphase/?format=json&modified_after=<ts>`; a month of changes is
   about 13,000 records and 4 seconds). The archive: one HEAD request,
   compared on ETag, Last-Modified and Content-Length. Nothing new on
   either: exit with changed=false. FDW has no deletion signal, so a record
   FEWS NET removes is caught at the next sync that sees any change, when
   everything is pulled again.
2. Pull what moved: every FDW country and unit geometry again
   (tools/fetch_fdw.py), or the archive (tools/fetch_archive.py).
3. Build (tools/build_data.py, with its guards). Compare the row hash of each
   year partition, of the newest-analysis map and of the regional table with
   tools/build_report.json. Only a partition whose rows changed is uploaded;
   the others keep their published file and checksum. A partition that
   disappeared stops the run.
4. Archive each replaced partition: download the published file, check it
   against the item's file:checksum, and stage it as
   <year>/versions/<previous sync>.parquet. If the bucket already serves the
   rebuilt rows, an earlier run uploaded its data and failed before its
   metadata, and the archive it uploaded is checked instead.
5. Regenerate the metadata and the item index (tools/make_catalog.py), the
   thumbnails of the collections whose map changed (tools/thumbnail.py when
   chiitiler runs; a failed render keeps the previous image), and stage:
   <work>/stage-archive (uploaded first), <work>/stage-data (next), then the
   workflow publishes catalog/.

A failure anywhere restores tools/build_report.json, tools/upstream.json and
every generated catalog file, so a retry sees the same change.

In GitHub Actions it writes `changed=` to $GITHUB_OUTPUT: `false` or `true`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_data  # noqa: E402
import fdw  # noqa: E402
import fetch_archive  # noqa: E402
import fews  # noqa: E402
from build_data import COLL, REGIONAL  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "tools" / "upstream.json"
REPORT = ROOT / "tools" / "build_report.json"
CATALOG = ROOT / "catalog"


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def output(**kv) -> None:
    gh = os.environ.get("GITHUB_OUTPUT")
    for k, v in kv.items():
        print(f"{k}={v}")
        if gh:
            with open(gh, "a") as f:
                f.write(f"{k}={v}\n")


def version_label(stamp: str) -> str:
    """2026-12-25T03:00:00Z -> 2026-12-25T030000Z: a sortable, colon-free key."""
    return stamp.replace(":", "")


def newest_modified(work: Path) -> str:
    con = build_data.connect("4GB")
    glob = build_data.lit(str(work / "raw" / "ipcphase" / "*.ndjson.gz"))
    v = con.execute(f"""SELECT max(modified)::VARCHAR FROM read_json({glob},
                        format='newline_delimited', columns={{'modified': 'TIMESTAMP'}})""").fetchone()[0]
    return v.replace(" ", "T")


def fdw_changes(since: str) -> list[dict]:
    """Records FDW modified after `since` (strictly; the filter is inclusive)."""
    rows = fdw.get_json(fdw.url_for("ipcphase/", format="json", modified_after=since))
    return [r for r in rows if (r.get("modified") or "") > since]


def generated_files() -> list[Path]:
    out = [CATALOG / "catalog.json", CATALOG / "README.md"]
    for cid in (COLL, REGIONAL):
        d = CATALOG / cid
        out += [d / "collection.json", d / "README.md", d / "thumbnail.png"]
        out += sorted((d / "styles").glob("*.json"))
    out += sorted((CATALOG / COLL).glob("[0-9]*/[0-9]*.json"))
    return out


def download(url: str, dest: Path) -> str | None:
    """Download url to dest; its multihash, or None on 404."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": fews.USER_AGENT})
        with urllib.request.urlopen(req, timeout=600) as r, dest.open("wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    return build_data.file_multihash(dest)


def archive_partition(year: str, label: str, stage: Path, rebuilt: Path) -> Path:
    item = json.loads((CATALOG / COLL / year / f"{year}.json").read_text())
    want = item["assets"]["data"]["file:checksum"]
    dest = stage / COLL / year / "versions" / f"{label}.parquet"
    got = download(f"{fews.PUBLIC}/{COLL}/{year}/{year}.parquet", dest)
    if got == want:
        return dest
    if got is not None:
        con = build_data.connect("4GB")
        if build_data.table_hash(con, dest) == build_data.table_hash(con, rebuilt):
            print(f"{year}: the bucket already serves the rebuilt rows; checking the archive an "
                  "earlier run uploaded")
            got = download(f"{fews.PUBLIC}/{COLL}/{year}/versions/{label}.parquet", dest)
            if got == want:
                return dest
    raise SystemExit(f"{year}: the published partition does not match its item "
                     f"({got} != {want}). Something else wrote to the bucket; stop.")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", type=Path, default=ROOT.parent / "fews-net-ipc-work")
    ap.add_argument("--force", action="store_true", help="pull and rebuild both sources")
    ap.add_argument("--dry-run", action="store_true", help="report what changed and stop")
    ap.add_argument("--memory", default="8GB")
    args = ap.parse_args(argv)
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    up = json.loads(UPSTREAM.read_text())

    since = up[COLL]["modified_max"]
    changes = fdw_changes(since)
    head = fetch_archive.head()
    was = up[REGIONAL]["archive"]
    archive_moved = any(head[k] != was.get(k) for k in ("etag", "last_modified", "content_length"))
    print(json.dumps({"fdw_modified_after": since, "fdw_changed_records": len(changes),
                      "archive_moved": archive_moved, "archive_head": head}, indent=1))
    do_fdw = args.force or bool(changes)
    do_arch = args.force or archive_moved
    if not do_fdw and not do_arch:
        print("upstream unchanged; nothing to do")
        output(changed="false")
        return 0
    if args.dry_run:
        print(f"dry run: would pull {'FDW' if do_fdw else ''} {'the archive' if do_arch else ''}")
        output(changed="false")
        return 0

    stamp = now()
    saved = {p: p.read_bytes() for p in (REPORT, UPSTREAM)}
    snapshot = {p: p.read_bytes() for p in generated_files() if p.exists()}
    try:
        return run(work, up, do_fdw, do_arch, stamp, args.memory)
    except BaseException:
        for path, data in saved.items():
            path.write_bytes(data)
        for path in generated_files():
            if path not in snapshot:
                path.unlink(missing_ok=True)
        for path, data in snapshot.items():
            if not path.exists() or path.read_bytes() != data:
                path.write_bytes(data)
        print("sync failed: the generated catalog files, tools/build_report.json and "
              "tools/upstream.json restored", file=sys.stderr)
        raise


def merge_reports(old: dict, new: dict, do_fdw: bool, do_arch: bool) -> tuple[list[str], bool, bool]:
    """Compare a rebuild's report with the published one, in place.

    Each partition, map tile set or regional file whose rows did not change
    takes back its published file:size and file:checksum, so nothing is
    uploaded for it. Returns the changed years and whether the latest tiles
    and the regional collection changed.
    """
    changed_years: list[str] = []
    latest_changed = regional_changed = False
    if do_fdw:
        oldp, newp = old[COLL]["partitions"], new[COLL]["partitions"]
        gone = sorted(set(oldp) - set(newp))
        if gone:
            raise SystemExit(f"partitions {gone} disappeared upstream; review before publishing")
        for y, part in newp.items():
            if y in oldp and oldp[y]["row_hash"] == part["row_hash"]:
                # Unchanged rows: keep the published file and its checksum.
                newp[y] = oldp[y]
            else:
                changed_years.append(y)
        latest_changed = new[COLL]["latest"]["row_hash"] != old[COLL]["latest"]["row_hash"]
        if not latest_changed:
            for k in ("file:size", "file:checksum"):
                new[COLL]["latest"][k] = old[COLL]["latest"][k]
    if do_arch:
        regional_changed = new[REGIONAL]["row_hash"] != old[REGIONAL]["row_hash"]
        if not regional_changed:
            for k in ("parquet", "pmtiles"):
                new[REGIONAL][k] = old[REGIONAL][k]
    return changed_years, latest_changed, regional_changed


def run(work: Path, up: dict, do_fdw: bool, do_arch: bool, stamp: str, memory: str) -> int:
    py = sys.executable
    old = json.loads(REPORT.read_text())
    if do_fdw:
        shutil.rmtree(work / "raw", ignore_errors=True)
        subprocess.run([py, str(ROOT / "tools" / "fetch_fdw.py"), "--work", str(work)], check=True)
    if do_arch:
        subprocess.run([py, str(ROOT / "tools" / "fetch_archive.py"), "--work", str(work)],
                       check=True)
    shutil.rmtree(work / "publish", ignore_errors=True)
    build = [py, str(ROOT / "tools" / "build_data.py"), "--work", str(work), "--memory", memory]
    if not do_fdw:
        build.append("--skip-fdw")
    if not do_arch:
        build.append("--skip-regional")
    subprocess.run(build, check=True)
    new = json.loads(REPORT.read_text())

    changed_years, latest_changed, regional_changed = merge_reports(old, new, do_fdw, do_arch)
    REPORT.write_text(json.dumps(new, indent=1, default=str, sort_keys=True) + "\n")

    stage, data_stage = work / "stage-archive", work / "stage-data"
    for d in (stage, data_stage):
        shutil.rmtree(d, ignore_errors=True)
    archive_args = []
    parts_up = up[COLL].setdefault("partitions", {})
    for y in changed_years:
        prev = parts_up.get(y)
        if prev:  # a new year has nothing to archive
            label = version_label(prev["synced"])
            path = archive_partition(y, label, stage, work / "publish" / COLL / y / f"{y}.parquet")
            archive_args += ["--archive", f"{y}:{label}:{path}"]
        parts_up[y] = {"synced": stamp, "row_hash": new[COLL]["partitions"][y]["row_hash"]}
    if do_fdw:
        up[COLL]["modified_max"] = newest_modified(work)
    if changed_years or latest_changed:
        up[COLL]["synced"] = stamp
    if do_arch:
        up[REGIONAL]["archive"] = json.loads((work / "sources" / "ALL_HFIC.json").read_text())
        if regional_changed:
            up[REGIONAL]["synced"] = stamp
    up["checked"] = stamp
    UPSTREAM.write_text(json.dumps(up, indent=1, sort_keys=True) + "\n")

    if not (changed_years or latest_changed or regional_changed):
        print("records changed upstream, but no partition's rows did; recording the check only")
        subprocess.run([py, str(ROOT / "tools" / "make_catalog.py")], check=True)
        output(changed="metadata")
        return 0

    catalog = [py, str(ROOT / "tools" / "make_catalog.py"), "--data-dir", str(work / "publish")]
    subprocess.run(catalog + archive_args, check=True)
    redraw = [c for c, moved in ((COLL, latest_changed), (REGIONAL, regional_changed)) if moved]
    if redraw:
        thumb = subprocess.run([py, str(ROOT / "tools" / "thumbnail.py"), "--data-dir",
                                str(work / "publish"), "--only", ",".join(redraw)])
        if thumb.returncode != 0:
            print("thumbnail render failed or no server; the previous thumbnails stay")
    # Again, so the thumbnails' checksums are current; archives stay on the items.
    subprocess.run(catalog, check=True)

    def stage_file(rel: str) -> None:
        dest = data_stage / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        os.link(work / "publish" / rel, dest)

    for y in changed_years:
        stage_file(f"{COLL}/{y}/{y}.parquet")
    stage_file(f"{COLL}/items.parquet")
    if latest_changed:
        stage_file(f"{COLL}/latest.pmtiles")
    if regional_changed:
        stage_file(f"{REGIONAL}/{REGIONAL}.parquet")
        stage_file(f"{REGIONAL}/{REGIONAL}.pmtiles")
    print(f"staged partitions {changed_years or 'none'}, map {latest_changed}, regional "
          f"{regional_changed}: archives in {stage}, new files in {data_stage}")
    output(changed="true")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
