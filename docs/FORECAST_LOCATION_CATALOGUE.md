# Official forecast-location catalogue foundation

To find a place for tomorrow’s hike, follow [the selection guide](FORECAST_LOCATION_SETUP.md).
This page explains how the catalogue identifies points, handles ambiguous
names and checks selections. See [release evidence](RELEASE_READINESS.md)
for the historical checks.

## What this package supplies

The official MeteoSwiss catalogue identifies each point by **type and ID
together**. If your search returns a station and a point of interest with
the same name, check the category and elevation before choosing the one on
your route. The selection changes only forecast-based values, including the
optional solar estimate. It leaves your weather station, warning postcode and
pollen station unchanged.

| Type | Category | What to check |
|---|---|---|
| 1 | Station | Choosing it for a forecast does not select a station for live readings. |
| 2 | Postal code | The provider assigns the location. It can differ from your address. |
| 3 | Point of interest (POI) | Check the height and coordinates. The category alone cannot tell you whether the point is a summit, pass or hut. |

The listed elevation describes the catalogue point. Model grid elevation and
the forecast calculation are separate matters.

The pure forecast_locations.py module supplies immutable ForecastPoint,
ForecastCatalogue, ForecastLocation and ForecastSearchResult records.
A deliberate catalogue selection includes the point, fixed provider/source URL,
raw-byte SHA-256 and UTC retrieval time. The hash is a content version, not a
digital signature or provider issuance time. The [saved-location package](SAVED_FORECAST_LOCATION.md) now defines its offline
versioned entry representation, ICON altitude handling and matching cache keys.

## Parsing and atomic acceptance

The source is the fixed public
[MeteoSwiss point CSV](https://data.geo.admin.ch/ch.meteoschweiz.ogd-local-forecasting/ogd-local-forecasting_meta_point.csv).
Use its documented **Latin1/semicolon** format and fourteen named columns.
Reordered columns are accepted; missing/duplicate/extra headers or uneven rows
are rejected. Validate types, required identity/name, station/postal-code roles,
four ASCII postcode digits, finite coordinates/heights and WGS84 bounds.
Missing altitude remains unknown; real zero/negative altitude is retained.
Validate the named LV95 values without claiming an independent CRS transformation.

Collapse duplicate type/ID pairs only when all fourteen original field values
match. A conflict in even an unused language label rejects the whole snapshot.
Unknown point types, malformed CSV, control characters, non-finite coordinates
or an all-empty catalogue also fail atomically. Invalid fields and payloads do
not appear in formatted exception chains. Opaque IDs retain leading zeroes;
neither the postcode nor an App ID is inferred from a point ID.

## Explicit local search

Search runs over the downloaded catalogue and sends no search term to a server.
Names match across case, accents, punctuation and German ae/oe/ue spellings.
Public station abbreviations and postcode/name combinations are supported too.
A numeric query must be a four-digit postcode; it does not match an internal
catalogue ID. Exact names precede prefixes and other token matches, with a
deterministic type/ID tie-break. Ambiguity remains visible.

Enter 2–128 characters. The dialog asks for a narrower search if more than
20 points match. The underlying function accepts a result limit from 1 to 50.
Even a single match requires an explicit choice.

In an async test, pass a synthetic catalogue, a query and the point identity
the test selected. The caller can reuse a catalogue obtained through
`MeteoSwissForecastCatalogueClient.async_get_catalogue()`. Home Assistant
runs the catalogue-wide search off the event loop.

```python
from asyncio import to_thread

from .forecast_locations import ForecastCatalogue, ForecastPointType, search_forecast_locations


async def catalogue_example(
    catalogue: ForecastCatalogue,
    query: str,
    point_type: ForecastPointType,
    point_id: str,
):
    matches = await to_thread(search_forecast_locations, catalogue, query)
    if matches.truncated:
        raise ValueError("Narrow the search before selecting a point")
    if not any(point.identity == (point_type, point_id) for point in matches.points):
        raise ValueError("Choose a point from the search results")
    return catalogue.select(point_type, point_id)
```

The example reads one snapshot. It does not save a selection in Home Assistant.
If a point disappears, ask for a new selection. Never substitute the first
result or a neighbouring location.

### Multilingual postal search names

Two towns can share a postcode. If you see several results, add the town name
and check the category. A name entered in another language can find the same
postal point. The saved result keeps the name used in the MeteoSwiss catalogue.

Aliases apply only to postal points whose ID and full name both match the
checked table. Stations and POIs keep their catalogue names.

**Historical alias inventory, 22 November 2026.** The table covers 184 postal
forecast points in 94 settlements with 120 distinct additional spellings.
It includes German, French, Italian and Romansh names recorded by swisstopo.
Some settlements have a name in only one language. An alternative name can
have customary or informal status.

The offline generator accepts a postal point only when all three sources agree:

1. The point has MeteoSwiss type 2. Its ID equals the register's four-digit
   postcode followed by its two-digit additional number. Exactly one active
   ZIP area has that key and contains the MeteoSwiss LV95 coordinates.
2. The ZIP area's locality foreign key identifies an active official locality
   with the exact catalogue name. Its polygon contains exactly one swissNAMES3D
   settlement centre (`TLM_SIEDLUNGSNAME_ZENTRUM`, `Ort`) with that primary name.
3. Additional names must share that centre's `NAMENGRUPPE_UUID` and be marked as
   endonyms or exonyms in one of the four national languages. Unmatched and
   ambiguous records are skipped. This procedure never selects a nearby centre.

| OGD input used on 22 November 2026 | SHA-256 of the downloaded file |
|---|---|
| [MeteoSwiss forecast points](https://data.geo.admin.ch/ch.meteoschweiz.ogd-local-forecasting/ogd-local-forecasting_meta_point.csv) | `3dd6b9fbdc0b24df507153ef75fc09eef9f230d6d0c20de9a91418c27fe7e069` |
| [swissNAMES3D, 29 April 2026, LV95 CSV](https://data.geo.admin.ch/ch.swisstopo.swissnames3d/swissnames3d_2026/swissnames3d_2026_2056.csv.zip) | `e488e19f10a392e75aec35f7dc0a915dde1fe859b16e86eb36756854424f96dd` |
| [Official index of localities, 1 November 2026, LV95 FileGDB](https://data.geo.admin.ch/ch.swisstopo-vd.ortschaftenverzeichnis_plz/ortschaftenverzeichnis_plz/ortschaftenverzeichnis_plz_2056.gdb.zip) | `a593bcc2b21a439f70d74e5eae136ae502fb1a47a73daf2a4f4d125f6e0bb77e` |

To update, download the three files, record their dates and hashes, and review
the resulting diff. The contributor script uses GDAL's Python bindings with
OpenFileGDB and GEOS. Home Assistant uses the checked-in table offline.

```sh
python3 scripts/generate_forecast_location_aliases.py \
  ogd-local-forecasting_meta_point.csv swissnames3d_2026_2056.csv.zip \
  ortschaftenverzeichnis_plz_2056.gdb.zip > postal_aliases.py
diff -u custom_components/meteoswiss/forecast_location_aliases.py postal_aliases.py
```

**Data attribution.** Source: MeteoSwiss. Settlement names and boundaries:
Federal Office of Topography swisstopo. The derived data retain the providers'
attribution requirements. See the [MeteoSwiss OGD terms](https://opendatadocs.meteoswiss.ch/#terms-of-use)
and [swisstopo OGD terms](https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices).

## Fetch, cache and failure boundary

forecast_location_client.py borrows its caller's verified session. It owns no
HA object, poller or session closure. The shared HTTP helper enforces the fixed
HTTPS destination, refuses redirects and bounds both wire and decoded bodies
to **2 MiB**. Download/retry has a **30-second total deadline**, at most three
transient attempts and the existing Retry-After policy. Malformed payloads are
not retried. CSV parsing runs off the event loop; cancellation propagates from
download or parsing without committing a snapshot or imposing a failure pause.

A client-instance lock coalesces simultaneous loads. Its successful snapshot
has an original **24-hour monotonic TTL**; reads do not extend expiry. Failed
refreshes impose a **300-second retry pause** and raise a private unavailable
error. They preserve the previous immutable snapshot without returning it as
fresh success. The explicit last_good_snapshot property retains original
hash/retrieval time and may be stale. It is a future recovery aid, not a reason
to replace an already confirmed location or make old forecasts appear current.
This source client supplies no global factory or disk cache. Confirmed
selection persistence is owned by the separate saved-location contract.

## Evidence and remaining acceptance

**Historical provider check, 23 October 2026.** At 17:35:21 UTC a read-only
probe fetched the 828864-byte catalogue and parsed **5816 distinct points**
plus four identical duplicate rows. The points comprised 1114 stations,
4071 postal codes and 631 POIs. The SHA-256 matched the independent
21 October snapshot. Searches distinguished stations from postal points
and POIs with the same name and found both a pass and a hut. A second call
reused the original snapshot. The caller retained session ownership.
The [dated source and client evidence](evidence/forecast_location_catalogue_2026-10-23.json)
retains the original public catalogue records supplied by MeteoSwiss.

The eight-row public fixture stores the exact decoded source fields as UTF-8
for GitHub review; transport tests re-encode it as Latin1. It includes one real
identical station duplicate. Focused tests cover identities, provenance,
schema/roles/coordinates, duplicate conflicts, missing heights, search ambiguity,
limits/ranking, original TTL, coalescing, failure pause/recovery, retained old
metadata, privacy, cancellation, total timeout and the actual shared HTTP path.

These checks cover catalogue mechanics. The
[saved-location contract](SAVED_FORECAST_LOCATION.md) describes offline
routing and elevation. The [setup guide](FORECAST_LOCATION_SETUP.md)
explains how to select a point. Catalogue tests alone cannot establish the
accuracy of an ICON forecast or the coverage of App v3 warnings.
