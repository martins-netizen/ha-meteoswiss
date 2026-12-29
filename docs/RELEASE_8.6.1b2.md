# MeteoSwiss 8.6.1b2

## Keep your temperature chart up to date

If both official MeteoSwiss open data (OGD) files fall behind, Home
Assistant can now use a newer **temperature** from the MeteoSwiss app
for the same station. For example, the files may still show the 16:10
reading while the app already has the 16:20 reading.

**App temperature is off by default.** One menu replaces the two switches
from 8.6.1b1. Your previous choice carries over. If you enabled both
switches, you keep the OGD backup only.

## Try the beta

1. Use Home Assistant Core **2026.12.2 or newer**. Make and verify a full
   backup. Keep a separate copy and your backup emergency kit somewhere
   safe. Back up an external Recorder database separately.
2. Under **Settings → Marketplace → MeteoSwiss**, choose **Install another
   version** and select **8.6.1b2** when listed. Restart Home Assistant,
   keep your existing entry and check the installed version.
3. Open **Settings → Devices & services → MeteoSwiss → Configure** for
   your station. The backup menu appears only for MeteoSwiss stations
   on a ten-minute schedule (600 seconds). New entries use this interval
   automatically. Existing entries keep their saved interval. There is no
   interval field in **Configure**.
4. Under **Backup for station observations (experimental)**, select
   **Use the OGD backup and app temperature if needed** and save.

Your existing temperature sensor, charts and automations receive these
readings. Check any automation that depends on how recent a reading is.

## Check where a reading came from

In **Developer tools → States**, open your station temperature sensor.
Check `measurement_time` for the actual measurement time in UTC and
`observation_source` for the source.

| Source | Meaning |
| --- | --- |
| `ogd_station` | The usual file for your station |
| `ogd_aggregate` | The official file covering all stations |
| `app_station` | A newer temperature from the app |

The app reading expires 30 minutes after measurement. An official
temperature takes over as soon as it catches up. Wind, humidity and rain
keep their own official readings and times. Apparent temperature can be
unavailable when readings come from different times. Earlier gaps stay
visible, and the app cannot supply missing hourly rainfall totals.

## Turn it off or go back

Choose **Use the OGD backup** to stop app temperature requests, or **Off**
to use just the usual station file. Save your choice.

To return to your previous version, [restore your verified backup](RELEASE_8.6.0.md#restore-the-previous-version).
A restore can undo later changes. Check your sensors, history and automations.

[All four options, data checks and limits](STATION_TEMPERATURE_RESERVE.md)
