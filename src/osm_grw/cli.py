"""Command line entry point for OSM-GRW."""

from __future__ import annotations

import argparse
import json
import sys

from . import config as cfgmod
from . import publish, resolve, run, validate
from .utils import RunState, get_logger


def _add_common(parser):
    parser.add_argument(
        "--config",
        help="Path to a YAML file that overrides config/defaults.yml",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="osm-grw",
        description="Measure utility-scale solar capacity from OSM and PlanetScope imagery.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run the pipeline for one quarter")
    _add_common(run_parser)
    run_parser.add_argument(
        "--quarter",
        default="latest",
        help="Quarter such as 2026q3, or 'latest' (default)",
    )
    run_parser.add_argument("--force", action="store_true", help="Rerun completed stages")
    run_parser.add_argument("--dry-run", action="store_true", help="Resolve inputs only")
    run_parser.add_argument("--skip-checks", action="store_true", help="Publish despite failed gates")
    run_parser.add_argument(
        "--keep-intermediates",
        action="store_true",
        help="Keep imagery, crops and predictions after publishing",
    )
    run_parser.add_argument(
        "--max-quads",
        type=int,
        default=None,
        help="Optional cap on Planet quads (trial/debug)",
    )
    run_parser.add_argument(
        "--max-crops",
        type=int,
        default=None,
        help="Optional cap on crops (trial/debug)",
    )

    status_parser = subparsers.add_parser("status", help="Show run history")
    _add_common(status_parser)

    validate_parser = subparsers.add_parser("validate", help="Re-run gates for an existing quarter")
    _add_common(validate_parser)
    validate_parser.add_argument("--quarter", required=True)

    publish_parser = subparsers.add_parser("publish", help="Republish an existing quarter")
    _add_common(publish_parser)
    publish_parser.add_argument("--quarter", required=True)

    site_parser = subparsers.add_parser("site", help="Build website data from outputs")
    _add_common(site_parser)
    site_parser.add_argument(
        "--quarter",
        default="latest",
        help="Quarter such as 2026q3, or 'latest' (default)",
    )

    return parser


def _context(cfg: dict, quarter_value: str, skip_checks: bool = False):
    year, qnum = resolve.resolve_quarter(quarter_value)
    label = resolve.quarter_label(year, qnum)
    run_path = cfgmod.run_dir(cfg, label)
    if not run_path.exists():
        raise SystemExit(f"No run found for {label} at {run_path}")
    ctx = run.Context(
        cfg=cfg,
        quarter=label,
        run_dir=run_path,
        state=RunState(run_path),
        log=get_logger(),
        skip_checks=skip_checks,
    )
    ctx.quarter_tuple = (year, qnum)
    return ctx


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    cfgmod.load_env()

    overrides = {}
    if getattr(args, "max_quads", None) is not None:
        overrides.setdefault("planet", {})["max_quads"] = args.max_quads
    if getattr(args, "max_crops", None) is not None:
        overrides.setdefault("crop", {})["max_crops"] = args.max_crops
    cfg = cfgmod.load_config(getattr(args, "config", None), overrides=overrides or None)

    try:
        if args.command == "run":
            run.run_pipeline(
                cfg,
                quarter_arg=args.quarter,
                force=args.force,
                dry_run=args.dry_run,
                skip_checks=args.skip_checks,
                keep_intermediates=args.keep_intermediates,
            )
            return 0
        if args.command == "status":
            print(json.dumps(run.status(cfg), indent=2))
            return 0
        if args.command == "validate":
            ctx = _context(cfg, args.quarter, skip_checks=True)
            report = validate.collect(ctx)
            print(json.dumps(report, indent=2))
            return 0 if report["passed"] else 1
        if args.command == "publish":
            ctx = _context(cfg, args.quarter)
            print(json.dumps(publish.run(ctx), indent=2))
            return 0
        if args.command == "site":
            from . import site

            print(json.dumps(site.build(cfg, args.quarter), indent=2))
            return 0
    except resolve.QuarterNotPublished as exc:
        print(str(exc), file=sys.stderr)
        return resolve.QuarterNotPublished.exit_code
    except KeyboardInterrupt:
        print("Interrupted", file=sys.stderr)
        return 130
    except Exception as exc:  # noqa: BLE001 - surface a readable CLI error
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
