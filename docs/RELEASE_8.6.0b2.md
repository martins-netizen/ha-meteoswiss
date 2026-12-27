# MeteoSwiss 8.6.0b2

If a tree shades one part of your array in the morning, you can now
describe the view from each row. The forecast follows the sun across
that horizon. A second option estimates how module temperature changes
the energy your panels produce. Both options are off by default.

## Station observations

With the default ten-minute interval, station polls now aim for minutes
09, 19, 29, 39, 49 and 59 of each hour, following the
[MeteoSwiss guidance](https://opendatadocs.meteoswiss.ch/a-data-groundbased/a1-automatic-weather-stations).
This helps avoid skipped observations when the next poll falls just
inside the previous cache lifetime. Temperature, rain, wind and other
station sensors share the download. Check the measurement time on a
station sensor. Late publications may still leave gaps. Longer saved
intervals and forecast schedules stay unchanged.

## Try the beta

Keep your existing MeteoSwiss entry. To stay on the stable channel,
continue using [8.5.0](RELEASE_8.5.0.md). This beta also includes the
[optional apparent temperature sensor](RELEASE_8.6.0b1.md#enable-the-sensor).

1. Use Home Assistant Core **2026.12.2 or newer**. Make and verify a full
   backup. Store a separate copy and your backup emergency kit safely.
   Back up an external Recorder database separately.
2. Once **8.6.0b2** is available, open **Settings → Marketplace** and
   find the existing **MeteoSwiss** integration. Choose **Install another
   version** from its menu and select **8.6.0b2**.
3. Restart Home Assistant. Check the version, existing weather entities
   and history. Leave both corrections off for a first comparison with
   your current PV forecast.

## Test one correction at a time

- **Local shading.** Open **Configure** on the MeteoSwiss entry.
  Check that the forecast location matches the panels. Follow the
  [profile guide](PV_SHADING.md) to set up the local JSON file.
  Each plane represents one orientation. Use groups within a plane for
  rows with different horizons. For example, if two of five equally
  weighted rows are fully shaded and the others are clear, three fifths
  of the direct light remain.
  The model estimates visible sky separately and retains ground reflection.
- **Module temperature.** With at least one installed capacity in kWp,
  enable **Adjust PV yield for module temperature**. Enter the signed
  Pmax coefficient from the module datasheet, module height above ground
  and airflow setting. The [hourly calculation](FORECAST_SENSORS.md#electrical-production)
  uses irradiance after shading, air temperature and wind.
- **Losses.** Remove shading already in the profile from your loss
  estimate. The 14% default has no specified shading share. When
  temperature correction is on, **Remaining system losses (%)** replaces
  **System losses (%)**. Include inverter and cable losses once and
  exclude the temperature effect. The inverter limit applies once to
  the combined output.

Compare the forecast with production on clear mornings and overcast
days. The Energy dashboard uses the same corrected forecast. Changes in
foliage and electrical effects of partial shade need checking against
measurements. A missing weather input can leave a gap in daytime yield.

## Undo the changes

If the profile is missing or invalid, correct the file or clear the
profile name and save. Switch off temperature correction and verify the
original system loss setting. Both options can be disabled independently.

To roll back the installation, [restore your verified backup](RELEASE_8.5.0.md#restore-the-previous-version).
Restoring data may undo changes made after the backup. Check the installed
version, your entry, history and forecasts again.
