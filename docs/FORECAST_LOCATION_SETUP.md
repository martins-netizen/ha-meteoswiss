# Choose or change a weather forecast location

Plan a hike without changing your home weather readings. If you already have
MeteoSwiss installed, go directly to [change an existing entry](#existing-entry).

## What you are choosing

Each entry has **one forecast location**. It sets the hourly and daily weather
forecasts, sunshine, gusts, calculated heating degree days and optional PV
production. Changing it also moves the solar estimate in the Energy dashboard.
For a home solar forecast, keep this location at your panels.

Your observation station and measured-pollen station keep their own locations.
Modelled pollen, air quality and optional UV stay at your base coordinates.
**Warnings still cover your saved postcode.** Check warnings for the hike
separately.

## Separate measurement and forecast display

Use the original weather entity to see current conditions near home.
For predictions, use the weather entity on the destination’s forecast device.
Its current temperature is a model estimate for the current hour.
See [how to set up both cards](FORECAST_DISPLAY.md) and
[how the station icon is calculated](STATION_WEATHER_CONDITION.md).

## New setup

1. [Choose your weather source](GETTING_STARTED.md#3-select-pollen-weather-and-warning-locations),
   pollen station, weather station or base coordinates, and warning postcode.
2. Under **Forecast location**, choose **Keep the current location**
   to use the base. With station observations this is your Home Assistant home.
   With Open-Meteo it is the point you entered for current weather.
3. For a different place, choose **Search by postcode, place or point of interest** instead.
   Enter your destination and submit the form. A point of interest (POI) can
   be a mountain pass or a hut.
4. Select a result, even if there is only one. Check the category, elevation
   and coordinates. A station and a POI with the same name can be at different
   heights. A postcode points to the provider’s assigned location.
5. Check the selected destination and warning postcode. Submit to confirm,
   or select **Search again** and submit to try again.
   The integration checks the forecast response before saving a new point.

## Existing entry

1. Open **Settings → Devices & services → MeteoSwiss → Configure**. The
   three-dot menu’s **Reconfigure** opens the same settings. Note the current
   forecast location if you want to switch back after the hike.
2. Leave your weather and pollen stations, base coordinates and warning
   postcode unchanged. Under **Forecast location**, choose **Search by
   postcode, place or point of interest**. Enter the name of the destination
   and submit.
3. Check the result’s name, category and elevation. Select it and check that
   your home settings are unchanged. Leave **Search again** off and submit
   to save the new forecast location.
4. Open the [forecast device](FORECAST_DISPLAY.md) and check tomorrow’s
   hourly forecast. Your entry reloads once. You can leave Home Assistant running.

**After the hike**, choose **Use the base coordinates again** and
confirm if you previously used the base. If you had selected a different
catalogue point, search for that point again and confirm it. The reset option
always returns to the base.

To edit only the stations or warnings, choose **Keep the current location**.
Submitting that form saves your other changes. Cancelling before
you submit discards edits. If another session saves first, reopen the form.
An invalid saved point requires a new selection or a reset. Keep your existing
entry. See [unified settings](CALENDAR_AND_LOCATION_SETTINGS.md) and the
[8.3.2 update notes](RELEASE_8.3.2.md).

## No match, too many matches or a failed source

| What happened | What to try |
|---|---|
| No match | Enter a four-digit Swiss postcode or a name with at least two characters. Try a shorter part of the name or the spelling used in the catalogue. |
| More than 20 matches | Add more of the name, or include the postcode with the town. |
| Catalogue unavailable | Retry in the same form. A previously saved valid selection works without downloading the catalogue at startup. |
| Forecast check failed | Retry the confirmation or choose **Search again**. Cancel to leave your previous settings in place. |

The search runs locally on the downloaded catalogue. Your search terms stay
in Home Assistant. The forecast request sends the selected coordinates and,
where available, elevation to Open-Meteo.

## Languages and place names

The interface offers English, German, French and Italian. Search ignores case
and accents and accepts German ae, oe and ue spellings. Some postal points also
support names in another language. The saved label uses the provider’s name,
so it can differ from what you typed. Stations and points of interest use
their catalogue names. See [postal name coverage](FORECAST_LOCATION_CATALOGUE.md#multilingual-postal-search-names).

## Verification after a location change

Check the forecast device’s name. If you renamed it, inspect
`forecast_location` on its weather entity to verify the selected point.
At the original base coordinates this attribute is absent.
Check that your observation station, pollen station and warning area are
unchanged. See [saved locations](SAVED_FORECAST_LOCATION.md) for storage and
privacy details.

Location selection is available from [8.3.0](RELEASE_8.3.0.md). The shorter
search and multilingual postal names are available from [8.4.0](RELEASE_8.4.0.md).
