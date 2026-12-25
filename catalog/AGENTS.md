# Agent guide: FEWS NET acute food insecurity classifications

The published root is <https://data.source.coop/portolan-mirrors/fews-net-ipc/catalog.json>. Every claim here is quoted from FEWS NET or measured with the query beside it. Row counts and time extents live in each collection.json.

## What this catalog holds

| Collection | Grain | Period | Read first |
|---|---|---|---|
| `acute-food-insecurity` | one classification of one FEWS NET unit, period and scenario | from January 2011, refreshed monthly | [agent guide](acute-food-insecurity/AGENTS.md) |
| `regional-current-situation` | one class polygon of one regional current-situation map | from July 2009, frozen since FEWS NET last updated the archive | [agent guide](regional-current-situation/AGENTS.md) |

The phases are IPC-compatible, not IPC classifications. Read [Phase versus IPC classification](acute-food-insecurity/AGENTS.md#phase-versus-ipc-classification) before you compare them with IPC results.

## How to read it

Both collections are GeoParquet 1.1 over HTTPS, OGC:CRS84, with a `bbox` covering column. `acute-food-insecurity` is one file per year (`<year>/<year>.parquet`) and an item index, `items.parquet`, that lists them; `regional-current-situation` is one file. Map tiles (PMTiles) cover the newest analysis per country and the regional maps.

```sql
INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs;
SELECT id, "table:row_count" AS row_count
FROM read_parquet('https://data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/items.parquet')
ORDER BY id;
```

## Join keys

The two collections share no key: the regional maps have no unit or country. Inside `acute-food-insecurity`, `geographic_unit` and `id` join back to the FEWS NET Data Warehouse API; see its agent guide.

## Licence

FEWS NET's [terms](https://fews.net/data-attribution) require attribution "in the manner indicated in the metadata" (`attribution` in each collection.json), the same requirement in anything you pass on, and no implied endorsement by FEWS NET.
