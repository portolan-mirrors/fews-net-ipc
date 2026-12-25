#!/usr/bin/env python3
"""Download FEWS NET's regional current-situation archive, ALL_HFIC.zip.

    python3 tools/fetch_archive.py --work ../fews-net-ipc-work [--probe]

The archive (about 666 MB) holds the regional current-situation shapefiles
from July 2009; the FDW API starts in January 2011, so the archive covers
July 2009 to December 2010 for this catalog. The file was last modified in June 2023, so the
sync probes it with one HEAD request and downloads it only when its ETag,
Last-Modified or Content-Length moved.

Writes <work>/sources/ALL_HFIC.zip and <work>/sources/ALL_HFIC.json (the
response headers and the sha256 of the bytes). --probe prints the headers as
JSON and downloads nothing.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fews  # noqa: E402


def head() -> dict:
    req = urllib.request.Request(fews.ARCHIVE_ZIP, method="HEAD",
                                 headers={"User-Agent": fews.USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        return {"url": fews.ARCHIVE_ZIP, "etag": r.headers.get("ETag"),
                "last_modified": r.headers.get("Last-Modified"),
                "content_length": int(r.headers.get("Content-Length") or 0)}


def download(dest: Path) -> dict:
    meta = head()
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".zip.part")
    h = hashlib.sha256()
    req = urllib.request.Request(fews.ARCHIVE_ZIP, headers={"User-Agent": fews.USER_AGENT})
    with urllib.request.urlopen(req, timeout=600) as r, tmp.open("wb") as f:
        while chunk := r.read(1 << 20):
            h.update(chunk)
            f.write(chunk)
    size = tmp.stat().st_size
    if meta["content_length"] and size != meta["content_length"]:
        tmp.unlink()
        raise SystemExit(f"short download: {size} of {meta['content_length']} bytes")
    tmp.replace(dest)
    meta.update(sha256=h.hexdigest(), size=size,
                fetched_at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
    return meta


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--probe", action="store_true")
    args = ap.parse_args(argv)
    if args.probe:
        print(json.dumps(head(), indent=1))
        return 0
    src = args.work / "sources"
    meta = download(src / "ALL_HFIC.zip")
    (src / "ALL_HFIC.json").write_text(json.dumps(meta, indent=1, sort_keys=True) + "\n")
    print(json.dumps(meta, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
