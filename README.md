# FEWS NET acute food insecurity classifications: Portolan mirror

A [Portolan](https://www.portolan-sdi.org/) catalog of the acute food insecurity classifications that the [Famine Early Warning Systems Network (FEWS NET)](https://fews.net/) publishes through its [Data Warehouse (FDW)](https://fdw.fews.net/): every IPC-compatible phase classification of every FEWS NET unit, current situation and projections, as year-partitioned GeoParquet with unit boundaries, map tiles of the newest analysis in the IPC colours, and the regional current-situation maps from 2009 to 2022.

- Catalog: <https://data.source.coop/portolan-mirrors/fews-net-ipc/catalog.json>
- Hosting page: <https://source.coop/portolan-mirrors/fews-net-ipc>
- Data browser: <https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/catalog.json>
- Request: [portolan-data#137](https://github.com/portolan-sdi/portolan-data/issues/137)
- Contact: nissim@radiant.earth

| Collection | What a row is | Source |
|---|---|---|
| `acute-food-insecurity` | one classification of one unit, period and scenario, from 2011 | FDW [`/api/ipcphase/`](https://help.fews.net/fde/v3/fews-net-api) and [`/api/feature/`](https://fdw.fews.net/api/feature/) |
| `regional-current-situation` | one class polygon of one regional current-situation map, 2009 to 2022 | [ALL_HFIC.zip](https://shapefiles.fews.net/ALL_HFIC.zip) |

## IPC-compatible, not IPC

"IPC-compatible analysis uses key IPC protocols, but it is not necessarily built on multi-partner technical consensus" ([FEWS NET](https://fews.net/about/integrated-phase-classification)). A FEWS NET phase can differ from the official IPC classification of the same area and month. [Phase versus IPC classification](catalog/acute-food-insecurity/AGENTS.md#phase-versus-ipc-classification) lists the differences.

## Quick start

```sql
INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs;
SELECT country, geographic_unit_full_name, phase_name, projection_start
FROM read_parquet('https://data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/2026/2026.parquet')
WHERE scenario = 'CS' AND phase >= 4 AND classification_scale <> 'IPC Highest Household'
ORDER BY projection_start DESC, country
LIMIT 10;
```

More recipes, the join keys and the quirks are in [catalog/AGENTS.md](catalog/AGENTS.md) and the collection agent guides.

## License

FEWS NET permits reuse of its public data with attribution. Its [data attribution terms](https://fews.net/data-attribution) require that you credit FEWS NET, pass the same requirement on to anyone you share the data with, and not imply that FEWS NET endorses your work. Only records whose FDW `data_usage_policy` is `Public` ("may be made available for analysis by anyone", [FDW data usage policy](https://help.fews.net/fde/v3/data-usage-policies-and-permissions)) are mirrored; the build stops on any other value. Each collection's `attribution` field gives the credit line.

The code in this repository is under the license in [LICENSE](LICENSE).

## How this mirror stays current

The [Sync workflow](.github/workflows/sync.yml) runs on the 8th of each month with no person or agent involved (the 18th is a retry slot that runs only when the 8th's run did not succeed):

1. **Probe.** `tools/sync.py` asks FDW for the classifications modified after the newest `modified` time in [`tools/upstream.json`](tools/upstream.json) (one request), and sends a HEAD request for the regional archive to compare its ETag, size and date. In a quiet month the run stops here and uploads nothing.
2. **Rebuild what moved.** When FDW reports changes, the run fetches every country again (three requests at a time, with backoff and a generic User-Agent) and rebuilds the partitions. Its guards stop the run on an FDW field the schema does not describe, a record that is not `Public`, or a value outside the phase scale. Each year partition whose rows changed is archived first: the copy the bucket serves is checked against its `file:checksum` and kept as `<year>/versions/<previous sync>.parquet`, never overwritten. Unchanged partitions are not uploaded. The map tiles, the item index and the thumbnails are rebuilt when their data changed.
3. **Publish.** The archives, then the new data, then the metadata are uploaded with the portolan-mirrors org OIDC role, and a separate job commits the new metadata to `main`.

The [Docs check](.github/workflows/docs-check.yml) runs every documented query and claim check against the bucket each week, runs rashid on the published catalog, and opens an issue when either fails.

## Working on it

See [AGENTS.md](AGENTS.md) for the generators, the rebuild commands and the publish path, and [docs/conformance.md](docs/conformance.md) for the validator gate.
