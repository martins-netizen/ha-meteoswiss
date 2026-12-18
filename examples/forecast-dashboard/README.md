# MeteoSwiss forecast dashboard

[Deutsche Anleitung und YAML-Dateien](de/README.md)

Check when rain is expected, how strong the gusts might get and how much
sunshine and solar energy to expect over five days.

**Both complete dashboards require the [Button Card frontend extension](https://github.com/custom-cards/button-card)
(`custom:button-card`), including the version without PV.** Install it and
load its frontend resource before adding either dashboard. The interactive
24-hour forecast and the radiation and gusts card use its JavaScript
templates. Review them before use. These examples target Button Card 7.0.1.

**Using only built-in cards?** Start with the [5-day forecast](cards/weather-5d.yaml).
It needs one MeteoSwiss weather entity. You can also add either sunshine table.
None of these examples requires the separate MeteoSwiss Card.

The preview uses fictional data. The charts show 15:00. The current weather
and humidity still refer to 09:00. The YAML files on this page use English labels.

[English preview](preview.png) · [German preview](preview-de.png)

![Forecast example with hourly weather, radiation, gusts, five daily forecasts and a sunshine and PV table](preview.png)

## Pick a starting point

Use [the complete dashboard](dashboard.yaml) for a PV forecast or [the sunshine dashboard](dashboard-sunshine.yaml) without PV. Both include all four sections. For an existing dashboard, choose individual cards.

| Add one card | What it shows | Frontend |
|---|---|---|
| [24-hour forecast](cards/weather-24h.yaml) | Modelled conditions and interactive temperature, precipitation and wind charts | Button Card required |
| [Solar radiation and gusts](cards/radiation-gusts.yaml) | Hourly global and diffuse radiation, peak gust and first gust at or above a threshold | Button Card required |
| [5-day forecast](cards/weather-5d.yaml) | Weather symbols, daily highs and lows for up to five days | Built in |
| [Sunshine and PV](cards/sunshine-pv.yaml) or [sunshine only](cards/sunshine.yaml) | Sunshine hours by date, optionally with total PV yield and the next full hour | Built in |

## Set up the forecast

1. In **Settings → Devices & services → MeteoSwiss**, open the forecast device for one integration entry. These examples target MeteoSwiss 8.5.0. Choose its modelled weather entity with the attribute `value_type: forecast`. Check the attributes in **Developer tools → States**. The interactive charts expect °C, mm and km/h.
2. For PV, [configure the module planes](../../docs/FORECAST_SENSORS.md#sunshine-and-photovoltaic-module-planes) and enter a positive capacity in kWp for at least one plane. The total sensors already combine all configured planes. A production meter is unnecessary for this forecast.
3. Copy the chosen file and replace **every occurrence** of each placeholder below with the corresponding local entity ID. In a complete dashboard, the same weather ID appears three times. In a table, replace IDs in both the template and the `entity_id` list. Search for `example_` to check that none remain.
4. For an individual card, edit a dashboard and choose **Add card → Manual**. Paste one card file. For a complete dashboard, create a new empty dashboard and paste the entire file starting with `views:` into its raw configuration editor. Keep the existing dashboard intact.

| Placeholder | Entity on the forecast device |
|---|---|
| `weather.example_forecast` | Weather entity with `value_type: forecast` for both the hourly and the daily card |
| `sensor.example_global` | Global solar radiation this hour (forecast) |
| `sensor.example_diffuse` | Diffuse solar radiation this hour (forecast) |
| `sensor.example_gust` | Peak wind gust over 24 hours (forecast) |
| `sensor.example_sunshine_today` | Expected sunshine duration today |
| `sensor.example_sunshine_tomorrow` | Expected sunshine duration tomorrow |
| `sensor.example_pv_today` | Total PV yield (today), PV version only |
| `sensor.example_pv_next_hour` | Total PV yield (next hour), PV version only |

## Read the cards

- **24 hours.** Tap or drag across a chart or use the arrows. The first button returns to the current hour. Precipitation at 15:00 covers 14:00–15:00. A fully dry day hides the rain graph. The wind label gives the direction the wind comes from. The arrows point where it blows.
- **Radiation and gusts.** The bars show radiation on a horizontal surface in W/m². Dots mark zero and crosses mark missing values. A 24-hour peak requires complete gust data. Change `const threshold = 40` in your copy to set the example threshold in km/h. This is a forecast display, independent of official warnings.
- **Five days.** Both weather cards use the same entity. The table matches the sunshine and energy forecasts by date. Check that Home Assistant and the forecast use the same local day. Missing values appear as dashes. Zero sunshine hours can still coincide with PV yield because diffuse light also reaches the modules.
- **PV.** At 09:15 the next full hour is 10:00–11:00. The kWh shown are forecasts. Actual production in the Energy dashboard comes from a separate meter.

If Home Assistant reports `Custom element doesn't exist: button-card`, check
that the Button Card resource is loaded in your browser. If your installation
uses only built-in cards, use the 5-day forecast and either sunshine table.

If values are missing, check the entity IDs, units and the `hourly_forecast` or `daily_forecast` attributes of the relevant sensors. Weather entities supply their forecasts through Home Assistant's forecast interface. Keep local IDs and screenshots private when sharing this example.
