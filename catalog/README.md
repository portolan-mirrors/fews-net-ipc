# FEWS NET acute food insecurity classifications

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/catalog.json) · [Source repository](https://github.com/portolan-mirrors/fews-net-ipc) · [Report a problem](https://github.com/portolan-mirrors/fews-net-ipc/issues) · [Hosting repository](https://source.coop/portolan-mirrors/fews-net-ipc)

A Portolan mirror of the acute food insecurity classifications of the [Famine Early Warning Systems Network (FEWS NET)](https://fews.net/). FEWS NET classifies the current and projected severity of acute food insecurity in the countries it monitors on the IPC Acute Food Insecurity scale, from Phase 1 (Minimal) to Phase 5 (Famine). FEWS NET's projections are meant to help "decision-makers anticipate, plan for, and respond to humanitarian crises" ([How We Make Projections](https://fews.net/about/projections)). Here the classifications are one GeoParquet per year, joined to FEWS NET's unit boundaries, with map tiles of the newest analysis in the IPC colours, refreshed monthly.

FEWS NET's analysis is IPC-compatible: "IPC-compatible analysis uses key IPC protocols, but it is not necessarily built on multi-partner technical consensus" ([FEWS NET](https://fews.net/about/integrated-phase-classification)). It is not the official IPC classification; the [collection agent guide](acute-food-insecurity/AGENTS.md#phase-versus-ipc-classification) explains the differences.

| Collection | Id | Rows | Span |
|---|---|---|---|
| [FEWS NET acute food insecurity classifications by unit, 2011 to present](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/acute-food-insecurity/collection.json) ([README](acute-food-insecurity/README.md)) | `acute-food-insecurity` | 1,361,193 | 2011-01 to 2027-05 |
| [FEWS NET regional current-situation maps, July 2009 to October 2022](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc/regional-current-situation/collection.json) ([README](regional-current-situation/README.md)) | `regional-current-situation` | 6,106 | 2009-07 to 2022-10 |

Row counts are `table:row_count` in each collection.json, regenerated at every sync. Start with the [agent guide](AGENTS.md).

## License

FEWS NET data and information use and attribution policy (attribution required). Attribute the data to FEWS NET and link to [fews.net](https://fews.net/); pass the same attribution requirement on to anyone you share the data with; do not imply that FEWS NET endorses your use. The full terms are on FEWS NET's [data attribution page](https://fews.net/data-attribution).

## How this mirror stays current

A [scheduled workflow](https://github.com/portolan-mirrors/fews-net-ipc/blob/main/.github/workflows/sync.yml) asks the FEWS NET Data Warehouse each month whether any record changed since the last sync. When one did, it pulls every record again, rebuilds and uploads only the year partitions whose rows changed (keeping each replaced partition as an archive), rebuilds the map tiles, and republishes the metadata. See the [repository README](https://github.com/portolan-mirrors/fews-net-ipc#how-this-mirror-stays-current).
