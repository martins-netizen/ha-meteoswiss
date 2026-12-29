# MeteoSwiss 8.6.1b1

## Keep seeing readings when your station file falls behind

MeteoSwiss publishes observations in a file for each station and a second
file covering many stations. Sometimes the second file has a newer reading
for your station. In this beta you can choose to use it.

**Nothing changes until you opt in.** With live readings enabled, your
existing temperature, wind and other station sensors can keep updating.
Your charts use the same entities. Automations using these sensors will
also receive the readings. Review those automations before enabling this
option, especially if they depend on the age or availability of a reading.

## Try the beta

1. Use Home Assistant Core **2026.12.2 or newer**. Make and verify a full
   backup. Keep a separate copy and the backup emergency kit in a safe
   place. Back up an external Recorder database separately.
2. In **Settings → Marketplace**, open **MeteoSwiss**. Choose **Install
   another version** and select **8.6.1b1** when listed. Restart Home
   Assistant. Keep your existing integration entry and check the version.
3. Open **Settings → Devices & services → MeteoSwiss → Configure** for your
   MeteoSwiss station. Use the ten-minute interval (600 seconds). If you
   changed the interval, save it and reopen Configure.
4. Choose **Use the official OGD reserve for live readings (experimental)**
   and save. If you only want to check whether the other file is newer,
   enable **Compare official OGD reserve (experimental)** alone and read
   the integration diagnostics. Live readings take priority if both are on.

## Check a reading

In **Developer tools → States**, select your existing station temperature
sensor. Look for two attributes while live readings are enabled.

- `observation_source` shows `ogd_station` for the usual file or
  `ogd_aggregate` for the second file.
- `measurement_time` gives the actual station measurement time in UTC.
  History shows when Home Assistant recorded a change. It does not move
  points back in time or fill earlier gaps.

The usual file takes over again as soon as it catches up. A reserve reading
expires 30 minutes after measurement, even if repeated. Some fields can be
missing. A single ten-minute rainfall observation cannot supply a full hour.
Forecasts and warnings use separate data and can still be unavailable.

## Turn it off

Clear both options and save to use the usual station file alone.
To return to [8.6.0](RELEASE_8.6.0.md), follow the
[restore guide](RELEASE_8.6.0.md#restore-the-previous-version).
A restore can undo changes made since the backup. Check your entities,
history and automations again.

[How the second file is checked](STATION_RESERVE_SHADOW.md)
