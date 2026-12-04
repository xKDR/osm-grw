# Reproducing the published results

## September 2026 quarter

```bash
make QUARTER=2026q3
```

The first run prompts for the Planet API key and saves it to `.env`.

Expected output, matching the released large-scale series:

| Quantity | Value |
|---|---|
| Large-scale solar | 130.748 GW |
| Clusters | 4,425 |

The paper and blog add CEA's 32.6 GW rooftop series when comparing with
official totals. This pipeline reports the satellite-measured large-scale
figure only.

Inputs resolved for this quarter:

- Planet mosaic: the 2026 Q3 quarterly basemap
- OSM snapshot: `india-260901.osm.pbf` (1 September 2026)
- Model: `solar_model.ckpt`, SHA-256
  `ecd76801e02f2f5e6843b6c0d6b0274c25f22af6527a72dd5515f3ea32cd72d5`

The validation gate compares the large-scale total with 130.7 GW at a 2%
tolerance.

## December 2023 calibration

The paper's calibration run checks that this pipeline reproduces the published
GRW estimate for December 2023 within 1.7%. Use:

```bash
make QUARTER=2023q4
```

Point `quarter` at the matching quarterly basemap when Planet still serves it.
If the basemap is no longer available, the calibration cannot be rerun without
archived imagery. Record the result in `runs/2023q4/report.json`.

## April 2026 point estimate

```bash
make QUARTER=2026q2
```

## Trial run

To check the environment and plumbing without downloading a full quarter:

```bash
make TRIAL=1
```

This uses `config/trial.yml`, downloads at most 10 Planet quads, and disables
the published-quarter reference gate. It is intended for a disposable copy.

## Runtime and storage

| Item | Approximate |
|---|---|
| Planet imagery downloaded | 50 GB |
| Inference | 16 hours on 32 threads, 128 GB RAM |
| Peak disk | 150 GB |

`make run` removes imagery, crops and predictions after a successful publish.
Use `--keep-intermediates` to retain them.

## Rerunning parts

```bash
make status
make validate QUARTER=2026q3
make publish QUARTER=2026q3
make run QUARTER=2026q3 FORCE=1
```

A normal rerun skips stages recorded as `done` in `runs/<quarter>/state.json`.
