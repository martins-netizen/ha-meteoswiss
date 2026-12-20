# Local PV shading

The optional profile describes the horizon seen by your panels. It works with
a hand-measured skyline, a survey or a model of several rows. It needs no
particular country, tree type or roof layout. The weather service still
determines the available forecast area.

## Try one roof face

1. In the Home Assistant configuration directory create a folder named
   `meteoswiss`. Keep it outside `www` and outside the integration.
2. Save the example below there as `roof.json`. Replace the angles with your
   own observations before relying on the results.
3. Open **Configure** on the MeteoSwiss entry. Keep the forecast location
   at the panels. Enable the PV forecast and set the orientation and capacity
   for each active plane. Under **Local shading profile** enter `roof.json`.
4. Check **System losses**. Keep only losses that the profile does not
   already model. Select **Keep the current location** and submit.
5. Compare production on clear mornings and overcast days. Clear the
   filename and save to return to the original calculation. Disabling
   the whole PV forecast preserves the saved profile selection.

This fictional profile affects plane A only. At due east the obstacle
extends to 20° above the horizontal. The rest of the horizon is clear
outside the interval from 65° to 120°.

```json
{
  "version": 1,
  "planes": {
    "a": [
      {"horizon": [[65, 0], [90, 20], [105, 12], [120, 0]]}
    ]
  }
}
```

Each pair contains a true compass bearing clockwise from north and an
elevation above horizontal, in degrees. Measure from panel height.
Use 0° for north, 90° for east, 180° for south and 270° for west. The
integration interpolates linearly between points, including across north.
Add points just before and after narrow obstacles. A single bearing
defines a constant height all around the array.

## Several roofs or partial shade

An integration plane is an **orientation**, defined by tilt and azimuth.
Each plane can include multiple groups of panels that see different
horizons. Use the total kWp of each orientation in the settings. Set each
group's `weight` to its share, for example its installed kWp. Weights are
normalised separately within each plane, so they never multiply the entered
capacity a second time.

```json
{
  "version": 1,
  "planes": {
    "a": [
      {"label": "lower", "weight": 2, "horizon": [[60, 0], [90, 25], [120, 0]]},
      {"label": "upper", "weight": 3, "horizon": [[0, 0]]}
    ],
    "b": [
      {"horizon": [[240, 0, 0], [270, 5, 20], [300, 0, 0]]}
    ]
  }
}
```

At 90° bearing and 15° solar elevation the lower group on A is blocked
and the upper group is clear, leaving 60% of the direct light. At 270°
and the same elevation half of plane B sees the sun. Multiple heights
after a bearing represent equal portions of one group, sorted lowest to
highest. For each portion combine overlapping obstacles by retaining the
highest obstruction in each direction **before** sorting the heights.
Never add independent tree and building losses for the same ray.

### File constraints

- Use a local UTF-8 JSON file up to 2 MiB. The name starts with a letter
  or digit and uses up to 64 ASCII letters, digits, underscores or hyphens
  before `.json`. Paths, URLs and symbolic links are rejected.
- Include `version` 1 and one or both of `a` and `b` in `planes`.
  An omitted plane keeps its original forecast. Each configured plane
  takes 1–64 groups. A group needs a `horizon`. A text `label` is optional.
  The optional positive `weight` defaults to 1 and may be at most 1 billion.
- Supply 1–1440 rows per group in strictly increasing order of bearing
  from 0° up to but excluding 360°. Use 1–64 heights from 0° to 90° with
  the same count at every bearing in the group.
- The optional `diffuse_loss_percent` (0–100) replaces the calculated
  fraction of **sky diffuse** radiation blocked for this group. Include
  all obstacles once. Omit it to integrate the visible sky from the horizon.
- Profiles are read locally on save and each PV refresh. The integration
  sends no profile, labels or filename to the weather service. Use neutral
  names since local configuration and backups can include them. A missing
  or invalid selected file interrupts PV forecasts until the file is fixed
  or the setting cleared. Other weather updates continue independently.

## What changes in the forecast

With no profile and temperature correction off, the original requests
and calculations stay unchanged.
The default 14% is one overall loss assumption. It has no documented
shading percentage. If your existing loss already includes a known shade
allowance, remove it using the same convention as the original estimate.
For example, a combined 14% comprising **multiplicative** shade and other
losses with a known 4% shade factor leaves 1 − 0.86 / 0.96 ≈ 10.42% other
losses. This example is fictional. The integration never guesses that split.

With a profile the forecast uses the same hourly requests per distinct
orientation. For affected orientations the request also includes global
horizontal irradiance (GHI) and diffuse horizontal irradiance (DHI).
All three values belong to the preceding hour ending at the same UTC
timestamp. Positive intervals with missing components remain gaps. A zero
tilted forecast stays zero.

The calculation follows the [Open-Meteo tilted irradiance assumptions](https://open-meteo.com/en/docs).
For tilt β the sky contribution is DHI × (1 + cos β) / 2. The reflected
ground contribution is 0.2 × GHI × (1 − cos β) / 2. Both are bounded by the
available tilted irradiance. The remaining direct component is weighted by
front-side incidence at twelve five-minute midpoints using the selected
forecast location. This estimates the effect of the moving sun within
one hour. If none of the midpoints faces daylight, any residual beam is
retained. Sky shading uses an isotropic sky weighted by the panel angle.
The local horizon correction leaves the ground reflection unchanged.

This changes both the irradiance sensors and the energy forecast.
The optional [module temperature correction](FORECAST_SENSORS.md#electrical-production)
uses each plane's shaded irradiance. When enabled, specify the remaining
losses excluding temperature and shade. Losses apply once to electrical yield. The inverter
limit applies once to the sum of all active planes. The Energy dashboard
uses the same adjusted series. Neither row weights nor the number of
profile samples create new sensors.

This geometric model treats obstacles as opaque down to the horizon.
Gaps below branches, seasonal foliage, bypass diodes, string mismatch
and the actual timing of clouds within each hour require measurement.
Prefer comparing the shape and timing of clear-day production before
calibrating losses. Revisit the profile after installation or site changes.
