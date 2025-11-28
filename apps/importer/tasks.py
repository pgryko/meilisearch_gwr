"""
Celery tasks for GWR data import.

Tasks will be implemented in Phase 3 (TDD).
"""

from celery import shared_task


@shared_task
def full_gwr_sync():
    """
    Full GWR synchronization task.

    Downloads the latest GWR data, imports to PostgreSQL,
    and indexes to Meilisearch.
    """
    # Placeholder - will be implemented in Phase 3
    pass
