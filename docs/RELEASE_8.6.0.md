# MeteoSwiss 8.6.0

**Which day looks best for charging your car with solar power?** You can
now compare the forecast hour by hour across five days, even if you
don't have a production meter. You can also account for shade on your
roof and the temperature of your panels.

**Just want the weather?** You can see how cold it feels in the wind.
Station updates now follow the recommended MeteoSwiss schedule.

**After the update, keep your existing MeteoSwiss entry and settings.**
The new sensor and both solar corrections are optional and off by default.
If you already use 8.6.0b3, your settings and calculations stay the same.

## See how cold it feels

On a windy day, the thermometer might read **8 °C** while it feels like
**3 °C** in the shade. To see both values, open **Settings → Devices &
services → MeteoSwiss** and select your current weather device. Show
disabled entities and enable **Apparent temperature in the shade**.
Add it next to **Temperature** on your dashboard.

The [estimate](SENSORS.md#apparent-temperature-in-the-shade) uses the
current air temperature, humidity and wind from your current weather source.

## Compare five days of solar production

On Monday you can see the hourly estimates from the start of Monday to
the end of Friday. The forecast covers each full day, starting at midnight
in Switzerland. Hours that have already passed are still estimates.
Use your inverter or meter to check what you actually produced.

Already using the solar forecast? Your cards and Energy settings keep
working. To build a five-day chart, open **Developer tools → States**
and find **Total PV yield (next hour)**. Its main value still shows the
energy expected in the next full hour. At 14:25 that means 15:00–16:00.

| Choose this attribute | What you get |
| --- | --- |
| `hourly_forecast` | The familiar 24 hours starting with the current hour |
| `plant_hourly_forecast` | Hourly energy in kWh for the whole installation, for today and the next four days |

For your first forecast, [set the location and panel capacity](FORECAST_SENSORS.md#sunshine-and-photovoltaic-module-planes).
For dashboard ideas, see the [English](../examples/forecast-dashboard/README.md)
and [German](../examples/forecast-dashboard/de/README.md) examples. The
full examples use Button Card. The weather and sunshine tables also
work with built-in cards.

## Adjust the forecast for your roof

Open **Configure** on your MeteoSwiss entry. Try one change at a time.

- **Shade.** If a tree shades two rows each morning, describe the
  obstruction in a [local shading profile](PV_SHADING.md). The forecast
  accounts for the direct sunlight those rows lose. They can still
  receive light from the sky and reflections from the ground.
- **Panel temperature.** Hot panels usually produce less electricity.
  Enable **Adjust PV yield for module temperature** and enter the
  temperature coefficient from your panel datasheet. The hourly
  estimate uses sunlight after shading, air temperature and wind.

Both changes also apply to the forecast in Energy. Count each loss
only once. For example, if you enable temperature correction, leave
temperature out of **Remaining system losses (%)**. Keep losses such
as wiring and inverter losses. There is no fixed amount to subtract
from the 14% default.

## Check when the weather was measured

With the default ten-minute interval, the integration now checks the
station around minutes 09, 19, 29, 39, 49 and 59 of each hour. This
reduces the chance of skipping a reading. A station can still publish
late, so the same reading can remain visible for more than 30 minutes.
Check the sensor's `measurement_time` to see when the weather was
measured. Longer intervals and forecast schedules stay the same.

## Update an existing installation

1. Use **Home Assistant Core 2026.12.2 or newer**. In **Settings →
   Marketplace**, check that you use **martins-netizen/ha-meteoswiss**.
   If you use another source, read the [migration guide](MIGRATION.md).
2. Create and verify a [full backup](https://www.home-assistant.io/common-tasks/general/backups/).
   Keep a separate copy and store the backup emergency kit safely.
   Back up any external Recorder database separately.
3. Install **8.6.0** under **Settings → Updates** when offered. Restart
   Home Assistant. To receive only stable releases, turn off **Pre-release**
   in Marketplace if you enabled it for testing.
4. Check the installed version, your existing weather and warning
   entities, their history and any solar forecasts you use.

## Restore the previous version

Restore the verified backup you made before updating. A restore can undo
later changes to the restored data. Check your version, settings, history
and dashboards again.

## Details for dashboard authors

Use the time offsets in each row. Five days normally contain 120 hours,
or 119 or 121 when the clocks change. Leave gaps for missing values
(`null`) and keep valid zeroes. Home Assistant excludes both hourly
series from Recorder history. See [how the forecast works](FORECAST_SENSORS.md#electrical-production).
