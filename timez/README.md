# Timez

An offline world-clock bar plugin for [Omarchy](https://omarchy.org/).

Timez puts several clocks directly in the Omarchy bar. Its popup provides a whole-hour “time travel” slider for planning across time zones, custom labels and emoji, day-change indicators, and local UTC-offset details. It uses Python's system `zoneinfo` database, so daylight-saving changes are handled locally and no network access is needed.

## Install

From the parent directory:

```bash
omarchy plugin validate ./timez
cp -r ./timez ~/.config/omarchy/plugins/timez
omarchy-shell shell rescanPlugins
omarchy plugin enable timez
```

For a Git-hosted copy, use `omarchy plugin add <git-url> --enable` instead.

## Use

- Click the bar clocks to open or close the popup.
- Toggle it from a keybinding or terminal with `omarchy-shell shell toggle timez '{}'`.
- Move the slider from 12 hours ago to 24 hours ahead; click **Now** to reset it.
- Click **Add zone** and start typing a city, country, or IANA ID. Choose from the autocomplete list, then optionally customize its label and emoji.
- Click **×** on a row to remove it.

Autocomplete searches more than 34,000 cities worldwide plus every representative city in the system's installed IANA time-zone database. Results are ranked by name match and population, and everything works offline. The selected clocks are stored in the widget's entry in `~/.config/omarchy/shell.json`.

`timeFormat` accepts `auto`, `24h`, or `12h`. `showLabels` controls whether labels are shown in the bar; both can be changed through bar settings or directly in `shell.json`.

## Requirements

- Omarchy shell with third-party bar-widget support
- Python 3.9+ and the system time-zone database (included by default on Omarchy)

Timez makes no network requests. Its bundled city index is derived from [GeoNames](GEONAMES.md) under CC BY 4.0.
