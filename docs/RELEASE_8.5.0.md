# MeteoSwiss 8.5.0

The forecast device now shows expected sunshine in hours for today and
tomorrow. If you have solar panels, you can also forecast how much energy
they could produce and compare the estimate with measurements in the
Home Assistant Energy dashboard.

**Already using 8.5.0b1?** Keep your existing entry and settings. The
forecast calculations are unchanged. The setup forms now explain the
location choices and solar settings in English, German, French and Italian.

## Update an existing installation

1. Check that you use **martins-netizen/ha-meteoswiss** in **Settings →
   Marketplace**. If you use a different source, read the
   [migration guide](MIGRATION.md) before switching.
2. Create and verify a [full backup](https://www.home-assistant.io/common-tasks/general/backups/).
   Include your configuration, dashboards and Recorder history. Back up an
   external Recorder database separately. Download a copy and store the
   backup emergency kit with its encryption key in a safe place.
3. Use **Home Assistant Core 2026.12.2 or newer**. If you need to update
   Core first, check your installation afterwards and take a fresh backup
   before updating MeteoSwiss.
4. When **8.5.0** appears in **Settings → Updates**, install the
   [Marketplace update](https://www.home-assistant.io/integrations/marketplace/#keeping-installations-up-to-date)
   and follow the restart reminder. Check the installed version, existing
   weather entities and history. If you enabled the Marketplace
   **Pre-release** switch for testing, turn it off to receive only stable
   releases.

For a first installation, search for **MeteoSwiss** in **Settings →
Marketplace**, verify the repository above and choose **Install**.
Follow the [setup guide](GETTING_STARTED.md).

## Check the sunshine forecast

Look for **Expected sunshine duration today** and **Expected sunshine
duration tomorrow** on the forecast device. Today's sensor also provides
up to five Swiss calendar days in `daily_forecast`. These values come
from the existing ICON request. No solar hardware or extra setup is needed.

## Estimate solar production

First check the **Forecast location** on your existing MeteoSwiss entry.
It should match your panels. Selecting a hiking destination for the weather
forecast would move the sunshine and solar forecasts there too. Your
weather station and warning area keep their own settings.

Solar forecasts are off by default. Open **Configure** and enable
**Forecast irradiance on PV modules**.

1. Set **Module tilt** from horizontal and **Module azimuth** clockwise
   from north for module planes A and B. Both use the configured weather
   forecast location.
2. Enter the **installed module capacity** in kWp separately for each
   plane. For example, ten 400 Wp modules on one roof face add up to
   4 kWp. Enter that capacity for A. If there is no second roof face,
   leave B’s capacity blank. A blank or zero capacity keeps the irradiance
   forecast for that plane but excludes it from the production estimate.
3. Set **System losses (%)** or leave it blank for 14%. The optional
   **Inverter output limit (kW)** caps the combined output after losses.
   Leave it blank or enter zero for no limit. Save the settings.

Each distinct tilt and direction adds one Open-Meteo request per hour.
The integration estimates production locally. A fixed loss setting can
only approximate the effects of changing shade and module temperature.

| Sensor | What it shows at 14:25 |
|---|---|
| **Total PV yield (next hour)** | Estimated production from 15:00 to 16:00 in kWh. The 24-hour series starts at 14:00, so this is its second value. |
| **Total PV yield (today)** | Production in kWh for the entire day, including estimates for hours already past. The daily series covers up to five days. |

**Zero sunshine hours with a positive yield?** The panels can still
receive diffuse light under cloud cover. The estimate uses irradiance on
the panels and their rated capacity.

The combined forecast needs data from every plane with a positive
capacity. Missing hours leave gaps. Incomplete days have no total.
A valid night-time forecast of zero stays zero.

## Compare the forecast with measured energy

In **Settings → Dashboards → Energy**, edit your existing solar production
source. Keep your inverter or meter as the source of measured energy.
Under **Solar production forecast**, select your MeteoSwiss entry once
for the combined forecast and save. The checkbox may show the entry's
custom name. Without a production meter, use the forecast sensors on a
regular dashboard or in automations.

## Restore the previous version

Follow the [Marketplace guidance](https://www.home-assistant.io/integrations/marketplace/#installing-another-version)
and restore the verified backup made before updating MeteoSwiss. To
return to **8.4.2**, use a backup taken while **8.4.2** was installed.
Restoring a backup can undo later changes to the restored data. Check
your existing MeteoSwiss entry, weather history and Energy dashboard
after the restore.

[Forecast details](FORECAST_SENSORS.md#sunshine-and-photovoltaic-module-planes) ·
[Changes since 8.4.2](https://github.com/martins-netizen/ha-meteoswiss/compare/8.4.2...8.5.0)
