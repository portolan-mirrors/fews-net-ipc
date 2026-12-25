# FEWS NET acute food insecurity classifications by unit, 2011 to present

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/collection.json) · [Source repository](https://github.com/portolan-mirrors/fews-net-ipc) · [Report a problem](https://github.com/portolan-mirrors/fews-net-ipc/issues) · [Hosting repository](https://source.coop/portolan-mirrors/fews-net-ipc)

The acute food insecurity classifications of the [Famine Early Warning Systems Network (FEWS NET)](https://fews.net/): an IPC-compatible phase, from 1 Minimal to 5 Famine, for each food security classification unit (an administrative area, often split by livelihood zone), for the current situation and the near- and medium-term projections, in 45 countries from 2011-01. Pulled from the [FEWS NET Data Warehouse API](https://help.fews.net/fde/v3/fews-net-api) with every field unchanged, joined to the boundary of each unit, and stored as one GeoParquet per year of `projection_start`. FEWS NET analysis is IPC-compatible: it uses IPC protocols but is not an IPC consensus classification ([FEWS NET](https://fews.net/about/integrated-phase-classification)). Read the [agent guide](AGENTS.md) before you count or compare.

## What the data describes

FEWS NET classifies how severe acute food insecurity is in each area it monitors, on the five-phase IPC Acute Food Insecurity scale. "In order for a geographic area to be classified in a given IPC Acute Food Insecurity Phase, at least 20 percent of the area's population must meet the specific classification description for that Phase or a higher Phase" ([FEWS NET, What is the IPC?](https://fews.net/about/integrated-phase-classification)). Each row of this table is one such classification: one unit, one period, one scenario.

- **Current situation** (`scenario` `CS`) describes the analysis month. **Projections** (`ML1` near term, `ML2` medium term) give the most likely outcome over the following months: "Every four months, FEWS NET analysts use the scenario development process to estimate food security outcomes for the coming eight months" ([How We Make Projections](https://fews.net/about/projections)). Food Security Outlooks come out in February, June and October; in other months Key Message Updates revise the projections, so the current situation is mapped three times a year while projections change monthly.
- **IPC-compatible, not IPC.** "IPC-compatible analysis uses key IPC protocols, but it is not necessarily built on multi-partner technical consensus" ([FEWS NET](https://fews.net/about/integrated-phase-classification)). A FEWS NET phase can differ from the official IPC classification of the same area and period. See [AGENTS.md](AGENTS.md#phase-versus-ipc-classification).
- **Coverage.** The table starts in 2011-01 and holds 45 countries; FEWS NET has added and dropped countries over time. Row counts per year are in the table below and in `table:row_count` of each item.

The newest current-situation month in the table is `fews:newest_current_situation` in [collection.json](collection.json), and the newest report month is `fews:newest_report`.

## Partitions

One item per year of `projection_start`. Each item's `data` asset is that year's GeoParquet; [items.parquet](https://data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/items.parquet) indexes them all.

| Year | Rows | Countries | `projection_start` | Size |
|---|---|---|---|---|
| [2011](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2011/2011.json) | 37,119 | 20 | 2011-01-01 to 2011-10-01 | 30 MB |
| [2012](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2012/2012.json) | 47,324 | 20 | 2012-01-01 to 2012-10-01 | 30 MB |
| [2013](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2013/2013.json) | 48,340 | 20 | 2013-01-01 to 2013-10-01 | 35 MB |
| [2014](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2014/2014.json) | 48,324 | 21 | 2014-01-01 to 2014-10-01 | 36 MB |
| [2015](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2015/2015.json) | 46,968 | 23 | 2015-01-01 to 2015-10-01 | 31 MB |
| [2016](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2016/2016.json) | 37,225 | 21 | 2016-01-01 to 2016-10-01 | 48 MB |
| [2017](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2017/2017.json) | 37,985 | 21 | 2017-02-01 to 2017-10-01 | 50 MB |
| [2018](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2018/2018.json) | 38,152 | 22 | 2018-02-01 to 2018-12-01 | 53 MB |
| [2019](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2019/2019.json) | 76,924 | 19 | 2019-02-01 to 2019-12-01 | 67 MB |
| [2020](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2020/2020.json) | 135,069 | 29 | 2020-01-01 to 2020-12-01 | 63 MB |
| [2021](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2021/2021.json) | 143,602 | 29 | 2021-01-01 to 2021-12-01 | 88 MB |
| [2022](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2022/2022.json) | 140,345 | 30 | 2022-01-01 to 2022-12-01 | 66 MB |
| [2023](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2023/2023.json) | 155,151 | 31 | 2023-01-01 to 2023-12-01 | 70 MB |
| [2024](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2024/2024.json) | 153,109 | 33 | 2024-01-01 to 2024-12-01 | 60 MB |
| [2025](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2025/2025.json) | 39,697 | 32 | 2025-01-01 to 2025-12-01 | 59 MB |
| [2026](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2026/2026.json) | 162,582 | 39 | 2026-01-01 to 2026-12-01 | 100 MB |
| [2027](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2027/2027.json) | 13,277 | 39 | 2027-01-01 to 2027-05-01 | 94 MB |

These numbers are regenerated from tools/build_report.json at every sync.

## Quick start

The areas in Phase 4 (Emergency) or worse in the newest current-situation month (in the 2026 partition, the year of `fews:newest_current_situation`), with DuckDB:

```sql
INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs;
SELECT country, geographic_unit_full_name, phase_name, projection_start
FROM read_parquet('https://data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2026/2026.parquet')
WHERE scenario = 'CS'
  AND classification_scale <> 'IPC Highest Household'
  AND projection_start = (SELECT max(projection_start)
                          FROM read_parquet('https://data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2026/2026.parquet')
                          WHERE scenario = 'CS'
                            AND classification_scale <> 'IPC Highest Household')
  AND phase >= 4
ORDER BY country, geographic_unit_full_name;
```

More recipes, including reading several years at once and choosing between duplicate rows, are in [AGENTS.md](AGENTS.md).

## Columns

Every column is described in `table:columns` of [collection.json](collection.json). Values from FDW are unchanged; `year`, `scenario_group`, `phase`, `phase_name` and the four `unit_` columns are added.

Values across the whole table:

- `scenario`: ML1 (560,599); ML2 (560,496); CS (239,265); ML (833)
- `classification_scale`: IPC 3.1 (588,060); IPC 3.0 (423,912); IPC 2.0 (346,006); IPC 3.1-aligned (1,694); IPC Highest Household (1,521)
- `phase_name`: Minimal (565,892); Stressed (444,118); Crisis (280,244); Emergency (42,806); null (27,592); Famine (541)
- `status`: Collected (1,333,616); Not Projected (26,743); Not Available (792); Missing Historic Data (42)
- `is_allowing_for_assistance`: False (1,296,548); True (58,765); null (5,880)

Unit types (`unit_type`):

| Code | Meaning |
|---|---|
| `fsc_admin_lhz` | Food security classification unit: an administrative area split by livelihood zone (FDW 'FSC Combined Admin/Livelihood Zone') |
| `fsc_admin` | Food security classification unit on administrative boundaries (FDW 'FSC Admin Zone') |
| `fsc_lhz` | Food security classification unit on livelihood zones (FDW 'FSC Livelihood Zone') |
| `fsc_rm_admin` | Unit of a remotely monitored country, on administrative boundaries (FDW 'FSC Remote Monitoring Admin Zone') |
| `fsc_urban` | Urban area classified on its own (FDW 'FSC Urban Area') |
| `idp_camp` | Camp or settlement of displaced people, refugees included, as a point (FDW 'IDP camp', unit sets 'Settlements of Displaced Populations') |
| `national_park` | National park or reserve classified on its own (FDW 'National Park/Reserve') |
| `admin0` | A whole country (FDW 'Admin 0'); only the national highest-household classifications use it |

## Map styles

All three styles read [latest.pmtiles](https://data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/latest.pmtiles), the newest analysis of each country FEWS NET still classifies (a country whose newest report is more than a year older than the newest report in the table is left off). Colours are the IPC phase colours: Minimal `#CDFACD`, Stressed `#FAE61E`, Crisis `#E67800`, Emergency `#C80000`, Famine `#640000`. Camps are drawn as points.

| Style | `scenario` |
|---|---|
| Current situation, newest analysis (default) | `CS` |
| Near-term projection, newest analysis | `ML1` |
| Medium-term projection, newest analysis | `ML2` |

The legend lists only the phases present in the newest analysis.

## Known limitations

- The FDW API starts in 2011-01; FEWS NET's own page says its data date "back to June 2009". This catalog covers July 2009 to December 2010 only through the regional polygons in [ALL_HFIC.zip](https://shapefiles.fews.net/ALL_HFIC.zip), mirrored in the [regional collection](../regional-current-situation/README.md).
- The 2025 partition holds 39,697 rows, against 153,109 in 2024 and 162,582 in 2026: FDW holds few classifications with a period starting in 2025. FEWS NET does not explain the gap on its data pages.
- 68 units (1,700 rows) have no geometry: FDW answers 404 for their feature. Their rows are kept with a null geometry.
- FDW holds both an "allowing for assistance" and a "not allowing for assistance" row for some units and periods. Count units, not rows; see [AGENTS.md](AGENTS.md).
- `preference_rating` and `is_allowing_for_assistance` are not defined by FDW; `pct_phase3` to `pct_phase5` are always null.

## License and attribution

FEWS NET data and information use and attribution policy (attribution required). Every FDW record mirrored here carries the Public data usage policy ("may be made available for analysis by anyone"). FEWS NET's [terms](https://fews.net/data-attribution) say: "If using data provided through the fews.net website in any way, direct or manipulated, you must include attribution for the data you use in the manner indicated in the metadata included with the data or documentation", and anyone who passes the data on must "include the same acknowledgment requirement in any sub-licenses of the data". They also say: "You must not claim or imply that FEWS NET endorses your use of the data". On maps, "attribute the source data clearly and prominently on the visual itself or within the key/legend and include a link to fews.net". HDX lists the FEWS NET country datasets as CC BY with no version ([example](https://data.humdata.org/dataset/sudan-acute-food-insecurity-classification)); this catalog follows FEWS NET's own terms, so `license` is `other`.

Attribution: Famine Early Warning Systems Network (FEWS NET), https://fews.net/.

## Provenance

tools/fetch_fdw.py requests `https://fdw.fews.net/api/ipcphase/?format=json&country_code=<CC>` for every FDW country (three requests at a time, retries with backoff, User-Agent `portolan-mirror/1.0 (+https://github.com/portolan-mirrors/fews-net-ipc)`) and the geometry of every unit the records use from `https://fdw.fews.net/api/feature.geojson?country_code=<CC>&unit_type=<type>`, then `/api/feature/<id>.geojson` for the rest. tools/build_data.py refuses any record whose `data_usage_policy` is not Public, any unknown field, scenario, scale, status or unit type, and any value outside 0 to 5; joins each record to its unit geometry on `geographic_unit`; adds `year`, `scenario_group`, `phase`, `phase_name` and four unit columns; and writes GeoParquet 1.1 (zstd, bbox covering) per year, sorted by country, unit, period and scenario. The PMTiles (tippecanoe, zoom 0 to 10) hold the newest analysis per country and scenario. The monthly sync asks FDW for records modified since the last sync (`modified_after`) and rebuilds when any exist. Last data change: 2026-12-25T05:30:00Z.
