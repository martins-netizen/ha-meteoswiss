# MeteoSwiss 8.4.2

An existing circular wind direction series can continue when a deleted entity
registry entry claims only the arithmetic archive ID and ownership of the
active wind sensor is clear. Recorder retains both histories. The sensor may
omit `arithmetic_statistics_archive` while archive ownership is uncertain.
A conflict at the active sensor ID blocks preparation.
[Issue #162](https://github.com/martins-netizen/ha-meteoswiss/issues/162) · [PR #165](https://github.com/martins-netizen/ha-meteoswiss/pull/165)

## Update an existing installation

Use Home Assistant Core **2026.11.0** or newer. When 8.4.2 appears in the
[release catalogue](https://github.com/martins-netizen/ha-meteoswiss/releases),
select the **MeteoSwiss** update for **martins-netizen/ha-meteoswiss** under
**Settings → Updates**. Complete the restart and keep the existing integration
entry, station and options.
[Marketplace update documentation](https://www.home-assistant.io/integrations/marketplace/#keeping-installations-up-to-date)

## Check wind direction statistics

If you previously saw a wind statistics repair, check the existing wind
direction sensor under **Developer tools → States**. For an archive-only
conflict, expect `wind_statistics_status: ready` and
`state_class: measurement_angle`. After fresh wind readings and a Recorder
interval, check that circular statistics advance on the same sensor ID
and that the arithmetic archive history is available in **Developer tools →
Statistics**.

If the status is `blocked`, keep both Recorder histories and report your
Home Assistant Core version, MeteoSwiss version and status.
[Issue #162](https://github.com/martins-netizen/ha-meteoswiss/issues/162)
