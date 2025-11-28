"""
Management command for importing GWR data.
"""

import logging
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Import GWR (Swiss Federal Building Registry) data"

    def add_arguments(self, parser):
        parser.add_argument(
            "--sqlite-path",
            type=str,
            help="Path to existing SQLite database file (skips download)",
        )
        parser.add_argument(
            "--url",
            type=str,
            help="Custom download URL (default: official GWR source)",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=10000,
            help="Batch size for database operations (default: 10000)",
        )
        parser.add_argument(
            "--no-cleanup",
            action="store_true",
            help="Don't clean up temporary files after import",
        )
        parser.add_argument(
            "--work-dir",
            type=str,
            help="Working directory for downloads and extraction",
        )
        parser.add_argument(
            "--codes-only",
            action="store_true",
            help="Only import code reference table",
        )
        parser.add_argument(
            "--async",
            action="store_true",
            dest="run_async",
            help="Run import as Celery task (returns immediately)",
        )
        parser.add_argument(
            "--slow",
            action="store_true",
            help="Use slow ORM-based loader instead of fast COPY loader",
        )

    def handle(self, *args, **options):
        from apps.buildings.services.importer import (
            GWRImportOrchestrator,
        )

        if options["run_async"]:
            return self._run_async(options)

        self.stdout.write("Starting GWR data import...")

        # Determine paths
        sqlite_path = Path(options["sqlite_path"]) if options["sqlite_path"] else None
        skip_download = sqlite_path is not None

        if sqlite_path and not sqlite_path.exists():
            raise CommandError(f"SQLite file not found: {sqlite_path}")

        # Configure orchestrator
        kwargs = {
            "batch_size": options["batch_size"],
            "cleanup": not options["no_cleanup"],
            "use_fast_loader": not options["slow"],
        }

        if options["work_dir"]:
            kwargs["work_dir"] = Path(options["work_dir"])

        if options["url"]:
            kwargs["url"] = options["url"]

        if options["codes_only"]:
            return self._import_codes_only(sqlite_path, options)

        # Run full import
        orchestrator = GWRImportOrchestrator(**kwargs)
        result = orchestrator.run_import(
            skip_download=skip_download, sqlite_path=sqlite_path
        )

        if result["success"]:
            self._print_results(result)
            self.stdout.write(self.style.SUCCESS("Import completed successfully!"))
        else:
            self.stdout.write(self.style.ERROR(f"Import failed: {result.get('error')}"))
            raise CommandError(result.get("error"))

    def _run_async(self, options):
        """Run import as Celery task."""
        from apps.buildings.tasks import import_gwr_data

        sqlite_path = options.get("sqlite_path")
        skip_download = sqlite_path is not None

        task = import_gwr_data.delay(
            skip_download=skip_download, sqlite_path=sqlite_path
        )

        self.stdout.write(self.style.SUCCESS(f"Import task queued with ID: {task.id}"))
        self.stdout.write("Check Celery logs for progress.")

    def _import_codes_only(self, sqlite_path: Path | None, options: dict):
        """Import only the codes reference table."""
        from apps.buildings.services.importer import (
            GWRDownloader,
            GWRExtractor,
            GWRLoader,
            GWRParser,
        )

        if not sqlite_path:
            # Download and extract
            work_dir = (
                Path(options["work_dir"])
                if options["work_dir"]
                else Path("/tmp/gwr_import")
            )

            self.stdout.write("Downloading GWR data...")
            downloader = GWRDownloader(
                download_dir=work_dir / "downloads",
                url=options["url"] if options["url"] else None,
            )
            zip_path = downloader.download()

            self.stdout.write("Extracting...")
            extractor = GWRExtractor()
            sqlite_path = extractor.extract(zip_path, work_dir / "extracted")

        self.stdout.write("Loading codes...")
        loader = GWRLoader(batch_size=options["batch_size"])

        with GWRParser(sqlite_path) as parser:
            codes = list(parser.iter_codes())
            result = loader.load_codes(codes)

        self.stdout.write(
            f"Codes: {result['created']} created, {result['updated']} updated"
        )
        self.stdout.write(self.style.SUCCESS("Codes import completed!"))

    def _print_results(self, result: dict):
        """Print import results."""
        self.stdout.write("\n--- Import Results ---")

        for entity in ["codes", "buildings", "entrances", "dwellings"]:
            stats = result.get(entity, {})
            created = stats.get("created", 0)
            updated = stats.get("updated", 0)
            errors = stats.get("errors", 0)
            self.stdout.write(
                f"{entity.capitalize()}: {created} created, {updated} updated, {errors} errors"
            )
