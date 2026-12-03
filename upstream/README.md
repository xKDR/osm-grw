# Upstream dependency

This pipeline calls the Microsoft Global Renewables Watch model and inference
script. They are not vendored into git.

- Repository: https://github.com/microsoft/global-renewables-watch
- Pinned commit used for the paper: `dc7bd33`
- Checkout location: `vendor/global-renewables-watch/`
- Model weights:
  - `solar_model.ckpt` (v1.1)
  - `wind_model.pth` (v1.1, not used by the solar pipeline)

`make setup` creates the checkout's model directory and downloads the weights.
The solar checkpoint is checked against SHA-256
`ecd76801e02f2f5e6843b6c0d6b0274c25f22af6527a72dd5515f3ea32cd72d5`.

## Local patch

Upstream `polygonize.py` only recognises `*_solar.tif` and `*_wind.tif`. The
PlanetScope tiles in this pipeline are `.tiff`, so we carry a patched copy at
`src/osm_grw/polygonize.py` that also accepts `.tiff`. The diff is limited to
filename handling and error text.

## Recreating the checkout

```bash
git clone https://github.com/microsoft/global-renewables-watch.git vendor/global-renewables-watch
cd vendor/global-renewables-watch
git checkout dc7bd33
```

Then run `make setup` from the repository root.
