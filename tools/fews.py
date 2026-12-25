"""Constants, schemas, phase scale and styles for the FEWS NET mirror.

Every column meaning here is quoted from, or cited to, a FEWS NET page:

- FDW OpenAPI schema, https://fdw.fews.net/api/schema/swagger-ui/ (field
  titles and the code lists of ``classification_scale``, ``status`` and
  ``collection_status``);
- "What is the IPC?", https://fews.net/about/integrated-phase-classification
  (phase names and descriptions, area-level rule, IPC-compatible analysis,
  the "!" assistance protocol);
- "How We Make Projections", https://fews.net/about/projections (scenarios,
  reporting cycle);
- "Data Usage Policies and Permissions",
  https://help.fews.net/fde/v3/data-usage-policies-and-permissions;
- the Readme.pdf inside https://shapefiles.fews.net/ALL_HFIC.zip (the
  regional shapefiles, the CS and HA0 columns and the FNFIS scale).

Where FEWS NET defines nothing, the description says so.
"""

from __future__ import annotations

SLUG = "fews-net-ipc"
REPO = "https://github.com/portolan-mirrors/fews-net-ipc"
PUBLIC = "https://data.source.coop/portolan-mirrors/fews-net-ipc"
HOSTING = "https://source.coop/portolan-mirrors/fews-net-ipc"
BROWSER = "https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/fews-net-ipc"
CONTACT = "nissim@radiant.earth"
USER_AGENT = "portolan-mirror/1.0 (+https://github.com/portolan-mirrors/fews-net-ipc)"

API = "https://fdw.fews.net/api"
API_DOCS = "https://fdw.fews.net/api/schema/swagger-ui/"
API_HELP = "https://help.fews.net/fde/v3/fews-net-api"
DATA_PAGE = "https://fews.net/data/acute-food-insecurity"
IPC_PAGE = "https://fews.net/about/integrated-phase-classification"
PROJECTIONS_PAGE = "https://fews.net/about/projections"
USAGE_POLICY_PAGE = "https://help.fews.net/fde/v3/data-usage-policies-and-permissions"
ATTRIBUTION_PAGE = "https://fews.net/data-attribution"
ATTRIBUTION_POLICY = "https://help.fews.net/fdp/data-and-information-use-and-attribution-policy"
IPC_MANUAL = "https://www.ipcinfo.org/ipcinfo-website/resources/ipc-manual/en/"
FEWS_HOME = "https://fews.net/"
ARCHIVE_ZIP = "https://shapefiles.fews.net/ALL_HFIC.zip"
HDX_EXAMPLE = "https://data.humdata.org/dataset/sudan-acute-food-insecurity-classification"

LICENSE_TITLE = "FEWS NET data and information use and attribution policy (attribution required)"
# Only FDW records carry a data usage policy; the regional shapefiles do not.
FDW_PUBLIC_NOTE = ("Every FDW record mirrored here carries the Public data usage policy "
                   "(\"may be made available for analysis by anyone\").")
ATTRIBUTION = "Famine Early Warning Systems Network (FEWS NET), https://fews.net/"
CITATION = (
    "Famine Early Warning Systems Network (FEWS NET). Acute food insecurity classification "
    "data. FEWS NET Data Warehouse API, https://fdw.fews.net/api/ipcphase/. Terms of use: "
    "https://fews.net/data-attribution"
)

# The IPC Acute Food Insecurity phases at area level, names and colours.
# Names: FEWS NET "What is the IPC?" (area-level names: Phase 1 is
# "Minimal", Phase 5 is "Famine"). Colours: the five legend colours of
# FEWS NET's own published map "East Africa_202202_CS*.png" in ALL_HFIC.zip,
# measured as exact pixel values (each covers 400 to 136,000 pixels there).
PHASES = {
    1: ("Minimal", "#CDFACD"),
    2: ("Stressed", "#FAE61E"),
    3: ("Crisis", "#E67800"),
    4: ("Emergency", "#C80000"),
    5: ("Famine", "#640000"),
}
NO_PHASE = "#d9d9d9"

# The FEWS NET Food Insecurity Severity Scale (FNFIS) used before March 2011
# (Readme.pdf in ALL_HFIC.zip). Names: the class labels of FEWSNET_Legend.lyr
# in the same archive ("Standard color scheme for the FNFIS scale").
FNFIS_NAMES = {
    1: "No Acute Food Insecurity",
    2: "Moderately Food Insecure",
    3: "Highly Food Insecure",
    4: "Extremely Food Insecure",
    5: "Famine",
}

SCENARIOS = {
    # code: (FDW scenario_name, scenario_group, meaning)
    "CS": ("Current Situation", "current",
           "the current situation at the time of the analysis"),
    "ML1": ("Near Term Projection ", "projection",
            "the most likely outcome in the first part of the eight-month projection"),
    "ML2": ("Medium Term Projection ", "projection",
            "the most likely outcome in the second part of the eight-month projection"),
    "ML": ("Most Likely", "projection",
           "the national highest-household projection of a Food Assistance Outlook Brief"),
}

CLASSIFICATION_SCALES = {
    # FDW OpenAPI code list (classification_scale); the counts are in the data.
    "IPC 2.0", "IPC 3.0", "IPC 3.1", "IPC 3.1-aligned", "IPC Highest Household", "FNFIS", "CH",
}
STATUSES = {"Collected", "Not Collected", "Not Available", "Missing Historic Data",
            "Not Projected"}
# Meanings from the unit type name FDW gives each unit in /api/feature/
# (property unit_type) and its unit set name (geographicunitsetversion_name).
UNIT_TYPES = {
    "fsc_admin_lhz": "Food security classification unit: an administrative area split by "
                     "livelihood zone (FDW 'FSC Combined Admin/Livelihood Zone')",
    "fsc_admin": "Food security classification unit on administrative boundaries "
                 "(FDW 'FSC Admin Zone')",
    "fsc_lhz": "Food security classification unit on livelihood zones (FDW 'FSC Livelihood Zone')",
    "fsc_rm_admin": "Unit of a remotely monitored country, on administrative boundaries "
                    "(FDW 'FSC Remote Monitoring Admin Zone')",
    "fsc_urban": "Urban area classified on its own (FDW 'FSC Urban Area')",
    "idp_camp": "Camp or settlement of displaced people, refugees included, as a point (FDW 'IDP "
                "camp', unit sets 'Settlements of Displaced Populations')",
    "national_park": "National park or reserve classified on its own (FDW 'National Park/Reserve')",
    "admin0": "A whole country (FDW 'Admin 0'); only the national highest-household "
              "classifications use it",
}

# The API fields, in the order the GeoParquet keeps them, with DuckDB types
# and descriptions. A field the API returns that is not listed here stops the
# build (tools/build_data.py), so a new field gets a description first.
API_COLUMNS = [
    ("id", "BIGINT", "FDW id of the data point. Unique in the table; the key for joins back "
                     "to the API (`/api/ipcphase/<id>/`)."),
    ("country_code", "VARCHAR", "ISO 3166-1 alpha-2 code of the country (FDW: 'Country ISO "
                                "3166-1 alpha-2 Code')."),
    ("country", "VARCHAR", "Country name as FDW gives it."),
    ("fewsnet_region", "VARCHAR", "FEWS NET region of the country (East Africa, West Africa, "
                                  "Southern Africa, Asia, Middle East and Europe, Latin America "
                                  "and Caribbean)."),
    ("geographic_group", "VARCHAR", "UN M49-style geographic group FDW assigns to the country "
                                    "(for example 'Eastern Africa'). Null for one country."),
    ("scenario", "VARCHAR", "FDW scenario code: `CS` current situation, `ML1` near-term "
                            "projection, `ML2` medium-term projection, `ML` most likely (the "
                            "national highest-household rows of a Food Assistance Outlook "
                            "Brief). See `scenario_group`."),
    ("scenario_name", "VARCHAR", "FDW's name of the scenario, unchanged. The two projection "
                                 "names end in a space ('Near Term Projection ')."),
    ("projection_start", "DATE", "First day of the period the classification describes. For "
                                 "`CS` the analysis month; for projections the first month of "
                                 "the projection. The year partition is the year of this date."),
    ("projection_end", "DATE", "Last day of the period the classification describes."),
    ("reporting_date", "DATE", "Month of the FEWS NET report that published the "
                               "classification (Food Security Outlook, Outlook Update or Key "
                               "Message Update; see `source_document`)."),
    ("value", "DOUBLE", "The value of the data point (FDW: 'The value of the data point during "
                        "the reporting period'): the phase number 1 to 5 as FDW stores it. 0 "
                        "on a few rows and null where `status` is not `Collected`. `phase` is "
                        "the same number as an integer."),
    ("description", "VARCHAR", "FDW's label of the value, unchanged: the phase name, sometimes "
                               "with a qualifier ('Emergency (outcomes may be worse)', 'Famine "
                               "with reasonable evidence', 'Famine Likely'). `phase_name` is the "
                               "plain IPC name."),
    ("is_allowing_for_assistance", "BOOLEAN",
     "FDW's assistance flag; the data series names read 'Allowing for assistance' (true) or "
     "'Not allowing for assistance' (false). FDW does not define it; see the agent guide. Null "
     "on some 2011 to 2013 rows."),
    ("classification_scale", "VARCHAR",
     "Scale of the classification (FDW code list: IPC 2.0, IPC 3.0, IPC 3.1, IPC 3.1-aligned, "
     "IPC Highest Household, FNFIS, CH). `IPC Highest Household` rows classify a whole "
     "country by its worst-off households, not an area."),
    ("status", "VARCHAR", "FDW collection status of the data point: `Collected`, `Not "
                          "Projected`, `Not Available` or `Missing Historic Data` (FDW code "
                          "list). `value` is null unless `Collected`."),
    ("unit_type", "VARCHAR", "Type of the geographic unit (`fsc_admin_lhz`, `fsc_admin`, "
                             "`fsc_lhz`, `fsc_rm_admin`, `fsc_urban`, `idp_camp`, "
                             "`national_park`, `admin0`); see the README."),
    ("geographic_unit", "BIGINT", "FDW id of the geographic unit. The join key to the "
                                  "geometry (`/api/feature/<id>.geojson`)."),
    ("fnid", "VARCHAR", "FEWS NET id of the geographic unit (FDW: 'Geographic unit code'), "
                        "for example `TD2022C3070105`. One per `geographic_unit`."),
    ("geographic_unit_name", "VARCHAR", "Name of the geographic unit, often a livelihood zone "
                                        "name."),
    ("geographic_unit_full_name", "VARCHAR", "Name of the unit with its administrative "
                                             "parents, comma-separated."),
    ("source_organization", "VARCHAR", "Organization the data come from: always FEWS NET, "
                                       "sometimes with the country ('FEWS NET, Sudan')."),
    ("source_document", "VARCHAR", "FDW source document: the FEWS NET report series, for "
                                   "example 'Food Security Outlook, Chad'."),
    ("document_type", "VARCHAR", "FDW document type; 'Acute Food Insecurity Classification' "
                                 "on every row."),
    ("data_usage_policy", "VARCHAR", "FDW data usage policy. 'Public' on every row: 'The "
                                     "source data may be made available for analysis by "
                                     "anyone' (FEWS NET data usage policies). The build "
                                     "refuses any other value."),
    ("preference_rating", "BIGINT", "FDW preference rating of the data series (observed: 90 "
                                    "`CS`, 85 `ML1`, 80 `ML2`, 10 `ML`). FDW does not define "
                                    "it."),
    ("dataseries", "BIGINT", "FDW id of the data series: one unit, scale, scenario and "
                             "assistance flag over time."),
    ("dataseries_name", "VARCHAR", "FDW name of the data series: unit (with the dates of its "
                                   "boundary version), scale, scenario and assistance flag."),
    ("datacollection", "BIGINT", "FDW id of the data collection (one report's set of "
                                 "classifications)."),
    ("datacollectionperiod", "BIGINT", "FDW id of the data collection period."),
    ("datasourcedocument", "BIGINT", "FDW id of `source_document`."),
    ("datasourceorganization", "BIGINT", "FDW id of `source_organization`."),
    ("collection_schedule", "VARCHAR", "FDW collection schedule; 'Ad Hoc' on every row."),
    ("collection_status", "VARCHAR", "FDW status of the data collection (code list: Draft, "
                                     "Submitted, Under Review, Published, Updating). "
                                     "'Published' on every row."),
    ("collection_status_changed", "TIMESTAMP", "When `collection_status` last changed (UTC as "
                                               "FDW gives it, no zone)."),
    ("created", "TIMESTAMP", "When FDW created the data point."),
    ("modified", "TIMESTAMP", "When FDW last modified the data point. The sync's change "
                              "signal (`modified_after`)."),
    ("status_changed", "TIMESTAMP", "When `status` last changed."),
    ("specialization_type", "VARCHAR", "FDW internal type of the data point ('/IPCPhase/')."),
    ("dataseries_specialization_type", "VARCHAR", "FDW internal type of the data series "
                                                  "('/IPCClassification/')."),
    ("pct_phase3", "DOUBLE", "FDW field; null on every row mirrored so far. FDW does not "
                             "define it."),
    ("pct_phase4", "DOUBLE", "FDW field; null on every row mirrored so far."),
    ("pct_phase5", "DOUBLE", "FDW field; null on every row mirrored so far."),
]

# Columns this mirror adds, with where they come from.
DERIVED_COLUMNS = [
    ("year", "INTEGER", "Year of `projection_start`; the partition key. A medium-term "
                        "projection published in November lands in the next year's "
                        "partition."),
    ("scenario_group", "VARCHAR", "`current` for `CS`, `projection` for `ML1`, `ML2` and "
                                  "`ML`. Added by this mirror."),
    ("phase", "INTEGER", "IPC-compatible phase 1 to 5 (`value` as an integer). Null when "
                         "`value` is null or 0. 1 Minimal, 2 Stressed, 3 Crisis, 4 Emergency, "
                         "5 Famine. Added by this mirror."),
    ("phase_name", "VARCHAR", "Area-level IPC name of `phase` (FEWS NET 'What is the IPC?'): "
                              "Minimal, Stressed, Crisis, Emergency, Famine. Added by this "
                              "mirror."),
    ("unit_layer_name", "VARCHAR", "FDW boundary layer the unit's geometry comes from, for "
                                   "example `TD_Admin2_LHZ_2022_1`. From `/api/feature/`."),
    ("unit_set_version", "VARCHAR", "FDW name of the boundary set version of the unit. From "
                                    "`/api/feature/`."),
    ("unit_start_date", "DATE", "First day the unit's boundary is valid. From "
                                "`/api/feature/`."),
    ("unit_end_date", "DATE", "Last day the unit's boundary is valid; null while current. "
                              "From `/api/feature/`."),
]

# Where each output column sits. The derived columns come right after the
# fields they explain.
OUTPUT_ORDER = [
    "id", "country_code", "country", "fewsnet_region", "geographic_group",
    "year", "scenario", "scenario_name", "scenario_group",
    "projection_start", "projection_end", "reporting_date",
    "phase", "phase_name", "value", "description", "is_allowing_for_assistance",
    "classification_scale", "status",
    "unit_type", "geographic_unit", "fnid", "geographic_unit_name", "geographic_unit_full_name",
    "unit_layer_name", "unit_set_version", "unit_start_date", "unit_end_date",
    "source_organization", "source_document", "document_type", "data_usage_policy",
    "preference_rating", "dataseries", "dataseries_name", "datacollection",
    "datacollectionperiod", "datasourcedocument", "datasourceorganization",
    "collection_schedule", "collection_status", "collection_status_changed",
    "created", "modified", "status_changed", "specialization_type",
    "dataseries_specialization_type", "pct_phase3", "pct_phase4", "pct_phase5",
]

GEOMETRY_DESCRIPTION = (
    "Geometry of the geographic unit from FDW `/api/feature/<geographic_unit>.geojson`, WKB, "
    "OGC:CRS84 (longitude, latitude; FDW serves EPSG:4326). Polygons and multipolygons for "
    "classification units, points for camps, and for `admin0` the country outline (a few are "
    "lines). Null for the units whose feature FDW does not serve (see the agent guide).")

# The regional archive (ALL_HFIC.zip).
REGIONS = {
    # file prefix: region name as the archive's folder names it
    "EA": "East Africa",
    "WA": "West Africa",
    "SA": "Southern Africa",
    "CA": "Central Asia",
    "LAC": "Central America and the Caribbean",
    "CAaC": "Central America and the Caribbean",
}
REGIONAL_COLUMNS = [
    ("region_code", "VARCHAR", "Region prefix of the shapefile name (EA, WA, SA, CA, LAC, "
                               "CAaC; Readme.pdf: 'XX refers to the region')."),
    ("region", "VARCHAR", "Region folder of the archive the shapefile sits in."),
    ("period", "DATE", "First day of the month in the shapefile name (Readme.pdf: 'YYYY "
                       "refers to the four-digit year', 'ZZ refers to the month')."),
    ("year", "INTEGER", "Year of `period`."),
    ("scale", "VARCHAR", "`FNFIS` for periods before March 2011, `IPC` from March 2011 "
                         "(Readme.pdf: 'Data from before March 2011 uses FEWS NET Food "
                         "Insecurity Severity Scale (FNFIS), a scale similar to the IPC, but "
                         "with differing classification criteria'). Added by this mirror."),
    ("cs", "INTEGER", "The `CS` column: 'the phase classification for the month' "
                      "(Readme.pdf). 1 to 5; other values are kept and listed in the README."),
    ("phase", "INTEGER", "`cs` when it is 1 to 5, else null. Added by this mirror."),
    ("phase_name", "VARCHAR", "Name of `phase` on the scale of the row: the IPC area-level "
                              "names (Minimal, Stressed, Crisis, Emergency, Famine) for `IPC`, "
                              "the FNFIS names of FEWSNET_Legend.lyr (No Acute Food Insecurity, "
                              "Moderately, Highly, Extremely Food Insecure, Famine) for "
                              "`FNFIS`. Added by this mirror."),
    ("ha0", "INTEGER", "The `HA0` column: 'If HA0 = 1, then the phase classification would "
                       "likely be at least one phase worse without current or programmed "
                       "humanitarian assistance' (Readme.pdf). Null where the shapefile has no "
                       "HA0 (before March 2011 and some later files)."),
    ("idp", "BOOLEAN", "True for the shapefiles named `*_CS_IDP`, which hold points. Readme.pdf "
                       "does not describe them; the name suggests camps of internally displaced "
                       "people, as in FDW's `idp_camp` units."),
    ("source_file", "VARCHAR", "Path of the shapefile inside ALL_HFIC.zip."),
]
