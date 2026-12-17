# Keep current conditions and a selected forecast location distinct

Use two cards to answer two different questions. One shows the weather near
home now. The other shows what to expect on tomorrow’s hike.

## What changes on screen

| What you want to know | Where to look |
|---|---|
| How warm is it at home now? | The station weather entity shows the measured temperature. Its [weather icon](STATION_WEATHER_CONDITION.md) comes from a model for the station. If you chose Open-Meteo, the current conditions are modelled at your base coordinates. |
| Will it rain during the hike? | Open the destination’s **Forecast** device. Use its weather entity for hourly predictions. The [precipitation probability sensor](FORECAST_SENSORS.md#what-does-an-80-probability-mean) shows when the chance of rain is highest. |
| Are there warnings at home? | Check the warnings device for your saved postcode. A different forecast destination leaves that area unchanged. Check warnings for your route separately. |
| What about pollen? | The measured-pollen device uses your chosen station. Modelled pollen and air quality stay at the base location. |

At 14:25, the temperature on the **Forecast** card is the model estimate for
the current hour at the destination. It can differ from the station reading
even when the two places are close. A missing forecast stays missing.

Weather, [sunshine and solar production](FORECAST_SENSORS.md#sunshine-and-photovoltaic-module-planes)
share the forecast point. If you rely on the solar estimate in Energy, check
that the forecast still refers to the location of your panels.

## Update an existing card or forecast action once

1. Open **Settings → Devices & services → MeteoSwiss**. Find the device named
   after your destination with **(Forecast)** at the end. If you kept the base
   location, look for **MeteoSwiss Forecast (base location)**.
2. Open the device’s **weather entity**. On an existing forecast card, choose
   that entity and save. For a `weather.get_forecasts` action, use the same
   target. Pick the entity from the device because IDs can vary.
3. Keep the original weather entity on your current-conditions card. After
   you choose a catalogue point, only the forecast weather entity offers
   hourly and daily predictions. At the base location, older cards can still
   request forecasts from the original weather entity.

Home Assistant keeps your existing dashboard and automation settings.
Once a card uses the forecast weather entity, it follows later changes of
destination automatically.

## Existing names, IDs and history

A custom device name or an older entity ID can still mention a previous
location. Check the `forecast_location` attribute for the selected catalogue
point’s name, category and elevation, where available. The forecast weather
entity also reports `value_type: forecast`. Its unique ID ends in
`_forecast_weather`.

The same forecast device and sensor IDs are reused when you change the
destination. Your names, options and history stay with the entry. A chart
covering two destinations therefore contains readings for both. Note when
you changed the location if you plan to compare past forecasts.

## Focused follow-up check

- Open the station card and the forecast card. Verify the weather station
  and the selected destination independently.
- Check tomorrow’s forecast, then [restore the previous point](FORECAST_LOCATION_SETUP.md#existing-entry)
  after the hike. Confirm the changed label or `forecast_location` attribute.
- If the selected location is invalid, choose a new point or reset to the base.
  See [how saved locations work](SAVED_FORECAST_LOCATION.md).

The separate devices were introduced in [8.3.0](RELEASE_8.3.0.md).
For background, see the [earlier display checks](ACCEPTANCE_8.3.0b1.md),
[8.4.0 update guide](ACCEPTANCE_8.4.0.md) and
[Swiss calendar days](CALENDAR_AND_LOCATION_SETTINGS.md#complete-swiss-calendar-days).
