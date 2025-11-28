"""
Management command for reindexing buildings in Meilisearch.
"""

import logging
import time

from django.core.management.base import BaseCommand

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Reindex buildings in Meilisearch"

    def add_arguments(self, parser):
        parser.add_argument(
            "--batch-size",
            type=int,
            default=5000,
            help="Batch size for indexing (default: 5000)",
        )
        parser.add_argument(
            "--async",
            action="store_true",
            dest="run_async",
            help="Run as Celery task (returns immediately)",
        )
        parser.add_argument(
            "--configure-only",
            action="store_true",
            help="Only configure index settings, don't reindex",
        )
        parser.add_argument(
            "--stats",
            action="store_true",
            help="Show index statistics",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Clear all documents from index",
        )

    def handle(self, *args, **options):
        from apps.search.services import BuildingIndexer

        if options["run_async"]:
            return self._run_async(options)

        indexer = BuildingIndexer()

        if options["stats"]:
            return self._show_stats(indexer)

        if options["clear"]:
            return self._clear_index(indexer)

        # Ensure index exists
        self.stdout.write("Ensuring index exists...")
        indexer.ensure_index_exists()

        # Configure index settings
        self.stdout.write("Configuring index settings...")
        task = indexer.configure_index()
        task_uid = getattr(task, "task_uid", None) or getattr(task, "taskUid", None)
        self.stdout.write(f"Configuration task: {task_uid}")

        # Wait for configuration to complete
        if task_uid:
            self.stdout.write("Waiting for configuration to complete...")
            indexer.client.wait_for_task(task_uid)

        if options["configure_only"]:
            self.stdout.write(self.style.SUCCESS("Index configured successfully!"))
            return

        # Run full reindex
        self.stdout.write(
            f"Starting reindex with batch size {options['batch_size']}..."
        )
        start_time = time.time()

        result = indexer.reindex_all(batch_size=options["batch_size"])

        elapsed = time.time() - start_time
        self.stdout.write(
            self.style.SUCCESS(
                f"Reindex completed: {result['indexed']} buildings in {elapsed:.1f}s"
            )
        )

        # Show final stats
        self._show_stats(indexer)

    def _run_async(self, options):
        """Run reindex as Celery task."""
        from apps.search.tasks import reindex_all_buildings

        task = reindex_all_buildings.delay(batch_size=options["batch_size"])

        self.stdout.write(self.style.SUCCESS(f"Reindex task queued with ID: {task.id}"))
        self.stdout.write("Check Celery logs for progress.")

    def _show_stats(self, indexer):
        """Show index statistics."""
        try:
            stats = indexer.get_stats()
            self.stdout.write("\n--- Index Statistics ---")
            self.stdout.write(f"Documents: {stats.get('numberOfDocuments', 'N/A')}")
            self.stdout.write(f"Indexing: {stats.get('isIndexing', 'N/A')}")

            field_dist = stats.get("fieldDistribution", {})
            if field_dist:
                self.stdout.write("\nField Distribution:")
                for field, count in sorted(field_dist.items())[:10]:
                    self.stdout.write(f"  {field}: {count}")

        except Exception as e:
            self.stdout.write(self.style.WARNING(f"Could not get stats: {e}"))

    def _clear_index(self, indexer):
        """Clear all documents from index."""
        self.stdout.write("Clearing all documents from index...")

        confirm = input(
            "Are you sure? This will delete all indexed documents. (yes/no): "
        )
        if confirm.lower() != "yes":
            self.stdout.write("Cancelled.")
            return

        task = indexer.delete_all()
        task_uid = getattr(task, "task_uid", None) or getattr(task, "taskUid", None)
        self.stdout.write(f"Delete task: {task_uid}")

        if task_uid:
            indexer.client.wait_for_task(task_uid)

        self.stdout.write(self.style.SUCCESS("Index cleared!"))
