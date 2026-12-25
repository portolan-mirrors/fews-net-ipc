# FEWS NET regional current-situation maps, July 2009 to October 2022

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/regional-current-situation/collection.json) · [Source repository](https://github.com/portolan-mirrors/fews-net-ipc) · [Report a problem](https://github.com/portolan-mirrors/fews-net-ipc/issues) · [Hosting repository](https://source.coop/portolan-mirrors/fews-net-ipc)

FEWS NET's historical regional current-situation maps, from [ALL_HFIC.zip](https://shapefiles.fews.net/ALL_HFIC.zip) on the [acute food insecurity data page](https://fews.net/data/acute-food-insecurity): 48 map periods from 2009-07 to 2022-10, as polygons of equal phase with no unit or country. The FDW API behind the [unit-level collection](../acute-food-insecurity/README.md) starts in January 2011, so this archive is the one here for July 2009 to December 2010. Before March 2011 the phases are on FEWS NET's own Food Insecurity Severity Scale (FNFIS), not the IPC. Read the [agent guide](AGENTS.md) first.

## What the data describes

[Readme.pdf in the archive](https://shapefiles.fews.net/ALL_HFIC.zip): "This folder contains historical FEWS NET current situation (CS) (non-projection) shapefiles. The content is divided into regional folders which each contain data dating back to July 2009." Each shapefile is one region and one month; its polygons merge all areas of one phase, so a row is a class of a regional map, not a unit. There are no projections, no countries and no unit ids: use the [unit-level collection](../acute-food-insecurity/README.md) from 2011 on.

- "Data from before March 2011 uses FEWS NET Food Insecurity Severity Scale (FNFIS), a scale similar to the IPC, but with differing classification criteria" (Readme.pdf). `scale` marks the two; `phase_name` uses the FNFIS names before March 2011.
- "If HA0 = 1, then the phase classification would likely be at least one phase worse without current or programmed humanitarian assistance" (Readme.pdf).
- The archive's HTTP Last-Modified date is Fri, 30 Jun 2023 11:49:03 GMT; its last period is 2022-10.

Rows by region: East Africa (2,990); Southern Africa (1,275); West Africa (1,067); Central America and the Caribbean (679); Central Asia (95). Periods: 48, from 2009-07-01 to 2022-10-01; `table:row_count` in [collection.json](collection.json) is the row count.

## Quick start

The worst class each region's map showed in each period, reading no geometry (the polygons are large; the [agent guide](AGENTS.md) has an area recipe):

```sql
INSTALL httpfs; LOAD httpfs;
SELECT period, scale, region, max(phase) AS worst_phase, arg_max(phase_name, phase) AS worst_class
FROM read_parquet('https://data.source.coop/portolan-mirrors/fews-net-ipc/regional-current-situation/regional-current-situation.parquet')
WHERE NOT idp AND phase IS NOT NULL
GROUP BY ALL
ORDER BY period, region;
```

## Columns

Every column is described in `table:columns` of [collection.json](collection.json).

- `cs` values: 1 (2,329); 2 (2,166); 3 (1,071); 99 (250); 4 (195); 88 (91); 5 (3); 0 (1). Readme.pdf documents only the phases; the archive's layer files also list "Others", "No Data" and "Parks and reserves" classes without saying which code is which, so `phase` is null for 0, 88 and 99.
- `ha0` values: 0 (5,479); 1 (395); null (191); 99 (34); 2 (6); 88 (1). Only 0 and 1 are documented.

## Map styles

The tiles hold every period on top of each other; each style draws one period.

| Style | Period |
|---|---|
| July 2009, FNFIS scale (default) | 2009-07-01 |
| October 2022, IPC scale | 2022-10-01 |

FNFIS classes take the colour of the IPC phase with the same number, as FEWSNET_Legend.lyr pairs the two scales by number; the FNFIS criteria differ, so do not read the two maps as the same scale.

## Known limitations

- The archive stops at 2022-10 and is not updated; newer regional maps are not in it.
- 16 shapefiles have no .prj file; their coordinates are in degrees and are read as WGS 84.
- The polygons overlap between periods by design: filter on `period` before you compute areas or draw a map.

## License and attribution

FEWS NET data and information use and attribution policy (attribution required). The archive's shapefiles carry no data usage policy of their own. The terms are those of the [FEWS NET data attribution page](https://fews.net/data-attribution); see the [unit-level collection](../acute-food-insecurity/README.md#license-and-attribution) for the quoted terms.

Attribution: Famine Early Warning Systems Network (FEWS NET), https://fews.net/.

## Provenance

tools/fetch_archive.py downloads https://shapefiles.fews.net/ALL_HFIC.zip (HTTP Last-Modified Fri, 30 Jun 2023 11:49:03 GMT). tools/build_data.py reads each of its 237 shapefiles with GDAL, takes the region and month from the file name and the `CS` and `HA0` columns as `cs` and `ha0`, sets `scale` from the month (FNFIS before March 2011), and writes one GeoParquet 1.1 and PMTiles. 16 shapefiles have no .prj; their coordinates are checked to be degrees and kept as WGS 84. The sync re-checks the archive's ETag each month.
