# Agent guide: FEWS NET regional current-situation maps, 2009 to 2022

Every claim here is quoted from FEWS NET's Readme.pdf in [ALL_HFIC.zip](https://shapefiles.fews.net/ALL_HFIC.zip) or sits beside a claim check (an HTML comment holding a query that returns contradicting rows). Counts and extents are in [collection.json](collection.json).

## What a row is

One polygon of one regional shapefile: all the areas of one region that FEWS NET put in one class in one month. There is no unit, no country and no projection. "This folder contains historical FEWS NET current situation (CS) (non-projection) shapefiles" (Readme.pdf). Several rows can share a region, period and class, because a class can be split over several polygons.
<!-- claim check: every row is a current-situation map and has a period and a region
SELECT * FROM read_parquet('https://data.source.coop/portolan-mirrors/fews-net-ipc/regional-current-situation/regional-current-situation.parquet')
WHERE period IS NULL OR region IS NULL OR source_file NOT LIKE '%_CS%'
-->

Use this collection for July 2009 to December 2010, which the FDW API behind the [unit-level collection](../acute-food-insecurity/AGENTS.md) does not cover, and for regional overviews. From 2011 on, the unit-level collection holds the same classifications per unit, with projections.

## Scales

- `scale` is `FNFIS` before March 2011 and `IPC` after: "Data from before March 2011 uses FEWS NET Food Insecurity Severity Scale (FNFIS), a scale similar to the IPC, but with differing classification criteria" (Readme.pdf). A FNFIS phase 3 is not an IPC Phase 3 (Crisis); compare the two eras with care.
- `phase_name` uses the FNFIS class names of the archive's `FEWSNET_Legend.lyr` before March 2011 and the IPC names after.
  <!-- claim check: FNFIS names only before March 2011
  SELECT DISTINCT period, phase_name FROM read_parquet('https://data.source.coop/portolan-mirrors/fews-net-ipc/regional-current-situation/regional-current-situation.parquet')
  WHERE (period < DATE '2011-03-01') <> (scale = 'FNFIS')
  -->
- `ha0`: "If HA0 = 1, then the phase classification would likely be at least one phase worse without current or programmed humanitarian assistance" (Readme.pdf). The protocol started in March 2011, so `ha0` is null in the earlier files.
- `cs` also holds codes the Readme does not explain (0, 88, 99). The layer files list "Others", "No Data" and "Parks and reserves" classes without their codes. `phase` and `phase_name` are null for these rows: drop them or keep them as "not classified".
  <!-- claim check: phase is null exactly when cs is outside 1 to 5
  SELECT * FROM read_parquet('https://data.source.coop/portolan-mirrors/fews-net-ipc/regional-current-situation/regional-current-situation.parquet')
  WHERE (phase IS NULL) <> (cs NOT BETWEEN 1 AND 5)
  -->

## Coordinates and overlap

`geometry` is OGC:CRS84 (longitude, latitude, degrees). Some shapefiles have no .prj; their coordinates were checked to be degrees and are read as WGS 84. Every period is in the one table, so polygons of different periods overlap: always filter on `period` (and on `idp`, which marks the point files named `*_CS_IDP`) before you draw or compute areas.

## Recipes

The classes of the first map, July 2009, with their area. The map's polygons hold about 800,000 vertices, so the query reads about 10 MB and takes some seconds; the progress bar is off so that only the result prints:

```sql
INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs;
SET geometry_always_xy = true;
SET enable_progress_bar = false;
SELECT region, phase_name, count(*) AS polygons,
       round(sum(ST_Area_Spheroid(ST_MakeValid(geometry))) / 1e6) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/fews-net-ipc/regional-current-situation/regional-current-situation.parquet')
WHERE period = DATE '2009-07-01' AND NOT idp AND phase IS NOT NULL
GROUP BY ALL
ORDER BY region, min(phase);
```

The periods each region covers:

```sql
INSTALL httpfs; LOAD httpfs;
SELECT region_code, min(period) AS first, max(period) AS last, count(DISTINCT period) AS periods
FROM read_parquet('https://data.source.coop/portolan-mirrors/fews-net-ipc/regional-current-situation/regional-current-situation.parquet')
GROUP BY region_code
ORDER BY region_code;
```

## Limits

The archive is frozen: its last period and its HTTP Last-Modified date are in [collection.json](collection.json) (`extent` and `processing_notes`), and the monthly sync rebuilds this collection only if the archive's ETag, size or date changes. FEWS NET's data page describes the archive as "historical current situation data"; it holds no projections.
