from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from data_engine.core.config import get_data_engine_settings  # noqa: E402
from data_engine.core.contracts import ExecutionMode  # noqa: E402
from data_engine.core.registry import SOURCE_DEFINITIONS  # noqa: E402
from data_engine.features.feature_registry import FEATURE_REGISTRY  # noqa: E402
from data_engine.geospatial.boundary_loader import BoundaryLoader  # noqa: E402
from data_engine.pipelines.historical_backfill import run_historical_backfill  # noqa: E402
from data_engine.pipelines.regional_feature_pipeline import run_regional_feature_pipeline  # noqa: E402
from data_engine.pipelines.runner import execute_connector  # noqa: E402
from data_engine.pipelines.viirs_feature_pipeline import run_viirs_feature_pipeline  # noqa: E402
from data_engine.scheduler import start_scheduler_worker  # noqa: E402


def _parse_date(val: str | None) -> date | None:
    return date.fromisoformat(val) if val else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SHADOWGDP Data Engine CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list-sources", help="List registered external data sources")

    run_p = sub.add_parser("run", help="Run a single ingestion connector")
    run_p.add_argument("--source", required=True, choices=sorted(SOURCE_DEFINITIONS.keys()))
    run_p.add_argument("--dataset", default=None)
    run_p.add_argument("--start-date", default=None)
    run_p.add_argument("--end-date", default=None)
    run_p.add_argument("--limit", type=int, default=1)
    run_p.add_argument("--no-db", action="store_true")

    bf_p = sub.add_parser("backfill", help="Run chunked historical backfill")
    bf_p.add_argument("--source", required=True, choices=sorted(SOURCE_DEFINITIONS.keys()))
    bf_p.add_argument("--start-date", required=True)
    bf_p.add_argument("--end-date", required=True)
    bf_p.add_argument("--dataset", default=None)
    bf_p.add_argument("--limit-per-chunk", type=int, default=2)
    bf_p.add_argument("--no-db", action="store_true")

    sub.add_parser("scheduler", help="Start standalone APScheduler ingestion worker")

    # Milestone 3: Geography commands
    geo_p = sub.add_parser("geography", help="Boundary ingestion & validation")
    geo_sub = geo_p.add_subparsers(dest="geo_cmd", required=True)
    imp_p = geo_sub.add_parser("import-boundaries", help="Import India & Tamil Nadu boundaries")
    imp_p.add_argument("--source", default="geoboundaries_tn_pilot")
    imp_p.add_argument("--full-res", action="store_true")
    imp_p.add_argument("--dry-run", action="store_true")
    imp_p.add_argument("--no-db", action="store_true")
    geo_sub.add_parser("validate-boundaries", help="Validate locally stored boundary GeoJSON")

    # Milestone 3: Geospatial commands
    gs_p = sub.add_parser("geospatial", help="VIIRS raster & district aggregation")
    gs_sub = gs_p.add_subparsers(dest="gs_cmd", required=True)
    viirs_p = gs_sub.add_parser("process-viirs", help="Process NASA VIIRS over target region")
    viirs_p.add_argument("--start-date", required=True)
    viirs_p.add_argument("--end-date", required=True)
    viirs_p.add_argument("--region", default="TN")
    viirs_p.add_argument("--dry-run", action="store_true")
    viirs_p.add_argument("--no-db", action="store_true")

    # Milestone 3: Feature engineering commands
    feat_p = sub.add_parser("features", help="Feature registry, generation & quality reports")
    feat_sub = feat_p.add_subparsers(dest="feat_cmd", required=True)
    fb_p = feat_sub.add_parser("build", help="Build aligned versioned features")
    fb_p.add_argument("--region", default="TN")
    fb_p.add_argument("--period", default="monthly")
    fb_p.add_argument("--as-of", default=None)
    fb_p.add_argument("--dry-run", action="store_true")
    fb_p.add_argument("--no-db", action="store_true")
    fv_p = feat_sub.add_parser("validate", help="Validate generated features")
    fv_p.add_argument("--region", default="TN")
    fr_p = feat_sub.add_parser("report", help="Generate feature & quality summary report")
    fr_p.add_argument("--region", default="TN")

    args = parser.parse_args(argv)
    settings = get_data_engine_settings()

    if args.command == "list-sources":
        for code, defn in SOURCE_DEFINITIONS.items():
            print(f"{code}: {defn.source_name} [{defn.access_method}] -> datasets={list(defn.datasets)}")
        return 0

    if args.command == "scheduler":
        start_scheduler_worker()
        return 0

    db_session = None
    if not getattr(args, "no_db", False) and args.command in {"run", "backfill", "geography", "geospatial", "features"}:
        if getattr(args, "geo_cmd", None) != "validate-boundaries" and getattr(args, "feat_cmd", None) not in {"validate", "report"}:
            engine = create_engine(settings.database_url, pool_pre_ping=True)
            SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
            db_session = SessionLocal()

    try:
        if args.command == "run":
            result = execute_connector(
                args.source,
                mode=ExecutionMode.MANUAL,
                start_date=_parse_date(args.start_date),
                end_date=_parse_date(args.end_date),
                dataset_code=args.dataset,
                limit=args.limit,
                settings=settings,
                db=db_session,
            )
            print(json.dumps(result.model_dump(mode="json"), indent=2))
            return 0 if result.status in {"completed", "partial"} else 1

        if args.command == "backfill":
            results = run_historical_backfill(
                args.source,
                start_date=date.fromisoformat(args.start_date),
                end_date=date.fromisoformat(args.end_date),
                dataset_code=args.dataset,
                limit_per_chunk=args.limit_per_chunk,
                settings=settings,
                db=db_session,
            )
            print(json.dumps([r.model_dump(mode="json") for r in results], indent=2))
            return 0

        if args.command == "geography":
            loader = BoundaryLoader(settings=settings, db=db_session)
            if args.geo_cmd == "import-boundaries":
                report = loader.import_geoboundaries_pilot(
                    simplified=not args.full_res,
                    dry_run=args.dry_run,
                )
                print(
                    json.dumps(
                        {
                            "dataset_name": report.dataset_name,
                            "source_name": report.source_name,
                            "vintage": report.vintage,
                            "license": report.license,
                            "dry_run": report.dry_run,
                            "total_features": report.total_features,
                            "accepted": report.accepted,
                            "repaired": report.repaired,
                            "rejected": report.rejected,
                            "skipped": report.skipped,
                            "storage_geojson_path": report.storage_geojson_path,
                        },
                        indent=2,
                    )
                )
                return 0
            if args.geo_cmd == "validate-boundaries":
                gj_path = settings.storage_root_path / "processed" / "boundaries" / "tamil_nadu_pilot_boundaries.geojson"
                if not gj_path.exists():
                    print(json.dumps({"status": "missing", "message": "No imported boundary file found."}))
                    return 1
                data = json.loads(gj_path.read_text(encoding="utf-8"))
                print(json.dumps({"status": "valid", "features_count": len(data.get("features", [])), "metadata": data.get("metadata")}, indent=2))
                return 0

        if args.command == "geospatial" and args.gs_cmd == "process-viirs":
            res = run_viirs_feature_pipeline(
                start_date=date.fromisoformat(args.start_date),
                end_date=date.fromisoformat(args.end_date),
                settings=settings,
                db=db_session,
                dry_run=args.dry_run,
            )
            print(json.dumps(res, indent=2))
            return 0 if res.get("status") != "failed" else 1

        if args.command == "features":
            if args.feat_cmd == "build":
                res = run_regional_feature_pipeline(
                    region=args.region,
                    as_of_date=_parse_date(args.as_of),
                    settings=settings,
                    db=db_session,
                    dry_run=args.dry_run,
                )
                print(json.dumps(res, indent=2))
                return 0
            if args.feat_cmd in {"validate", "report"}:
                feat_dir = settings.storage_root_path / "processed" / "features"
                counts: dict[str, int] = {}
                quality_counts: dict[str, int] = {}
                if feat_dir.exists():
                    for fpath in feat_dir.glob("*.jsonl"):
                        for line in fpath.read_text(encoding="utf-8").splitlines():
                            if not line.strip():
                                continue
                            row = json.loads(line)
                            fc = row.get("feature_code", "unknown")
                            qs = row.get("quality_status", "NOT_EVALUATED")
                            counts[fc] = counts.get(fc, 0) + 1
                            quality_counts[qs] = quality_counts.get(qs, 0) + 1
                print(
                    json.dumps(
                        {
                            "region": args.region,
                            "registered_definitions": len(FEATURE_REGISTRY),
                            "observations_by_feature": counts,
                            "quality_summary": quality_counts,
                        },
                        indent=2,
                    )
                )
                return 0
    finally:
        if db_session is not None:
            db_session.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
