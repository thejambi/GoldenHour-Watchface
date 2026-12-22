# Publishing

Published: https://apps.rePebble.com/040731da05684c308b2c1fa5
(first released 2026-12-22)
Source: https://github.com/thejambi/GoldenHour-Watchface

To release an update, bump `version` in `package.json`, push, then:

```bash
pebble clean && pebble build && pebble publish --non-interactive --no-gif-all-platforms --is-published --release-notes "What changed."
```

- The banner has no CLI flag: upload `banner_720x320.png` in the dashboard.
- Leave `--screenshots` off unless they changed. Publishing appends screenshots, it does not replace them.
- Icons and banner: `python3 tools/make_store_art.py`. Screenshots are plain
  `pebble screenshot` captures.
