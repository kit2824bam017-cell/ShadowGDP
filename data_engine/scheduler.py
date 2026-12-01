from __future__ import annotations

import logging
import signal
import time

from apscheduler.schedulers.background import BackgroundScheduler

from data_engine.core.config import get_data_engine_settings
from data_engine.core.logging import get_ingestion_logger
from data_engine.pipelines.incremental import run_incremental_ingestion

logger = get_ingestion_logger("data_engine.scheduler")


def start_scheduler_worker() -> None:
    """Run the standalone APScheduler worker for periodic source monitoring."""
    settings = get_data_engine_settings()
    scheduler = BackgroundScheduler(timezone=settings.scheduler_timezone)

    if settings.viirs_enabled:
        scheduler.add_job(
            lambda: run_incremental_ingestion("nasa_viirs", limit=1, settings=settings),
            "interval",
            hours=6,
            id="poll_nasa_viirs",
            max_instances=1,
            coalesce=True,
        )
    if settings.cea_enabled:
        scheduler.add_job(
            lambda: run_incremental_ingestion("cea", limit=2, settings=settings),
            "interval",
            hours=6,
            id="poll_cea",
            max_instances=1,
            coalesce=True,
        )
    if settings.mospi_enabled:
        scheduler.add_job(
            lambda: run_incremental_ingestion("mospi", limit=2, settings=settings),
            "interval",
            hours=12,
            id="poll_mospi",
            max_instances=1,
            coalesce=True,
        )
    if settings.ports_enabled:
        scheduler.add_job(
            lambda: run_incremental_ingestion("ports", limit=2, settings=settings),
            "interval",
            hours=12,
            id="poll_ports",
            max_instances=1,
            coalesce=True,
        )

    scheduler.start()
    logger.info(
        "SHADOWGDP ingestion scheduler started (%d jobs, tz=%s)",
        len(scheduler.get_jobs()),
        settings.scheduler_timezone,
    )

    stopping = False

    def _handle_signal(signum, _frame):
        nonlocal stopping
        logger.info("Received signal %s; shutting down scheduler...", signum)
        stopping = True

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    try:
        while not stopping:
            time.sleep(1.0)
    finally:
        scheduler.shutdown(wait=True)
        logger.info("Scheduler stopped cleanly.")
