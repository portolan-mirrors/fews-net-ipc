#!/usr/bin/env python3
"""Generate the STAC metadata, styles, item index and READMEs under catalog/.

    python3 tools/make_catalog.py [--data-dir ../fews-net-ipc-work/publish]
                                  [--archive YEAR:LABEL:PATH ...]

Inputs: tools/fews.py (columns, phases, styles, URLs), tools/build_report.json
(counts, extents, profiles, per-partition checksums; tools/build_data.py) and
tools/upstream.json (sync times; tools/sync.py).

Writes catalog/catalog.json and catalog/README.md, and per collection
collection.json, README.md and styles/*.json; for acute-food-insecurity also
one item per year partition (<YYYY>/<YYYY>.json). With --data-dir it also
writes <data-dir>/acute-food-insecurity/items.parquet, the stac-geoparquet
mirror of the items, and records its size and checksum; without it the
values already in collection.json are kept. The AGENTS.md files are
hand-written and never touched.

--archive records an earlier version (role archive) of one year partition;
the archive assets already on an item are kept.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fews  # noqa: E402
from build_data import COLL, REGIONAL, file_multihash  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
REPORT = ROOT / "tools" / "build_report.json"
UPSTREAM = ROOT / "tools" / "upstream.json"

STAC = "1.1.0"
PORTOLAN = "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"
FILE_EXT = "https://stac-extensions.github.io/file/v2.1.0/schema.json"
TABLE_EXT = "https://stac-extensions.github.io/table/v1.2.0/schema.json"
PARQUET = "application/vnd.apache.parquet"
ROOT_TITLE = "FEWS NET acute food insecurity classifications"
TYPE_NAMES = {"INTEGER": "int32", "BIGINT": "int64", "DOUBLE": "float64", "VARCHAR": "string",
              "BOOLEAN": "boolean", "DATE": "date", "TIMESTAMP": "datetime"}
COLL_TITLE = "FEWS NET acute food insecurity classifications by unit, 2011 to present"
REG_TITLE = "FEWS NET regional current-situation maps, July 2009 to October 2022"

STYLES = [
    # id, scenario, title, description, default
    ("current-situation", "CS", "Current situation, newest analysis",
     "The IPC-compatible phase of each unit in the newest current-situation analysis of each "
     "country.", True),
    ("near-term-projection", "ML1", "Near-term projection, newest analysis",
     "The most likely phase in the first part of the newest projection of each country.",
     False),
    ("medium-term-projection", "ML2", "Medium-term projection, newest analysis",
     "The most likely phase in the second part of the newest projection of each country.",
     False),
]


def multihash(data: bytes) -> str:
    return "1220" + hashlib.sha256(data).hexdigest()


def dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")


def link(rel: str, href: str, typ: str, title: str, **extra) -> dict:
    return {"rel": rel, "href": href, "type": typ, "title": title, **extra}


def nav_links(json_path: str, title: str) -> list[dict]:
    """The four navigation links of the catalog-navigation contract."""
    return [
        link("alternate", f"{fews.BROWSER}/{json_path}", "text/html",
             f"{title} in the Portolan data browser"),
        link("vcs", fews.REPO, "text/html", "Source repository"),
        link("issues", f"{fews.REPO}/issues", "text/html", "Issue tracker"),
        link("about", fews.HOSTING, "text/html", "Hosting page on Source Cooperative"),
    ]


def nav_markdown(json_path: str) -> str:
    return (f"[Open in data browser]({fews.BROWSER}/{json_path}) · "
            f"[Source repository]({fews.REPO}) · [Report a problem]({fews.REPO}/issues) · "
            f"[Hosting repository]({fews.HOSTING})")


def license_links(fdw: bool = True) -> list[dict]:
    """The attribution terms, and for FDW data its data usage policies.

    Only FDW records carry a data usage policy; the regional shapefiles do not.
    """
    links = [link("license", fews.ATTRIBUTION_PAGE, "text/html",
                  "FEWS NET data attribution: terms of use and attribution policy")]
    if fdw:
        links.append(link("license", fews.USAGE_POLICY_PAGE, "text/html",
                          "FEWS NET data usage policies for FDW records (all mirrored FDW records "
                          "are 'Public: The source data may be made available for analysis by "
                          "anyone')"))
    return links


def providers(processing: str) -> list[dict]:
    return [
        {"name": "Famine Early Warning Systems Network (FEWS NET)",
         "description": "Produces the acute food insecurity classifications and the unit "
                        "boundaries, and serves them through the FEWS NET Data Warehouse.",
         "roles": ["producer", "licensor"], "url": fews.FEWS_HOME},
        {"name": "Portolan Mirrors",
         "description": processing,
         "roles": ["processor", "host"], "url": fews.REPO, "email": fews.CONTACT},
    ]


def iso(day: str, end: bool = False) -> str:
    return f"{day}T23:59:59Z" if end else f"{day}T00:00:00Z"


def columns_meta(columns: list[tuple[str, str, str]]) -> list[dict]:
    out = [{"name": n, "type": TYPE_NAMES[t], "description": d} for n, t, d in columns]
    return out


def fdw_columns() -> list[tuple[str, str, str]]:
    by = {c[0]: c for c in fews.API_COLUMNS + fews.DERIVED_COLUMNS}
    cols = [by[n] for n in fews.OUTPUT_ORDER]
    return cols + [("geometry", "VARCHAR", fews.GEOMETRY_DESCRIPTION),
                   ("bbox", "VARCHAR", "Bounding box of the geometry (GeoParquet 1.1 covering), "
                                       "for bbox-filtered reads. Null with the geometry.")]


def fix_geo_types(cols: list[dict]) -> list[dict]:
    for c in cols:
        if c["name"] == "geometry":
            c["type"] = "binary"
        elif c["name"] == "bbox":
            c["type"] = "struct"
    return cols


# ------------------------------------------------------------------ styles

def phase_match(column: str, classes: list[str], colours: dict[str, str]) -> list:
    expr = ["match", ["get", column]]
    for c in classes:
        expr += [c, colours[c]]
    return expr + [fews.NO_PHASE]


IPC_COLOURS = {v[0]: v[1] for v in fews.PHASES.values()}
FNFIS_COLOURS = {fews.FNFIS_NAMES[k]: fews.PHASES[k][1] for k in fews.FNFIS_NAMES}
IPC_ORDER = [v[0] for v in fews.PHASES.values()]


def latest_style(sid: str, scenario: str, title: str, description: str, present: list[str]) -> dict:
    classes = [c for c in IPC_ORDER if c in present]
    flt = ["==", ["get", "scenario"], scenario]
    return {
        "version": 8,
        "name": f"FEWS NET: {title}",
        "metadata": {"portolan:collection": COLL, "description": description},
        "sources": {"latest": {"type": "vector", "url": "pmtiles://../latest.pmtiles",
                               "attribution": "FEWS NET (fews.net)"}},
        "layers": [
            {"id": f"{sid}-fill", "type": "fill", "source": "latest", "source-layer": "latest",
             "filter": ["all", flt, ["==", ["geometry-type"], "Polygon"]],
             "paint": {"fill-color": phase_match("phase_name", classes, IPC_COLOURS),
                       "fill-opacity": 0.9}},
            {"id": f"{sid}-outline", "type": "line", "source": "latest", "source-layer": "latest",
             "filter": ["all", flt, ["==", ["geometry-type"], "Polygon"]],
             "paint": {"line-color": "rgba(60,60,60,0.45)", "line-width": 0.4}},
            {"id": f"{sid}-camps", "type": "circle", "source": "latest", "source-layer": "latest",
             "filter": ["all", flt, ["==", ["geometry-type"], "Point"]],
             "paint": {"circle-color": phase_match("phase_name", classes, IPC_COLOURS),
                       "circle-radius": 4, "circle-stroke-color": "#333333",
                       "circle-stroke-width": 0.8}},
        ],
    }


def regional_style(sid: str, period: str, title: str, description: str, present: list[str],
                   colours: dict, order: list[str]) -> dict:
    classes = [c for c in order if c in present]
    flt = ["all", ["==", ["get", "period"], period], ["==", ["get", "idp"], False]]
    return {
        "version": 8,
        "name": f"FEWS NET regional maps: {title}",
        "metadata": {"portolan:collection": REGIONAL, "description": description},
        "sources": {REGIONAL: {"type": "vector", "url": f"pmtiles://../{REGIONAL}.pmtiles",
                               "attribution": "FEWS NET (fews.net)"}},
        "layers": [
            {"id": f"{sid}-fill", "type": "fill", "source": REGIONAL, "source-layer": REGIONAL,
             "filter": flt,
             "paint": {"fill-color": phase_match("phase_name", classes, colours),
                       "fill-opacity": 0.9}},
            {"id": f"{sid}-outline", "type": "line", "source": REGIONAL,
             "source-layer": REGIONAL, "filter": flt,
             "paint": {"line-color": "rgba(60,60,60,0.35)", "line-width": 0.3}},
        ],
    }


def style_asset(path: Path, title: str, description: str, default: bool) -> dict:
    data = path.read_bytes()
    return {"href": f"./styles/{path.name}", "type": "application/vnd.mapbox.style+json",
            "title": title, "description": description,
            "roles": ["style", "default"] if default else ["style"],
            "file:size": len(data), "file:checksum": multihash(data)}


def thumbnail_asset(cdir: Path, title: str) -> dict | None:
    thumb = cdir / "thumbnail.png"
    if not thumb.exists():
        return None
    data = thumb.read_bytes()
    return {"href": "./thumbnail.png", "type": "image/png", "title": title,
            "description": "Render of the default style over a light basemap at the "
                           "collection's extent.",
            "roles": ["thumbnail"], "file:size": len(data), "file:checksum": multihash(data)}


# ------------------------------------------------------------------ items

def bbox_polygon(b: list[float]) -> dict:
    w, s, e, n = b
    return {"type": "Polygon", "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]]}


def year_item(year: str, part: dict, synced: str, archives: list[tuple[str, str, Path]]) -> dict:
    path = CATALOG / COLL / year / f"{year}.json"
    old = json.loads(path.read_text()) if path.exists() else None
    assets = {
        "data": {
            "href": f"./{year}.parquet", "type": PARQUET,
            "title": f"Classifications with projection_start in {year}, GeoParquet",
            "description": "Every FDW field, the derived columns and the unit geometry; one "
                           "row per data point. Columns are described in `table:columns` of "
                           "the collection.",
            "roles": ["data"], "file:size": part["file:size"],
            "file:checksum": part["file:checksum"], "table:row_count": part["rows"],
            "table:primary_geometry": "geometry",
        },
    }
    if old:
        for k, a in old["assets"].items():
            if k.startswith("version-"):
                assets[k] = a
    for y, label, p in archives:
        if y == year:
            assets[f"version-{label}"] = {
                "href": f"./versions/{label}.parquet", "type": PARQUET,
                "title": f"Earlier version of the {year} partition, synced {label}",
                "description": "The GeoParquet this item served before the sync that replaced "
                               "it. Never overwritten.",
                "roles": ["archive"], "file:size": p.stat().st_size,
                "file:checksum": file_multihash(p)}
    return {
        "type": "Feature", "stac_version": STAC,
        "stac_extensions": [FILE_EXT, TABLE_EXT],
        "id": year, "collection": COLL,
        "geometry": bbox_polygon(part["bbox"]), "bbox": part["bbox"],
        "properties": {
            "title": f"FEWS NET classifications, {year}",
            "description": (f"Every FEWS NET acute food insecurity data point whose period "
                            f"starts in {year} (`projection_start` {part['first_period']} to "
                            f"{part['last_period']}), from {part['countries']} countries."),
            "datetime": None,
            "start_datetime": iso(part["first_period"]),
            "end_datetime": iso(part["end"], end=True),
            "table:row_count": part["rows"],
            "updated": synced,
        },
        "assets": assets,
        "links": [
            link("root", "../../catalog.json", "application/json", ROOT_TITLE),
            link("parent", "../collection.json", "application/json", COLL_TITLE),
            link("collection", "../collection.json", "application/json", COLL_TITLE),
            link("self", f"{fews.PUBLIC}/{COLL}/{year}/{year}.json", "application/json",
                 f"FEWS NET classifications, {year}"),
            link("via", fews.API_HELP, "text/html", "FEWS NET API (original source)"),
        ],
    }


def write_items_parquet(items: list[dict], dest: Path) -> dict:
    import rustac

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part.parquet")
    rustac.write_sync(str(tmp), sorted(items, key=lambda i: i["id"]))
    back = rustac.read_sync(str(tmp))["features"]
    if sorted(i["id"] for i in back) != sorted(i["id"] for i in items):
        raise SystemExit("items.parquet does not round-trip the items")
    tmp.replace(dest)
    return {"file:size": dest.stat().st_size, "file:checksum": file_multihash(dest)}


# ------------------------------------------------------------------ collections

def old_asset(path: Path, key: str) -> dict | None:
    if not path.exists():
        return None
    return json.loads(path.read_text())["assets"].get(key)


def keep(path: Path, key: str) -> dict:
    a = old_asset(path, key)
    if not a or "file:size" not in a:
        raise SystemExit(f"no size and checksum for {key}: pass --data-dir with the built files")
    return {"file:size": a["file:size"], "file:checksum": a["file:checksum"]}


def fdw_collection(rep: dict, up: dict, items: list[dict], mirror: dict) -> dict:
    cdir = CATALOG / COLL
    synced = up[COLL]["synced"]
    lat = rep["latest"]
    assets = {
        "items": {
            "href": "./items.parquet", "type": PARQUET,
            "title": "Item index (stac-geoparquet)",
            "description": "One row per year item, with its assets and extents: the "
                           "stac-geoparquet mirror of the item JSON.",
            "roles": ["collection-mirror"], **mirror},
        "pmtiles": {
            "href": "./latest.pmtiles", "type": "application/vnd.pmtiles",
            "title": "Newest analysis of each country, PMTiles (layer: latest)",
            "description": (
                f"Vector tiles, zoom 0 to {lat['maxzoom']}: for each country FEWS NET still "
                "classifies, the area classifications of its newest current-situation, "
                "near-term and medium-term analysis (`scenario`). Carries only "
                + ", ".join(f"`{c}`" for c in lat["tile_columns"])
                + "; query the GeoParquet for the rest."),
            "roles": ["visual", "overview"],
            "file:size": lat["file:size"], "file:checksum": lat["file:checksum"],
            "pmtiles:layers": ["latest"]},
    }
    present = {s: [fews.PHASES[p][0] for p in v["phases"]] for s, v in lat["scenarios"].items()}
    for sid, scen, title, desc, default in STYLES:
        path = cdir / "styles" / f"{sid}.json"
        dump(path, latest_style(sid, scen, title, desc, present[scen]))
        classes = ", ".join(c for c in IPC_ORDER if c in present[scen])
        assets[f"style-{sid}"] = style_asset(path, title, f"{desc} Classes: {classes}.", default)
    th = thumbnail_asset(cdir, "Current situation, newest analysis, over a light basemap")
    if th:
        assets["thumbnail"] = th
    links = [
        link("root", "../catalog.json", "application/json", ROOT_TITLE),
        link("parent", "../catalog.json", "application/json", ROOT_TITLE),
        link("self", f"{fews.PUBLIC}/{COLL}/collection.json", "application/json", COLL_TITLE),
        link("describedby", "./README.md", "text/markdown", "Collection README"),
        link("agents", "./AGENTS.md", "text/markdown", "Collection agent guide"),
        link("via", fews.DATA_PAGE, "text/html",
             "FEWS NET acute food insecurity classification data (original source)"),
        link("via", fews.API_HELP, "text/html", "FEWS NET API: the ipcphase and feature endpoints"),
        *license_links(),
        link("pmtiles", "./latest.pmtiles", "application/vnd.pmtiles",
             "Newest analysis of each country, PMTiles (layer: latest)",
             **{"pmtiles:layers": ["latest"]}),
        link("related", f"../{REGIONAL}/collection.json", "application/json",
             "Regional current-situation maps, July 2009 to October 2022 (covers July 2009 to "
             "December 2010, before the FDW API starts)"),
        *[link("item", f"./{i['id']}/{i['id']}.json", "application/geo+json", i["properties"]["title"])
          for i in sorted(items, key=lambda i: i["id"])],
        *nav_links(f"{COLL}/collection.json", COLL_TITLE),
    ]
    return {
        "type": "Collection", "stac_version": STAC,
        "stac_extensions": [PORTOLAN, FILE_EXT, TABLE_EXT,
                            "https://stac-extensions.github.io/web-map-links/v1.3.0/schema.json"],
        "id": COLL, "title": COLL_TITLE,
        "description": (
            f"The acute food insecurity classifications of the [Famine Early Warning Systems "
            f"Network (FEWS NET)]({fews.FEWS_HOME}): an IPC-compatible phase, from 1 Minimal to "
            f"5 Famine, for each food security classification unit (an administrative area, "
            f"often split by livelihood zone), for the current situation and the near- and "
            f"medium-term projections, in {rep['countries']} countries from "
            f"{rep['first_period'][:7]}. Pulled from the [FEWS NET Data Warehouse API]"
            f"({fews.API_HELP}) with every field unchanged, joined to the boundary of each "
            f"unit, and stored as one GeoParquet per year of `projection_start`. FEWS NET "
            f"analysis is IPC-compatible: it uses IPC protocols but is not an IPC consensus "
            f"classification ([FEWS NET]({fews.IPC_PAGE})). Read the [agent guide](AGENTS.md) "
            f"before you count or compare."),
        "license": "other",
        "keywords": ["food security", "acute food insecurity", "IPC", "IPC-compatible",
                     "FEWS NET", "famine", "early warning", "humanitarian", "livelihood zones",
                     "projections"],
        "providers": providers(
            "Pulls the FDW ipcphase and feature endpoints each month, joins the phases to "
            "the unit geometries, writes year-partitioned GeoParquet, PMTiles, styles and "
            "documentation, and hosts the mirror on Source Cooperative. Values are copied "
            "unchanged; the derived columns are listed in table:columns."),
        "attribution": fews.ATTRIBUTION,
        "extent": {"spatial": {"bbox": [rep["bbox"]]},
                   "temporal": {"interval": [[iso(rep["first_period"]),
                                              iso(rep["last_end"], end=True)]]}},
        "updated": synced,
        "fews:newest_current_situation": rep["newest_current_situation"],
        "fews:newest_report": rep["newest_report"],
        "processing_notes": (
            f"tools/fetch_fdw.py requests `{fews.API}/ipcphase/?format=json&country_code=<CC>` "
            f"for every FDW country (three requests at a time, retries with backoff, User-Agent "
            f"`{fews.USER_AGENT}`) and the geometry of every unit the records use from "
            f"`{fews.API}/feature.geojson?country_code=<CC>&unit_type=<type>`, then "
            f"`/api/feature/<id>.geojson` for the rest. tools/build_data.py refuses any record "
            f"whose `data_usage_policy` is not Public, any unknown field, scenario, scale, "
            f"status or unit type, and any value outside 0 to 5; joins each record to its unit "
            f"geometry on `geographic_unit`; adds `year`, `scenario_group`, `phase`, "
            f"`phase_name` and four unit columns; and writes GeoParquet 1.1 (zstd, bbox "
            f"covering) per year, sorted by country, unit, period and scenario. The PMTiles "
            f"(tippecanoe, zoom 0 to {lat['maxzoom']}) hold the newest analysis per country and "
            f"scenario. The monthly sync asks FDW for records modified since the last sync "
            f"(`modified_after`) and rebuilds when any exist. Last data change: {synced}."),
        "assets": assets,
        "item_assets": {"data": {"type": PARQUET, "roles": ["data"],
                                 "title": "Year partition, GeoParquet"}},
        "links": links,
        "table:columns": fix_geo_types(columns_meta(fdw_columns())),
        "table:row_count": rep["rows"],
    }


REGIONAL_STYLES = [
    # id, which period, title, description, default
    ("first-period-fnfis", 0, "July 2009, FNFIS scale",
     "The first regional current-situation map, July 2009, on the FEWS NET Food Insecurity "
     "Severity Scale (FNFIS) used before March 2011.", True),
    ("last-period-ipc", -1, "October 2022, IPC scale",
     "The last regional current-situation map in the archive, October 2022, on the IPC "
     "scale.", False),
]


def regional_collection(rep: dict, up: dict) -> dict:
    cdir = CATALOG / REGIONAL
    synced = up[REGIONAL]["synced"]
    assets = {
        "data": {
            "href": f"./{REGIONAL}.parquet", "type": PARQUET,
            "title": "Regional current-situation polygons, every period, GeoParquet",
            "description": "One row per polygon of each regional shapefile in ALL_HFIC.zip, "
                           "with the region, the month, the scale and the phase.",
            "roles": ["data"], **rep["parquet"], "table:row_count": rep["rows"],
            "table:primary_geometry": "geometry"},
        "pmtiles": {
            "href": f"./{REGIONAL}.pmtiles", "type": "application/vnd.pmtiles",
            "title": f"Regional maps, PMTiles (layer: {REGIONAL})",
            "description": (f"Vector tiles, zoom 0 to {rep['maxzoom']}, of every period: "
                            "filter on `period` to draw one map. Carries only "
                            + ", ".join(f"`{c}`" for c in rep["tile_columns"]) + "."),
            "roles": ["visual", "overview"], **rep["pmtiles"], "pmtiles:layers": [REGIONAL]},
        "source": {
            "href": fews.ARCHIVE_ZIP, "type": "application/zip",
            "title": "ALL_HFIC.zip, FEWS NET's archive of regional current-situation "
                     "shapefiles (original source)",
            "description": "The zip these rows were converted from: shapefiles, map images, "
                           "ArcGIS layer files and Readme.pdf.",
            "roles": ["source"],
            "file:size": rep["archive"]["size"], "file:checksum": "1220" + rep["archive"]["sha256"]},
    }
    periods = rep["periods"]
    for sid, idx, title, desc, default in REGIONAL_STYLES:
        period = periods[idx]
        fnfis = period < "2011-03-01"
        colours, order = (FNFIS_COLOURS, list(fews.FNFIS_NAMES.values())) if fnfis else \
            (IPC_COLOURS, IPC_ORDER)
        present = rep["period_phase_names"][period]
        path = cdir / "styles" / f"{sid}.json"
        dump(path, regional_style(sid, period, title, desc, present, colours, order))
        classes = ", ".join(c for c in order if c in present)
        assets[f"style-{sid}"] = style_asset(path, title, f"{desc} Classes: {classes}.", default)
    th = thumbnail_asset(cdir, "July 2009 regional map (FNFIS) over a light basemap")
    if th:
        assets["thumbnail"] = th
    cols = [(n, t, d) for n, t, d in fews.REGIONAL_COLUMNS] + [
        ("geometry", "VARCHAR", "Polygon of the class in the regional shapefile (a point for "
                                "the IDP files), WKB, OGC:CRS84. Coordinates are the "
                                "shapefile's own; files without a .prj are in degrees."),
        ("bbox", "VARCHAR", "Bounding box of the geometry (GeoParquet 1.1 covering).")]
    return {
        "type": "Collection", "stac_version": STAC,
        "stac_extensions": [PORTOLAN, FILE_EXT, TABLE_EXT,
                            "https://stac-extensions.github.io/web-map-links/v1.3.0/schema.json"],
        "id": REGIONAL, "title": REG_TITLE,
        "description": (
            f"FEWS NET's historical regional current-situation maps, from [ALL_HFIC.zip]"
            f"({fews.ARCHIVE_ZIP}) on the [acute food insecurity data page]({fews.DATA_PAGE}): "
            f"{len(periods)} map periods from {periods[0][:7]} to "
            f"{periods[-1][:7]}, as polygons of equal phase with no unit or country. The FDW "
            f"API behind the [unit-level collection](../{COLL}/README.md) starts in January "
            f"2011, so this archive is the one here for July 2009 to December 2010. Before March 2011 the phases "
            f"are on FEWS NET's own Food Insecurity Severity Scale (FNFIS), not the IPC. Read "
            f"the [agent guide](AGENTS.md) first."),
        "license": "other",
        "keywords": ["food security", "acute food insecurity", "IPC", "FNFIS", "FEWS NET",
                     "historical", "regional maps"],
        "providers": providers(
            "Converts the regional shapefiles of ALL_HFIC.zip to one GeoParquet with PMTiles, "
            "styles and documentation, and hosts the mirror on Source Cooperative."),
        "attribution": fews.ATTRIBUTION,
        "extent": {"spatial": {"bbox": [rep["bbox"]]},
                   "temporal": {"interval": [[iso(periods[0]), iso(periods[-1])]]}},
        "updated": synced,
        "processing_notes": (
            f"tools/fetch_archive.py downloads {fews.ARCHIVE_ZIP} (HTTP Last-Modified "
            f"{rep['archive']['last_modified']}). tools/build_data.py reads each of its "
            f"{rep['shapefiles']} shapefiles with GDAL, takes the region and month from the file "
            f"name and the `CS` and `HA0` columns as `cs` and `ha0`, sets `scale` from the "
            f"month (FNFIS before March 2011), and writes one GeoParquet 1.1 and PMTiles. "
            f"{len(rep['shapefiles_without_prj'])} shapefiles have no .prj; their coordinates "
            f"are checked to be degrees and kept as WGS 84. The sync re-checks the archive's "
            f"ETag each month."),
        "assets": assets,
        "links": [
            link("root", "../catalog.json", "application/json", ROOT_TITLE),
            link("parent", "../catalog.json", "application/json", ROOT_TITLE),
            link("self", f"{fews.PUBLIC}/{REGIONAL}/collection.json", "application/json",
                 REG_TITLE),
            link("describedby", "./README.md", "text/markdown", "Collection README"),
            link("agents", "./AGENTS.md", "text/markdown", "Collection agent guide"),
            link("via", fews.DATA_PAGE, "text/html",
                 "FEWS NET acute food insecurity classification data (original source)"),
            *license_links(fdw=False),
            link("pmtiles", f"./{REGIONAL}.pmtiles", "application/vnd.pmtiles",
                 f"Regional maps, PMTiles (layer: {REGIONAL})",
                 **{"pmtiles:layers": [REGIONAL]}),
            link("related", f"../{COLL}/collection.json", "application/json",
                 "Unit-level classifications, 2011 to present"),
            *nav_links(f"{REGIONAL}/collection.json", REG_TITLE),
        ],
        "table:columns": fix_geo_types(columns_meta(cols)),
        "table:row_count": rep["rows"],
    }


# ------------------------------------------------------------------ READMEs

def column_table(cols: list[dict]) -> str:
    rows = ["| Column | Type | Description |", "|---|---|---|"]
    for c in cols:
        rows.append(f"| `{c['name']}` | {c['type']} | {c['description'].replace('|', '/')} |")
    return "\n".join(rows)


def profile_line(prof: list, limit: int = 8) -> str:
    shown = [f"{'null' if v is None else v} ({c:,})" for v, c in prof[:limit]]
    return "; ".join(shown) + ("; ..." if len(prof) > limit else "")


def fdw_readme(coll: dict, rep: dict) -> str:
    years = "\n".join(
        f"| [{y}]({fews.BROWSER}/{COLL}/{y}/{y}.json) | {p['rows']:,} | {p['countries']} | "
        f"{p['first_period']} to {p['last_period']} | {p['file:size'] / 1e6:.0f} MB |"
        for y, p in sorted(rep["partitions"].items()))
    styles = "\n".join(f"| {t}{' (default)' if d else ''} | `{s}` |" for _, s, t, _, d in STYLES)
    prof = rep["profiles"]
    unit_rows = "\n".join(f"| `{k}` | {v} |" for k, v in fews.UNIT_TYPES.items())
    cs_year = rep["newest_current_situation"][:4]
    url = f"{fews.PUBLIC}/{COLL}/{cs_year}/{cs_year}.parquet"
    parts = rep["partitions"]
    small = [y for y in parts if str(int(y) - 1) in parts and str(int(y) + 1) in parts
             and parts[y]["rows"] * 2 < min(parts[str(int(y) - 1)]["rows"],
                                            parts[str(int(y) + 1)]["rows"])]
    gaps = "".join(
        f"- The {y} partition holds {parts[y]['rows']:,} rows, against "
        f"{parts[str(int(y) - 1)]['rows']:,} in {int(y) - 1} and {parts[str(int(y) + 1)]['rows']:,} "
        f"in {int(y) + 1}: FDW holds few classifications with a period starting in {y}. FEWS NET "
        "does not explain the gap on its data pages.\n" for y in small)
    return f"""# {coll['title']}

{nav_markdown(f'{COLL}/collection.json')}

{coll['description']}

## What the data describes

FEWS NET classifies how severe acute food insecurity is in each area it monitors, on the five-phase IPC Acute Food Insecurity scale. "In order for a geographic area to be classified in a given IPC Acute Food Insecurity Phase, at least 20 percent of the area's population must meet the specific classification description for that Phase or a higher Phase" ([FEWS NET, What is the IPC?]({fews.IPC_PAGE})). Each row of this table is one such classification: one unit, one period, one scenario.

- **Current situation** (`scenario` `CS`) describes the analysis month. **Projections** (`ML1` near term, `ML2` medium term) give the most likely outcome over the following months: "Every four months, FEWS NET analysts use the scenario development process to estimate food security outcomes for the coming eight months" ([How We Make Projections]({fews.PROJECTIONS_PAGE})). Food Security Outlooks come out in February, June and October; in other months Key Message Updates revise the projections, so the current situation is mapped three times a year while projections change monthly.
- **IPC-compatible, not IPC.** "IPC-compatible analysis uses key IPC protocols, but it is not necessarily built on multi-partner technical consensus" ([FEWS NET]({fews.IPC_PAGE})). A FEWS NET phase can differ from the official IPC classification of the same area and period. See [AGENTS.md](AGENTS.md#phase-versus-ipc-classification).
- **Coverage.** The table starts in {rep['first_period'][:7]} and holds {rep['countries']} countries; FEWS NET has added and dropped countries over time. Row counts per year are in the table below and in `table:row_count` of each item.

The newest current-situation month in the table is `fews:newest_current_situation` in [collection.json](collection.json), and the newest report month is `fews:newest_report`.

## Partitions

One item per year of `projection_start`. Each item's `data` asset is that year's GeoParquet; [items.parquet]({fews.PUBLIC}/{COLL}/items.parquet) indexes them all.

| Year | Rows | Countries | `projection_start` | Size |
|---|---|---|---|---|
{years}

These numbers are regenerated from tools/build_report.json at every sync.

## Quick start

The areas in Phase 4 (Emergency) or worse in the newest current-situation month (in the {cs_year} partition, the year of `fews:newest_current_situation`), with DuckDB:

```sql
INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs;
SELECT country, geographic_unit_full_name, phase_name, projection_start
FROM read_parquet('{url}')
WHERE scenario = 'CS'
  AND classification_scale <> 'IPC Highest Household'
  AND projection_start = (SELECT max(projection_start)
                          FROM read_parquet('{url}')
                          WHERE scenario = 'CS'
                            AND classification_scale <> 'IPC Highest Household')
  AND phase >= 4
ORDER BY country, geographic_unit_full_name;
```

More recipes, including reading several years at once and choosing between duplicate rows, are in [AGENTS.md](AGENTS.md).

## Columns

Every column is described in `table:columns` of [collection.json](collection.json). Values from FDW are unchanged; `year`, `scenario_group`, `phase`, `phase_name` and the four `unit_` columns are added.

Values across the whole table:

- `scenario`: {profile_line(prof['scenario'])}
- `classification_scale`: {profile_line(prof['classification_scale'])}
- `phase_name`: {profile_line(prof['phase_name'])}
- `status`: {profile_line(prof['status'])}
- `is_allowing_for_assistance`: {profile_line(prof['is_allowing_for_assistance'])}

Unit types (`unit_type`):

| Code | Meaning |
|---|---|
{unit_rows}

## Map styles

All three styles read [latest.pmtiles]({fews.PUBLIC}/{COLL}/latest.pmtiles), the newest analysis of each country FEWS NET still classifies (a country whose newest report is more than a year older than the newest report in the table is left off). Colours are the IPC phase colours: Minimal `#CDFACD`, Stressed `#FAE61E`, Crisis `#E67800`, Emergency `#C80000`, Famine `#640000`. Camps are drawn as points.

| Style | `scenario` |
|---|---|
{styles}

The legend lists only the phases present in the newest analysis.

## Known limitations

- The FDW API starts in {rep['first_period'][:7]}; FEWS NET's own page says its data date "back to June 2009". This catalog covers July 2009 to December 2010 only through the regional polygons in [ALL_HFIC.zip]({fews.ARCHIVE_ZIP}), mirrored in the [regional collection](../{REGIONAL}/README.md).
{gaps}- {len(rep['units_without_geometry'])} units ({rep['rows_without_geometry']:,} rows) have no geometry: FDW answers 404 for their feature. Their rows are kept with a null geometry.
- FDW holds both an "allowing for assistance" and a "not allowing for assistance" row for some units and periods. Count units, not rows; see [AGENTS.md](AGENTS.md).
- `preference_rating` and `is_allowing_for_assistance` are not defined by FDW; `pct_phase3` to `pct_phase5` are always null.

## License and attribution

{fews.LICENSE_TITLE}. {fews.FDW_PUBLIC_NOTE} FEWS NET's [terms]({fews.ATTRIBUTION_PAGE}) say: "If using data provided through the fews.net website in any way, direct or manipulated, you must include attribution for the data you use in the manner indicated in the metadata included with the data or documentation", and anyone who passes the data on must "include the same acknowledgment requirement in any sub-licenses of the data". They also say: "You must not claim or imply that FEWS NET endorses your use of the data". On maps, "attribute the source data clearly and prominently on the visual itself or within the key/legend and include a link to fews.net". HDX lists the FEWS NET country datasets as CC BY with no version ([example]({fews.HDX_EXAMPLE})); this catalog follows FEWS NET's own terms, so `license` is `other`.

Attribution: {fews.ATTRIBUTION}.

## Provenance

{coll['processing_notes']}
"""


def regional_readme(coll: dict, rep: dict) -> str:
    regions = "; ".join(f"{v} ({c:,})" for v, c in rep["profiles"]["region"])
    styles = "\n".join(f"| {t}{' (default)' if d else ''} | {rep['periods'][i]} |"
                       for _, i, t, _, d in REGIONAL_STYLES)
    return f"""# {coll['title']}

{nav_markdown(f'{REGIONAL}/collection.json')}

{coll['description']}

## What the data describes

[Readme.pdf in the archive]({fews.ARCHIVE_ZIP}): "This folder contains historical FEWS NET current situation (CS) (non-projection) shapefiles. The content is divided into regional folders which each contain data dating back to July 2009." Each shapefile is one region and one month; its polygons merge all areas of one phase, so a row is a class of a regional map, not a unit. There are no projections, no countries and no unit ids: use the [unit-level collection](../{COLL}/README.md) from 2011 on.

- "Data from before March 2011 uses FEWS NET Food Insecurity Severity Scale (FNFIS), a scale similar to the IPC, but with differing classification criteria" (Readme.pdf). `scale` marks the two; `phase_name` uses the FNFIS names before March 2011.
- "If HA0 = 1, then the phase classification would likely be at least one phase worse without current or programmed humanitarian assistance" (Readme.pdf).
- The archive's HTTP Last-Modified date is {rep['archive']['last_modified']}; its last period is {rep['periods'][-1][:7]}.

Rows by region: {regions}. Periods: {len(rep['periods'])}, from {rep['periods'][0]} to {rep['periods'][-1]}; `table:row_count` in [collection.json](collection.json) is the row count.

## Quick start

The worst class each region's map showed in each period, reading no geometry (the polygons are large; the [agent guide](AGENTS.md) has an area recipe):

```sql
INSTALL httpfs; LOAD httpfs;
SELECT period, scale, region, max(phase) AS worst_phase, arg_max(phase_name, phase) AS worst_class
FROM read_parquet('{fews.PUBLIC}/{REGIONAL}/{REGIONAL}.parquet')
WHERE NOT idp AND phase IS NOT NULL
GROUP BY ALL
ORDER BY period, region;
```

## Columns

Every column is described in `table:columns` of [collection.json](collection.json).

- `cs` values: {profile_line(rep['profiles']['cs'])}. Readme.pdf documents only the phases; the archive's layer files also list "Others", "No Data" and "Parks and reserves" classes without saying which code is which, so `phase` is null for 0, 88 and 99.
- `ha0` values: {profile_line(rep['profiles']['ha0'])}. Only 0 and 1 are documented.

## Map styles

The tiles hold every period on top of each other; each style draws one period.

| Style | Period |
|---|---|
{styles}

FNFIS classes take the colour of the IPC phase with the same number, as FEWSNET_Legend.lyr pairs the two scales by number; the FNFIS criteria differ, so do not read the two maps as the same scale.

## Known limitations

- The archive stops at {rep['periods'][-1][:7]} and is not updated; newer regional maps are not in it.
- {len(rep['shapefiles_without_prj'])} shapefiles have no .prj file; their coordinates are in degrees and are read as WGS 84.
- The polygons overlap between periods by design: filter on `period` before you compute areas or draw a map.

## License and attribution

{fews.LICENSE_TITLE}. The archive's shapefiles carry no data usage policy of their own. The terms are those of the [FEWS NET data attribution page]({fews.ATTRIBUTION_PAGE}); see the [unit-level collection](../{COLL}/README.md#license-and-attribution) for the quoted terms.

Attribution: {fews.ATTRIBUTION}.

## Provenance

{coll['processing_notes']}
"""


def root_readme(rep: dict) -> str:
    a, r = rep[COLL], rep[REGIONAL]
    return f"""# {ROOT_TITLE}

{nav_markdown('catalog.json')}

A Portolan mirror of the acute food insecurity classifications of the [Famine Early Warning Systems Network (FEWS NET)]({fews.FEWS_HOME}). FEWS NET classifies the current and projected severity of acute food insecurity in the countries it monitors on the IPC Acute Food Insecurity scale, from Phase 1 (Minimal) to Phase 5 (Famine). FEWS NET's projections are meant to help \"decision-makers anticipate, plan for, and respond to humanitarian crises\" ([How We Make Projections]({fews.PROJECTIONS_PAGE})). Here the classifications are one GeoParquet per year, joined to FEWS NET's unit boundaries, with map tiles of the newest analysis in the IPC colours, refreshed monthly.

FEWS NET's analysis is IPC-compatible: "IPC-compatible analysis uses key IPC protocols, but it is not necessarily built on multi-partner technical consensus" ([FEWS NET]({fews.IPC_PAGE})). It is not the official IPC classification; the [collection agent guide]({COLL}/AGENTS.md#phase-versus-ipc-classification) explains the differences.

| Collection | Id | Rows | Span |
|---|---|---|---|
| [{COLL_TITLE}]({fews.BROWSER}/{COLL}/collection.json) ([README]({COLL}/README.md)) | `{COLL}` | {a['rows']:,} | {a['first_period'][:7]} to {a['last_end'][:7]} |
| [{REG_TITLE}]({fews.BROWSER}/{REGIONAL}/collection.json) ([README]({REGIONAL}/README.md)) | `{REGIONAL}` | {r['rows']:,} | {r['periods'][0][:7]} to {r['periods'][-1][:7]} |

Row counts are `table:row_count` in each collection.json, regenerated at every sync. Start with the [agent guide](AGENTS.md).

## License

{fews.LICENSE_TITLE}. Attribute the data to FEWS NET and link to [fews.net]({fews.FEWS_HOME}); pass the same attribution requirement on to anyone you share the data with; do not imply that FEWS NET endorses your use. The full terms are on FEWS NET's [data attribution page]({fews.ATTRIBUTION_PAGE}).

## How this mirror stays current

A [scheduled workflow]({fews.REPO}/blob/main/.github/workflows/sync.yml) asks the FEWS NET Data Warehouse each month whether any record changed since the last sync. When one did, it pulls every record again, rebuilds and uploads only the year partitions whose rows changed (keeping each replaced partition as an archive), rebuilds the map tiles, and republishes the metadata. See the [repository README]({fews.REPO}#how-this-mirror-stays-current).
"""


# ------------------------------------------------------------------ main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data-dir", type=Path)
    ap.add_argument("--archive", action="append", default=[], help="YEAR:LABEL:PATH")
    args = ap.parse_args(argv)
    rep = json.loads(REPORT.read_text())
    up = json.loads(UPSTREAM.read_text())
    archives = []
    for a in args.archive:
        y, label, p = a.split(":", 2)
        archives.append((y, label, Path(p)))

    fdw = rep[COLL]
    items = []
    for y, part in sorted(fdw["partitions"].items()):
        synced = up[COLL]["partitions"].get(y, {}).get("synced", up[COLL]["synced"])
        item = year_item(y, part, synced, archives)
        dump(CATALOG / COLL / y / f"{y}.json", item)
        items.append(item)
    # Items of years that no longer exist are not expected; refuse silently stale files.
    for d in (CATALOG / COLL).iterdir():
        if d.is_dir() and d.name.isdigit() and d.name not in fdw["partitions"]:
            raise SystemExit(f"{d} has no partition in the build report; remove it by hand")
    cpath = CATALOG / COLL / "collection.json"
    if args.data_dir:
        mirror = write_items_parquet(items, args.data_dir / COLL / "items.parquet")
    else:
        mirror = keep(cpath, "items")
    coll = fdw_collection(fdw, up, items, mirror)
    dump(cpath, coll)
    (CATALOG / COLL / "README.md").write_text(fdw_readme(coll, fdw))

    reg = regional_collection(rep[REGIONAL], up)
    dump(CATALOG / REGIONAL / "collection.json", reg)
    (CATALOG / REGIONAL / "README.md").write_text(regional_readme(reg, rep[REGIONAL]))

    newest = max(up[COLL]["synced"], up[REGIONAL]["synced"], up.get("checked") or "")
    root = {
        "type": "Catalog", "stac_version": STAC, "stac_extensions": [PORTOLAN],
        "id": "fews-net-ipc", "title": ROOT_TITLE,
        "description": (
            f"Mirror of the [FEWS NET]({fews.FEWS_HOME}) acute food insecurity "
            "classifications: IPC-compatible phases (1 Minimal to 5 Famine) for the current "
            "situation and the projections of each classification unit from January 2011, "
            "as year-partitioned GeoParquet with the unit boundaries, plus FEWS NET's "
            "regional current-situation maps from July 2009. Pulled monthly from the public "
            f"[FEWS NET Data Warehouse API]({fews.API_HELP}). Attribution to FEWS NET is "
            "required. Start with the [agent guide](AGENTS.md)."),
        "updated": newest,
        "links": [
            link("root", "./catalog.json", "application/json", ROOT_TITLE),
            link("self", f"{fews.PUBLIC}/catalog.json", "application/json", ROOT_TITLE),
            link("describedby", "./README.md", "text/markdown", "Catalog README"),
            link("agents", "./AGENTS.md", "text/markdown", "Catalog agent guide"),
            link("icon", "./_assets/icon.png", "image/png",
                 "Five IPC phase colours (drawn for this mirror, not a FEWS NET logo)"),
            link("via", fews.DATA_PAGE, "text/html",
                 "FEWS NET acute food insecurity classification data (original source)"),
            *license_links(),
            link("child", f"./{COLL}/collection.json", "application/json", COLL_TITLE),
            link("child", f"./{REGIONAL}/collection.json", "application/json", REG_TITLE),
            *nav_links("catalog.json", ROOT_TITLE),
        ],
    }
    dump(CATALOG / "catalog.json", root)
    (CATALOG / "README.md").write_text(root_readme(rep))
    print("catalog written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
