#!/usr/bin/env python3
"""Layout, item-mirror and style gates for every collection.

1. The root links exactly the two collections.
2. A collection with item links MUST publish an `items.parquet`
   stac-geoparquet mirror with role `collection-mirror` (PORTO-FMT-040,
   PORTO-FMT-041), and every item link resolves to an item of that
   collection. A single-file collection (one GeoParquet, no items) exposes
   its file as a collection-level `data` asset instead (PORTO-CORE-017,
   rashid PTL-COL-001) and is exempt; regional-current-situation is one.
3. acute-food-insecurity has one item per year partition in
   tools/build_report.json, each with a `data` asset carrying file:size,
   file:checksum and table:row_count.
4. Each collection has one PMTiles link with layers, exactly one default
   style and a thumbnail; every `match` value of every style occurs in the
   data the style draws, as tools/build_data.py measured it.
5. With LAYOUT_DATA_DIR set to a local build, items.parquet has one row per
   item and the stac-geoparquet columns stac_version, assets, bbox and
   geometry, and every local data file matches its recorded checksum.

    python3 tests/test_layout.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAT = ROOT / "catalog"
failures = []


def fail(msg: str) -> None:
    failures.append(msg)
    print(f"FAIL  {msg}")


def multihash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return "1220" + h.hexdigest()


report = json.loads((ROOT / "tools" / "build_report.json").read_text())
root = json.loads((CAT / "catalog.json").read_text())
children = sorted(link["href"] for link in root["links"] if link["rel"] == "child")
expected = ["./acute-food-insecurity/collection.json", "./regional-current-situation/collection.json"]
if children != expected:
    fail(f"root child links {children} are not {expected}")

data_dir = os.environ.get("LAYOUT_DATA_DIR")
local = Path(data_dir).resolve() if data_dir else None


def style_classes(style: dict) -> list:
    out = []
    for layer in style["layers"]:
        for key in ("fill-color", "circle-color"):
            expr = layer.get("paint", {}).get(key)
            if isinstance(expr, list) and expr and expr[0] == "match":
                out += [expr[i] for i in range(2, len(expr) - 1, 2)]
    return out


def check_local(cid: str, rel: str, asset: dict) -> None:
    if local is None:
        return
    path = local / cid / rel.removeprefix("./")
    if not path.exists():
        fail(f"{cid}: {rel} is not in {local}")
    elif multihash(path) != asset.get("file:checksum"):
        fail(f"{cid}: {rel} does not match its file:checksum")


for href in expected:
    cpath = (CAT / href).resolve()
    cid = cpath.parent.name
    if not cpath.exists():
        fail(f"{cid}: no collection.json")
        continue
    coll = json.loads(cpath.read_text())
    assets = coll["assets"]
    items = [link for link in coll["links"] if link["rel"] == "item"]
    data = [k for k, a in assets.items() if "data" in a.get("roles", [])]
    if items:
        mirror = [a for a in assets.values() if "collection-mirror" in a.get("roles", [])]
        if len(mirror) != 1 or mirror[0].get("href") != "./items.parquet":
            fail(f"{cid}: has {len(items)} items but no items.parquet collection-mirror asset")
        elif mirror[0].get("type") != "application/vnd.apache.parquet":
            fail(f"{cid}: items.parquet has type {mirror[0].get('type')}")
        if data:
            fail(f"{cid}: has items and also collection-level data assets {data}")
        for link in items:
            ipath = (cpath.parent / link["href"]).resolve()
            if not ipath.exists():
                fail(f"{cid}: item link {link['href']} has no file")
                continue
            item = json.loads(ipath.read_text())
            if item.get("collection") != cid or item["id"] != ipath.stem:
                fail(f"{ipath}: id or collection is wrong")
            a = item["assets"].get("data", {})
            for k in ("file:size", "file:checksum", "table:row_count"):
                if k not in a:
                    fail(f"{ipath}: data asset lacks {k}")
            check_local(cid, f"{item['id']}/{a.get('href', '').removeprefix('./')}", a)
    elif len(data) != 1:
        fail(f"{cid}: a single-file collection needs exactly one collection-level data asset, "
             f"has {data}")
    else:
        check_local(cid, assets[data[0]]["href"], assets[data[0]])

    pm = [link for link in coll["links"] if link["rel"] == "pmtiles"]
    if len(pm) != 1 or not pm[0].get("pmtiles:layers"):
        fail(f"{cid}: needs one rel:pmtiles link with pmtiles:layers")
    check_local(cid, assets["pmtiles"]["href"], assets["pmtiles"])
    styles = {k: a for k, a in assets.items() if "style" in a.get("roles", [])}
    defaults = [k for k, a in styles.items() if "default" in a["roles"]]
    if len(defaults) != 1:
        fail(f"{cid}: {len(defaults)} default styles")
    if "thumbnail" not in assets or not (cpath.parent / "thumbnail.png").exists():
        fail(f"{cid}: no thumbnail")
    for k, a in styles.items():
        style = json.loads((cpath.parent / a["href"]).read_text())
        classes = style_classes(style)
        if cid == "acute-food-insecurity":
            scen = style["layers"][0]["filter"][1][2]
            from_report = report[cid]["latest"]["scenarios"][scen]["phases"]
            names = {1: "Minimal", 2: "Stressed", 3: "Crisis", 4: "Emergency", 5: "Famine"}
            present = {names[p] for p in from_report}
        else:
            period = style["layers"][0]["filter"][1][2]
            present = set(report[cid]["period_phase_names"][period])
        missing = sorted(set(classes) - present)
        if missing:
            fail(f"{cid}: style {k} lists {missing}, absent from the data it draws")
        unstyled = sorted(present - set(classes))
        if unstyled:
            fail(f"{cid}: style {k} leaves {unstyled} without a legend class")

# 3. One item per partition.
coll_path = CAT / "acute-food-insecurity" / "collection.json"
coll = json.loads(coll_path.read_text())
ids = sorted(link["href"].split("/")[1] for link in coll["links"] if link["rel"] == "item")
parts = sorted(report["acute-food-insecurity"]["partitions"])
if ids != parts:
    fail(f"acute-food-insecurity items {ids} are not the partitions {parts}")
total = sum(p["rows"] for p in report["acute-food-insecurity"]["partitions"].values())
if total != coll["table:row_count"]:
    fail(f"partitions hold {total} rows, collection table:row_count {coll['table:row_count']}")

# 5. The item mirror itself.
if local is not None:
    try:
        import pyarrow.parquet as pq
    except ImportError:
        print("skip  pyarrow is not installed; items.parquet not read")
    else:
        t = pq.read_table(local / "acute-food-insecurity" / "items.parquet")
        for col in ("stac_version", "assets", "bbox", "geometry", "id"):
            if col not in t.column_names:
                fail(f"items.parquet lacks the {col} column")
        if sorted(t.column("id").to_pylist()) != ids:
            fail("items.parquet rows are not the items")

print(f"layout: {len(failures)} failure(s)")
sys.exit(1 if failures else 0)
