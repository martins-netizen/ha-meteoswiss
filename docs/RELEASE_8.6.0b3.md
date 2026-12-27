# MeteoSwiss 8.6.0b3

You can now plot hourly PV production estimates for today and the next
four days, even before you have a production meter. The existing
**Total PV yield (next hour)** sensor provides the combined forecast
in a new attribute called `plant_hourly_forecast`.

The series uses the same forecast as the Energy dashboard. It includes
your configured losses, inverter limit and any [shading or module
temperature corrections](RELEASE_8.6.0b2.md#test-one-correction-at-a-time).
It uses data already available to the integration. Your existing cards,
24-hour forecast and Energy settings stay unchanged.

## Try the beta

1. Use Home Assistant Core **2026.12.2 or newer**. Make and verify a full
   backup. Store a separate copy and your backup emergency kit safely.
   Back up an external Recorder database separately.
2. In **Settings → Marketplace**, open the existing **MeteoSwiss** entry.
   Choose **Install another version** and select **8.6.0b3** when listed.
   To stay on the stable channel, keep [8.5.0](RELEASE_8.5.0.md).
3. Restart Home Assistant. Check the installed version, your weather
   entities and their history. Keep your existing integration entry.

## Check the forecast

With a capacity in kWp configured for at least one module plane, open
**Developer tools → States** and find **Total PV yield (next hour)**.
After the forecast loads, compare the two attributes.

- `hourly_forecast` still starts with the current hour and covers 24 hours.
- `plant_hourly_forecast` starts at midnight today in Switzerland. Each
  row gives the start and end with UTC offsets and an estimate in kWh.
  Most five-day windows have 120 rows. A clock change gives 119 or 121.

When building a chart, leave gaps for missing values (`null`) and keep
valid zeroes. Earlier hours are estimates. Keep using your inverter or
meter to track actual production. Both hourly series are excluded from
Recorder history. See [how the PV forecast works](FORECAST_SENSORS.md#electrical-production).

## Return to your previous version

[Restore your verified backup](RELEASE_8.5.0.md#restore-the-previous-version).
Restoring data can undo changes made after the backup. Check the installed
version, your entry, history and forecasts again. Cards using the new
attribute will need the previous 24-hour series on older versions.
