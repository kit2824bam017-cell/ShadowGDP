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
from data_engine.pipelines.historical_backfill import run_historical_backfill  # noqa: E402
from data_engine.pipelines.runner import execute_connector  # noqa: E402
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
    run_p.add_argument("--no-db", action="store_true", help="Write raw/processed artifacts without PostgreSQL persistence")

    bf_p = sub.add_parser("backfill", help="Run chunked historical backfill")
    bf_p.add_argument("--source", required=True, choices=sorted(SOURCE_DEFINITIONS.keys()))
    bf_p.add_argument("--start-date", required=True)
    bf_p.add_argument("--end-date", required=True)
    bf_p.add_argument("--dataset", default=None)
    bf_p.add_argument("--limit-per-chunk", type=int, default=2)
    bf_p.add_argument("--no-db", action="store_true")

    sub.add_parser("scheduler", help="Start standalone APScheduler ingestion worker")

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
    if not getattr(args, "no_db", False):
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
    finally:
        if db_session is not None:
            db_session.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
