# MeteoSwiss 8.5.0b1

How much sunshine is expected tomorrow? How much electricity could your
panels produce in the next hour? This beta of the
[maintained community fork](https://github.com/martins-netizen/ha-meteoswiss)
adds both forecasts. You can use the sunshine forecast without a PV system.
Solar production estimates are optional and off by default.

## Before you update

- Use **Home Assistant Core 2026.12.2 or newer**. Upgrade Core first if
  necessary. Earlier MeteoSwiss releases keep their original requirements.
- Keep a verified full backup, including Recorder history and dashboard
  settings, and retain the recovery key. Keep your existing MeteoSwiss entry.
- To stay on the stable channel, keep **8.4.2**. This beta is for users
  who want to try the new forecasts and report how they work.

## Install the beta in Marketplace

1. Once [8.5.0b1 appears in the release catalogue](https://github.com/martins-netizen/ha-meteoswiss/releases),
   go to **Settings → Marketplace**. Open the existing **MeteoSwiss**
   repository and check that it is **martins-netizen/ha-meteoswiss**.
2. Open the three-dot menu, choose **Install another version**, select
   **8.5.0b1** and install it. For a one-time test, leave your update
   channel unchanged.
3. Follow the restart reminder. Confirm the installed version and check
   that your station, weather entities and history are still present.

## See expected sunshine

On the forecast device, look for **Expected sunshine duration today** and
**Expected sunshine duration tomorrow**. Both values are in hours. The
`daily_forecast` attribute on today's sensor covers up to five Swiss
calendar days. These values come from the existing ICON forecast request.

## Set up a solar forecast

Open **Configure** on the existing MeteoSwiss entry and enable
**Forecast irradiance on PV modules**. Both module planes use your
configured weather forecast location.

1. Set **Module tilt** from horizontal and **Module azimuth** clockwise
   from north for planes A and B. The defaults are 10° tilt on both
   planes, with A facing east (90°) and B west (270°).
2. Enter **Installed module capacity A (kWp)** and **Installed module
   capacity B (kWp)** separately. For a 10 kWp array split evenly between
   east and west, enter 5 kWp on each plane. A blank or zero capacity
   keeps the irradiance forecast for that plane and excludes it from
   electrical production.
3. Set **System losses (%)** or leave the field blank for 14%. The
   optional **Inverter output limit (kW)** caps the combined output
   after losses. Blank or zero means no cap. Save your changes.

Each distinct tilt and direction adds one hourly Open-Meteo request.
The integration calculates production locally from those forecasts.
Tree and chimney shadows and module temperature are only approximated
through the fixed loss setting. Actual output can differ, especially
when shading changes during the day.

## Read the results

| Forecast | What to check |
|---|---|
| Irradiance | W/m² for the current hour on each plane and kWh/m² for the day. |
| **Total PV yield (next hour)** | At 14:25 this estimates production from 15:00 to 16:00 in kWh. The 24-hour `hourly_forecast` series starts at 14:00. |
| **Total PV yield (today)** | The full day's forecast in kWh, including modelled hours already elapsed. The daily series covers up to five days. |

Plane estimates are shown before the shared inverter limit. The combined
forecast needs data from every plane with a configured capacity. Missing
hours leave a gap and incomplete days have no total. A valid night-time
zero stays zero.

To compare the forecast with measured production, open **Settings →
Dashboards → Energy** and edit your existing solar production source.
Under **Solar production forecast**, select the checkbox for your
MeteoSwiss entry, which may show your station or custom name. Save the
change. Keep your inverter or meter as the source of measured energy.
The forecast sensors also work without the Energy dashboard.

## Send feedback or return to stable

Please [report issues](https://github.com/martins-netizen/ha-meteoswiss/issues)
with both version numbers, the affected time interval and the expected
and observed values. For PV issues, include the tilt, direction, capacity
and loss settings. Omit addresses, coordinates and private diagnostics.

To return to **8.4.2**, remove the MeteoSwiss forecast selection from the
Energy dashboard if you added it. Use **Install another version** for the
same repository, select **8.4.2** and restart Home Assistant. Check the
existing entry and history. Use your verified backup if recovery is needed.

[Forecast details](https://github.com/martins-netizen/ha-meteoswiss/blob/69c66482677401108beeb8d6315892e7bbf53578/docs/FORECAST_SENSORS.md#sunshine-and-photovoltaic-module-planes) ·
[Source changes since 8.4.2](https://github.com/martins-netizen/ha-meteoswiss/compare/8.4.2...69c66482677401108beeb8d6315892e7bbf53578)
