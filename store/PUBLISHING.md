# Publishing

Not published yet. Push the repo first: the source URL is part of the listing.

```bash
pebble clean && pebble build && pebble publish --non-interactive --no-gif-all-platforms --is-published --name "Golden Hour" --version 1.0.0 --description "$(cat store/description.txt)" --source "https://github.com/thejambi/GoldenHour-Watchface" --icon-small store/icon_small_48.png --icon-large store/icon_large_144.png --screenshots store/screenshots/*.png --release-notes "First release."
```

- The banner has no CLI flag: upload `banner_720x320.png` in the dashboard.
- Updates: bump `version` in `package.json`, and leave `--screenshots` off
  unless they changed. Publishing appends screenshots, it does not replace them.
- Icons and banner: `python3 tools/make_store_art.py`. Screenshots are plain
  `pebble screenshot` captures.
