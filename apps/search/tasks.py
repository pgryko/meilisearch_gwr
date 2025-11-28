"""
Celery tasks for Meilisearch indexing.
"""

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def reindex_all_buildings(self, batch_size: int = 5000):
    """
    Celery task to reindex all buildings in Meilisearch.

    Args:
        batch_size: Number of buildings per batch.

    Returns:
        Dict with indexing statistics.
    """
    from apps.search.services import BuildingIndexer

    logger.info("Starting full building reindex task")

    try:
        indexer = BuildingIndexer()
        indexer.ensure_index_exists()
        indexer.configure_index()

        result = indexer.reindex_all(batch_size=batch_size)

        logger.info(f"Reindex task completed: {result}")
        return result

    except Exception as exc:
        logger.exception("Reindex task failed")
        raise self.retry(exc=exc) from exc


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def index_building(self, egid: int):
    """
    Celery task to index a single building.

    Args:
        egid: Building EGID to index.

    Returns:
        Meilisearch task info.
    """
    from apps.buildings.models import Building
    from apps.search.services import BuildingIndexer

    logger.info(f"Indexing building {egid}")

    try:
        building = Building.objects.prefetch_related("entrances").get(egid=egid)
        indexer = BuildingIndexer()
        result = indexer.index_building(building)

        logger.info(f"Building {egid} indexed: {result}")
        return result

    except Building.DoesNotExist:
        logger.warning(f"Building {egid} not found, skipping index")
        return {"status": "not_found"}
    except Exception as exc:
        logger.exception(f"Failed to index building {egid}")
        raise self.retry(exc=exc) from exc


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def delete_building_from_index(self, egid: int):
    """
    Celery task to delete a building from the index.

    Args:
        egid: Building EGID to delete.

    Returns:
        Meilisearch task info.
    """
    from apps.search.services import BuildingIndexer

    logger.info(f"Deleting building {egid} from index")

    try:
        indexer = BuildingIndexer()
        result = indexer.delete_building(egid)

        logger.info(f"Building {egid} deleted from index: {result}")
        return result

    except Exception as exc:
        logger.exception(f"Failed to delete building {egid} from index")
        raise self.retry(exc=exc) from exc


@shared_task
def index_buildings_batch(egids: list[int]):
    """
    Celery task to index a batch of buildings.

    Args:
        egids: List of building EGIDs to index.

    Returns:
        Dict with indexing statistics.
    """
    from apps.buildings.models import Building
    from apps.search.services import BuildingIndexer

    logger.info(f"Indexing batch of {len(egids)} buildings")

    buildings = Building.objects.prefetch_related("entrances").filter(egid__in=egids)
    indexer = BuildingIndexer()
    result = indexer.index_buildings(buildings)

    logger.info(f"Batch indexed: {result}")
    return result


@shared_task
def sync_search_index_after_import():
    """
    Celery task to sync search index after a GWR data import.

    This task is meant to be chained after the import task.
    """
    logger.info("Syncing search index after import")
    return reindex_all_buildings.delay()
