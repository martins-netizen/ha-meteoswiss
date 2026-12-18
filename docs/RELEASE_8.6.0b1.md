# MeteoSwiss 8.6.0b1

What does **8 °C** feel like on a windy day? With **80% relative humidity**
and a **mean wind speed of 18 km/h**, the new **Apparent temperature in the
shade** sensor shows **3.3 °C**. These figures are fictional. Your existing
air temperature sensor still shows **8 °C** in this example.

This is an optional, locally calculated estimate. It uses temperature,
humidity and wind from the same update of your current weather source.
It makes no extra requests. Direct sunshine, clothing and shelter can
change how warm or cold you feel.

## Try the beta

If you prefer stable updates, stay on **8.5.0**. For a one-time beta test
of an existing installation, keep your MeteoSwiss entry and update channel.

1. Use **Home Assistant Core 2026.12.2 or newer**. Make and verify a
   [full backup](https://www.home-assistant.io/common-tasks/general/backups/)
   before updating. Keep a copy and the backup emergency kit in a safe
   place. Back up an external Recorder database separately.
2. In **Settings → Marketplace**, open **MeteoSwiss** and verify that the
   repository is **martins-netizen/ha-meteoswiss**. Once the beta appears
   in the catalogue, open the three-dot menu, choose **Install another
   version** and select **8.6.0b1**.
3. Restart Home Assistant. Check the installed version, your existing
   weather entities and their history.

## Enable the sensor

1. In **Settings → Devices & services**, open **MeteoSwiss** and select
   the device for your **current weather**.
2. Show disabled entities. Open **Apparent temperature in the shade**,
   enable it in the entity settings and wait for an update.
3. Add it beside **Temperature** on a built-in **Entities** card.
   No frontend extension is needed for this pair.

The sensor shows current conditions even if you select a different
forecast location. A missing input gives `unknown`. Calm wind is valid.
If the source fails, the sensor becomes `unavailable`. See the
[calculation and its limits](SENSORS.md#apparent-temperature-in-the-shade).

## Forecast dashboard examples

The [English](../examples/forecast-dashboard/README.md) and
[German](../examples/forecast-dashboard/de/README.md) guides include YAML
and previews with fictional data. Both complete forecast dashboards
require the [Button Card frontend extension](https://github.com/custom-cards/button-card).
The five-day forecast and sunshine tables also work on their own with
built-in cards.

## Return to your previous installation

Follow the [Marketplace recovery guidance](https://www.home-assistant.io/integrations/marketplace/#installing-another-version)
and restore your verified pre-update backup. A restore can undo later
changes to the restored data. Check your MeteoSwiss entry, dashboard and
history afterwards.
