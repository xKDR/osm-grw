"""Stage 5: run the upstream GRW solar model on each crop, resumably."""

from __future__ import annotations

import subprocess
import sys

from . import config as cfgmod
from .utils import ensure_dir


def prediction_name(crop_name: str) -> str:
    """Mirror the naming rule in upstream inference_solar.py."""
    return crop_name.replace(".tif", "_solar.tif")


def run(ctx) -> dict:
    cfg, run_dir, log = ctx.cfg, ctx.run_dir, ctx.log
    upstream = cfgmod.root_path(cfg, "paths.upstream_dir")
    script = upstream / "inference_solar.py"
    model = upstream / cfgmod.get(cfg, "inference.model_relative_path")
    if not script.exists():
        raise RuntimeError(f"Upstream inference script missing: {script}")
    if not model.exists():
        raise RuntimeError(f"Model checkpoint missing: {model}")

    crop_dir = run_dir / "crops"
    crops = sorted(
        path for path in crop_dir.iterdir() if path.suffix.lower() in (".tif", ".tiff")
    )
    if not crops:
        raise RuntimeError(f"No crops found in {crop_dir}")

    prediction_dir = ensure_dir(run_dir / "predictions")

    gpu = cfgmod.get(cfg, "inference.gpu", -1)
    workers = cfgmod.get(cfg, "inference.workers", 0)
    batch_size = cfgmod.get(cfg, "inference.batch_size", 2)

    done = skipped = failed = 0
    for index, crop in enumerate(crops, 1):
        expected = prediction_dir / prediction_name(crop.name)
        if expected.exists():
            skipped += 1
            continue

        command = [
            sys.executable,
            str(script),
            "--model-fn",
            str(model),
            "--input-fn",
            str(crop),
            "--output-dir",
            str(prediction_dir),
            "--batch-size",
            str(batch_size),
            "--num-workers",
            str(workers),
            "--skip",
        ]
        if gpu is not None and int(gpu) >= 0:
            command.extend(["--gpu", str(gpu)])

        log.info("Inference %d/%d: %s", index, len(crops), crop.name)
        result = subprocess.run(command, cwd=str(upstream), capture_output=True, text=True)
        if result.returncode != 0 or not expected.exists():
            failed += 1
            log.error(
                "Inference failed for %s (exit %s)\n%s",
                crop.name,
                result.returncode,
                result.stderr.strip()[-2000:],
            )
        else:
            done += 1

    if failed:
        raise RuntimeError(f"Inference failed for {failed} crops; rerun to retry")
    log.info("Inference: new=%d skipped=%d failed=%d", done, skipped, failed)
    return {"predictions": done + skipped, "new": done, "skipped": skipped}
