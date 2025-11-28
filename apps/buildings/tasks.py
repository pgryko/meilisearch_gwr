"""
Celery tasks for GWR data import.
"""

import logging
from pathlib import Path

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def import_gwr_data(self, skip_download: bool = False, sqlite_path: str | None = None):
    """
    Celery task to import GWR data.

    Args:
        skip_download: If True, skip download and use existing SQLite file.
        sqlite_path: Path to existing SQLite file (required if skip_download=True).

    Returns:
        Dict with import results.
    """
    from apps.buildings.services.importer import GWRImportOrchestrator

    logger.info("Starting GWR import task")

    try:
        orchestrator = GWRImportOrchestrator()

        path = Path(sqlite_path) if sqlite_path else None
        result = orchestrator.run_import(skip_download=skip_download, sqlite_path=path)

        if result["success"]:
            logger.info(f"GWR import completed: {result}")
        else:
            logger.error(f"GWR import failed: {result.get('error')}")
            # Retry on failure
            raise self.retry(exc=Exception(result.get("error")))

        return result

    except Exception as exc:
        logger.exception("GWR import task failed")
        raise self.retry(exc=exc) from exc


@shared_task
def scheduled_gwr_import():
    """
    Scheduled task for daily GWR data sync.

    This task is meant to be run by Celery Beat on a schedule.
    """
    logger.info("Running scheduled GWR import")
    return import_gwr_data.delay()
