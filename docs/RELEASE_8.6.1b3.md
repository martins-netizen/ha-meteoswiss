# MeteoSwiss 8.6.1b3

## Get delayed station readings sooner

When your station is late, Home Assistant can pick up its readings before
the next ten-minute update. Already using the OGD backup in 8.6.1b2,
with or without app temperature? You get the extra checks automatically.
Your settings stay the same.

### An example

Suppose the 16:20 reading is missing from your station file.

| Time | What Home Assistant does |
| --- | --- |
| 16:29 | Checks your station, then the enabled backups if needed. |
| 16:32 | Checks just your station again, even if a backup already supplied 16:20. |
| 16:35 | Checks just your station once more if it is still behind. |
| 16:39 | Starts the next regular check for the 16:30 reading. |

If your station catches up at 16:32, the 16:35 check is skipped.
Neither extra check requests the all-station file or the app.

### What happens to my temperature?

If the app already supplied 16:20, a station reading from 16:10 cannot
replace it. Once your station supplies 16:20, it takes priority again.
The source can change even when the temperature and time stay the same.
App readings expire 30 minutes after measurement.

A current wind reading no longer prevents a check for a missing
temperature. The app supplies **temperature only**. Apparent temperature
can be missing until temperature, humidity and wind refer to the same
time. Earlier gaps in your charts stay visible.

### Try the beta

1. Use Home Assistant Core **2026.12.2 or newer**. Verify a full backup,
   keep a separate copy and your backup emergency kit, and back up any
   external Recorder database separately.
2. In **Settings → Marketplace → MeteoSwiss**, choose **Install another
   version** and select **8.6.1b3** when listed. Restart Home Assistant
   and keep your existing entry.
3. For a MeteoSwiss station on the ten-minute schedule, open **Settings →
   Devices & services → MeteoSwiss → Configure**. Under **Backup for station
   observations (experimental)**, choose **Use the OGD backup** for official
   open data only, or **Use the OGD backup and app temperature if needed**
   to allow a newer temperature when both official files lack it.

**Off** (the default) and **Compare the OGD backup only** keep their usual
schedule. Other polling intervals are unchanged. You can select **Off**
at any time to stop backup requests and extra checks.

### Check the result

In **Developer tools → States**, open your station temperature sensor.
Check `measurement_time` (UTC) and `observation_source`. The source is
`ogd_station` for the usual file, `ogd_aggregate` for the all-station file
or `app_station` for the app. Your existing charts and automations use
these readings. Check any automation that depends on their age.

[See how to read the station diagnostics](STATION_TEMPERATURE_RESERVE.md#station-rechecks)
or [restore your verified backup](RELEASE_8.6.0.md#restore-the-previous-version).
Restoring can undo later changes.
