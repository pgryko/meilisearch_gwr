"""
GWR data import services.

Downloads, extracts, parses, and loads Swiss Federal Building Registry data.
"""

import logging
import sqlite3
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import httpx

from apps.geodata.transforms import is_valid_lv95, lv95_to_wgs84

logger = logging.getLogger(__name__)


def _escape_csv_value(value) -> str:
    """Escape a value for PostgreSQL COPY CSV format."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "t" if value else "f"
    if isinstance(value, (int, float, Decimal)):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    # Escape strings - double quotes need to be escaped
    s = str(value)
    if '"' in s or "," in s or "\n" in s or "\r" in s:
        return '"' + s.replace('"', '""') + '"'
    return s


# Default GWR download URL
GWR_DOWNLOAD_URL = "https://public.madd.bfs.admin.ch/ch.zip"


class GWRImportError(Exception):
    """Exception raised for GWR import errors."""

    pass


@dataclass
class DownloadResult:
    """Result of a GWR download operation."""

    path: Path
    downloaded: bool
    etag: str | None = None
    size_bytes: int = 0


class GWRDownloader:
    """Downloads GWR ZIP file from the official source.

    Supports conditional downloads using ETag headers to skip re-downloading
    unchanged files.
    """

    def __init__(
        self,
        download_dir: Path,
        url: str = GWR_DOWNLOAD_URL,
        timeout: int = 600,
    ):
        self.download_dir = Path(download_dir)
        self.url = url
        self.timeout = timeout

    @property
    def _etag_path(self) -> Path:
        """Path to cached ETag file."""
        return self.download_dir / ".gwr_etag"

    @property
    def _cache_path(self) -> Path:
        """Path to cached ZIP file."""
        return self.download_dir / "gwr_latest.zip"

    def _get_cached_etag(self) -> str | None:
        """Read cached ETag if available."""
        if self._etag_path.exists():
            return self._etag_path.read_text().strip()
        return None

    def _save_etag(self, etag: str) -> None:
        """Save ETag to cache file."""
        self._etag_path.write_text(etag)

    def download(self, force: bool = False) -> DownloadResult:
        """Download the GWR ZIP file if changed.

        Uses HTTP ETag headers for conditional download. If the remote file
        hasn't changed since the last download, returns the cached file.

        Args:
            force: If True, always download regardless of ETag.

        Returns:
            DownloadResult with path, download status, and metadata.
        """
        self.download_dir.mkdir(parents=True, exist_ok=True)

        # Build conditional request headers
        headers = {}
        cached_etag = self._get_cached_etag()
        if not force and cached_etag and self._cache_path.exists():
            headers["If-None-Match"] = cached_etag
            logger.info(f"Checking for GWR updates (ETag: {cached_etag[:20]}...)")

        logger.info(f"Requesting GWR data from {self.url}")

        with httpx.stream(
            "GET",
            self.url,
            headers=headers,
            timeout=self.timeout,
            follow_redirects=True,
        ) as response:
            # Handle 304 Not Modified
            if response.status_code == 304:
                logger.info("GWR data unchanged (ETag match) - using cached file")
                return DownloadResult(
                    path=self._cache_path,
                    downloaded=False,
                    etag=cached_etag,
                    size_bytes=self._cache_path.stat().st_size
                    if self._cache_path.exists()
                    else 0,
                )

            response.raise_for_status()

            total_size = int(response.headers.get("content-length", 0))
            downloaded = 0

            # Download to temp file first for atomic operation
            temp_path = self._cache_path.with_suffix(".tmp")

            with open(temp_path, "wb") as f:
                for chunk in response.iter_bytes(chunk_size=8192):
                    f.write(chunk)
                    downloaded += len(chunk)

                    if total_size > 0:
                        progress = (downloaded / total_size) * 100
                        if downloaded % (10 * 1024 * 1024) == 0:  # Log every 10MB
                            logger.info(f"Download progress: {progress:.1f}%")

            # Atomic rename
            temp_path.rename(self._cache_path)

            # Save ETag for future conditional requests
            new_etag = response.headers.get("etag")
            if new_etag:
                self._save_etag(new_etag)
                logger.info(f"Saved new ETag: {new_etag[:20]}...")

            logger.info(
                f"Downloaded {downloaded / (1024 * 1024):.1f} MB to {self._cache_path}"
            )

            return DownloadResult(
                path=self._cache_path,
                downloaded=True,
                etag=new_etag,
                size_bytes=downloaded,
            )


class GWRExtractor:
    """Extracts SQLite database from GWR ZIP file."""

    def extract(self, zip_path: Path, extract_dir: Path) -> Path:
        """Extract the SQLite database from the ZIP file.

        Args:
            zip_path: Path to the GWR ZIP file.
            extract_dir: Directory to extract files to.

        Returns:
            Path to the extracted SQLite database.

        Raises:
            GWRImportError: If no SQLite file is found in the archive.
        """
        extract_dir = Path(extract_dir)
        extract_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"Extracting {zip_path}")

        with zipfile.ZipFile(zip_path, "r") as zf:
            # Find SQLite file in archive
            sqlite_files = [
                name
                for name in zf.namelist()
                if name.endswith(".sqlite") or name.endswith(".db")
            ]

            if not sqlite_files:
                raise GWRImportError(f"No SQLite database found in {zip_path}")

            # Extract the SQLite file
            sqlite_name = sqlite_files[0]
            zf.extract(sqlite_name, extract_dir)

            sqlite_path = extract_dir / sqlite_name
            logger.info(f"Extracted SQLite database to {sqlite_path}")

            return sqlite_path


class GWRParser:
    """Parses GWR SQLite database and yields records."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self._conn = None

    @property
    def conn(self) -> sqlite3.Connection:
        """Get or create database connection."""
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path)
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def close(self):
        """Close database connection."""
        if self._conn:
            self._conn.close()
            self._conn = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def iter_buildings(self) -> Iterator[dict]:
        """Iterate over building records.

        Yields:
            Dict with building data ready for Django model.
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM building")

        for row in cursor:
            yield self._parse_building(row)

    def iter_buildings_batched(self, batch_size: int = 1000) -> Iterator[list[dict]]:
        """Iterate over buildings in batches.

        Args:
            batch_size: Number of buildings per batch.

        Yields:
            List of building dicts.
        """
        batch = []
        for building in self.iter_buildings():
            batch.append(building)
            if len(batch) >= batch_size:
                yield batch
                batch = []
        if batch:
            yield batch

    def iter_entrances(self) -> Iterator[dict]:
        """Iterate over entrance records."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM entrance")

        for row in cursor:
            yield self._parse_entrance(row)

    def iter_entrances_batched(self, batch_size: int = 1000) -> Iterator[list[dict]]:
        """Iterate over entrances in batches."""
        batch = []
        for entrance in self.iter_entrances():
            batch.append(entrance)
            if len(batch) >= batch_size:
                yield batch
                batch = []
        if batch:
            yield batch

    def iter_dwellings(self) -> Iterator[dict]:
        """Iterate over dwelling records."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM dwelling")

        for row in cursor:
            yield self._parse_dwelling(row)

    def iter_dwellings_batched(self, batch_size: int = 1000) -> Iterator[list[dict]]:
        """Iterate over dwellings in batches."""
        batch = []
        for dwelling in self.iter_dwellings():
            batch.append(dwelling)
            if len(batch) >= batch_size:
                yield batch
                batch = []
        if batch:
            yield batch

    def iter_codes(self) -> Iterator[dict]:
        """Iterate over code reference records."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM codes")

        for row in cursor:
            yield self._parse_code(row)

    def _parse_building(self, row: sqlite3.Row) -> dict:
        """Parse a building row into a dict."""
        # Parse coordinates
        coord_east = self._parse_decimal(row["GKODE"])
        coord_north = self._parse_decimal(row["GKODN"])

        # Transform to WGS84 if valid LV95 coordinates
        longitude = None
        latitude = None
        if coord_east and coord_north:
            east_float = float(coord_east)
            north_float = float(coord_north)
            if is_valid_lv95(east_float, north_float):
                longitude, latitude = lv95_to_wgs84(east_float, north_float)

        return {
            "egid": row["EGID"],
            "canton": row["GDEKT"],
            "municipality_id": row["GGDENR"],
            "municipality_name": row["GGDENAME"],
            "egrid": row["EGRID"] if row["EGRID"] else None,
            "coord_east_lv95": coord_east,
            "coord_north_lv95": coord_north,
            "longitude": longitude,
            "latitude": latitude,
            "status_code": self._parse_int(row["GSTAT"]),
            "category_code": self._parse_int(row["GKAT"]),
            "class_code": self._parse_int(row["GKLAS"]),
            "construction_year": self._parse_int(row["GBAUJ"]),
            "construction_month": self._parse_int(row["GBAUM"]),
            "construction_period_code": self._parse_int(row["GBAUP"]),
            "demolition_year": self._parse_int(row["GABBJ"]),
            "area_m2": self._parse_int(row["GAREA"]),
            "volume_m3": self._parse_int(row["GVOL"]),
            "floors": self._parse_int(row["GASTW"]),
            "dwelling_count": self._parse_int(row["GANZWHG"]),
            "heating_system_1_code": self._parse_int(row["GWAERZH1"]),
            "energy_source_1_code": self._parse_int(row["GENH1"]),
            "heating_system_2_code": self._parse_int(row["GWAERZH2"]),
            "energy_source_2_code": self._parse_int(row["GENH2"]),
            "hot_water_system_1_code": self._parse_int(row["GWAERZW1"]),
            "hot_water_energy_1_code": self._parse_int(row["GENW1"]),
            "export_date": self._parse_date(row["GEXPDAT"]),
        }

    def _parse_entrance(self, row: sqlite3.Row) -> dict:
        """Parse an entrance row into a dict."""
        # Parse entrance coordinates if present
        coord_east = self._parse_decimal(row["DKODE"])
        coord_north = self._parse_decimal(row["DKODN"])

        longitude = None
        latitude = None
        if coord_east and coord_north:
            east_float = float(coord_east)
            north_float = float(coord_north)
            if is_valid_lv95(east_float, north_float):
                longitude, latitude = lv95_to_wgs84(east_float, north_float)

        return {
            "egid": row["EGID"],
            "edid": row["EDID"],
            "egaid": self._parse_int(row["EGAID"]),
            "house_number": row["DEINR"],
            "street_name": row["STRNAME"],
            "street_name_short": row["STRNAMK"],
            "postal_code": row["DPLZ4"],
            "postal_locality": row["DPLZNAME"],
            "coord_east_lv95": coord_east,
            "coord_north_lv95": coord_north,
            "longitude": longitude,
            "latitude": latitude,
            "is_official_address": bool(row["DOFFADR"]),
            "export_date": self._parse_date(row["DEXPDAT"]),
        }

    def _parse_dwelling(self, row: sqlite3.Row) -> dict:
        """Parse a dwelling row into a dict."""
        return {
            "egid": row["EGID"],
            "ewid": row["EWID"],
            "edid": self._parse_int(row["EDID"]),
            "dwelling_number": row["WHGNR"],
            "physical_dwelling_number": row["WEINR"],
            "floor_code": self._parse_int(row["WSTWK"]),
            "status_code": row["WSTAT"],
            "area_m2": self._parse_int(row["WAREA"]),
            "room_count": self._parse_int(row["WAZIM"]),
            "kitchen_type_code": self._parse_int(row["WKCHE"]),
            "construction_year": self._parse_int(row["WBAUJ"]),
            "demolition_year": self._parse_int(row["WABBJ"]),
            "is_multi_dwelling": bool(row["WMEHRG"])
            if row["WMEHRG"] is not None
            else None,
            "export_date": self._parse_date(row["WEXPDAT"]),
        }

    def _parse_code(self, row: sqlite3.Row) -> dict:
        """Parse a code row into a dict."""
        return {
            "code_type": row["CMERKM"],
            "code_value": row["CECODID"],
            "description_de": row["CODTXTLD"],
            "description_short_de": row["CODTXTKD"],
            "description_fr": row["CODTXTLF"],
            "description_short_fr": row["CODTXTKF"],
            "description_it": row["CODTXTLI"],
            "description_short_it": row["CODTXTKI"],
        }

    @staticmethod
    def _parse_decimal(value) -> Decimal | None:
        """Parse a value to Decimal."""
        if value is None or value == "":
            return None
        try:
            return Decimal(str(value))
        except (InvalidOperation, ValueError):
            return None

    @staticmethod
    def _parse_int(value) -> int | None:
        """Parse a value to int."""
        if value is None or value == "":
            return None
        try:
            return int(value)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _parse_date(value) -> date | None:
        """Parse a date string (YYYY-MM-DD)."""
        if value is None or value == "":
            return None
        try:
            return datetime.strptime(str(value), "%Y-%m-%d").date()
        except ValueError:
            return None


@dataclass
class LoadResult:
    """Result of a load operation."""

    created: int = 0
    updated: int = 0
    errors: int = 0
    error_details: list = field(default_factory=list)


class GWRLoader:
    """Loads parsed GWR data into Django models."""

    def __init__(self, batch_size: int = 1000):
        self.batch_size = batch_size

    def load_buildings(self, buildings: list[dict]) -> dict:
        """Load buildings into the database using upsert.

        Args:
            buildings: List of building dicts from parser.

        Returns:
            Dict with created, updated, errors counts.
        """
        from apps.buildings.models import Building

        result = LoadResult()

        # Get existing EGIDs
        egids = [b["egid"] for b in buildings]
        existing = set(
            Building.objects.filter(egid__in=egids).values_list("egid", flat=True)
        )

        to_create = []
        to_update = []

        for data in buildings:
            try:
                if data["egid"] in existing:
                    to_update.append(Building(pk=data["egid"], **data))
                else:
                    to_create.append(Building(**data))
            except Exception as e:
                result.errors += 1
                result.error_details.append(f"Building {data.get('egid')}: {e}")

        # Bulk create new buildings (ignore conflicts for race conditions)
        if to_create:
            Building.objects.bulk_create(
                to_create, batch_size=self.batch_size, ignore_conflicts=True
            )
            result.created = len(to_create)

        # Bulk update existing buildings
        if to_update:
            update_fields = [
                "canton",
                "municipality_id",
                "municipality_name",
                "egrid",
                "coord_east_lv95",
                "coord_north_lv95",
                "longitude",
                "latitude",
                "status_code",
                "category_code",
                "class_code",
                "construction_year",
                "construction_month",
                "construction_period_code",
                "demolition_year",
                "area_m2",
                "volume_m3",
                "floors",
                "dwelling_count",
                "heating_system_1_code",
                "energy_source_1_code",
                "heating_system_2_code",
                "energy_source_2_code",
                "hot_water_system_1_code",
                "hot_water_energy_1_code",
                "export_date",
            ]
            Building.objects.bulk_update(
                to_update, update_fields, batch_size=self.batch_size
            )
            result.updated = len(to_update)

        return {
            "created": result.created,
            "updated": result.updated,
            "errors": result.errors,
            "error_details": result.error_details,
        }

    def load_entrances(self, entrances: list[dict]) -> dict:
        """Load entrances into the database using delete-recreate pattern.

        This is more efficient than individual updates because:
        1. Single DELETE query removes all existing entrances for affected buildings
        2. Single bulk_create inserts all new data

        For GWR data where we receive complete snapshots, this is the optimal approach.
        """
        from django.db import transaction

        from apps.buildings.models import Entrance

        result = LoadResult()

        if not entrances:
            return {
                "created": 0,
                "updated": 0,
                "errors": 0,
                "error_details": [],
            }

        # Get unique building IDs
        building_ids = {e["egid"] for e in entrances}

        with transaction.atomic():
            # Count existing for accurate stats (before delete)
            existing_count = Entrance.objects.filter(
                building_id__in=building_ids
            ).count()

            # Delete all existing entrances for these buildings (efficient bulk operation)
            Entrance.objects.filter(building_id__in=building_ids).delete()

            # Prepare all entrances for bulk create
            to_create = []
            for data in entrances:
                try:
                    entrance = Entrance(
                        building_id=data["egid"],
                        edid=data["edid"],
                        egaid=data["egaid"],
                        house_number=data["house_number"],
                        street_name=data["street_name"],
                        street_name_short=data["street_name_short"],
                        postal_code=data["postal_code"],
                        postal_locality=data["postal_locality"],
                        coord_east_lv95=data["coord_east_lv95"],
                        coord_north_lv95=data["coord_north_lv95"],
                        longitude=data["longitude"],
                        latitude=data["latitude"],
                        is_official_address=data["is_official_address"],
                        export_date=data["export_date"],
                    )
                    to_create.append(entrance)
                except Exception as e:
                    result.errors += 1
                    result.error_details.append(
                        f"Entrance {data.get('egid')}/{data.get('edid')}: {e}"
                    )

            # Bulk create all entrances (ignore conflicts for race conditions)
            if to_create:
                Entrance.objects.bulk_create(
                    to_create, batch_size=self.batch_size, ignore_conflicts=True
                )

            # Calculate stats: if there were existing entries, those are "updated"
            # New entries beyond the existing count are "created"
            total_inserted = len(to_create)
            result.updated = min(existing_count, total_inserted)
            result.created = max(0, total_inserted - existing_count)

        return {
            "created": result.created,
            "updated": result.updated,
            "errors": result.errors,
            "error_details": result.error_details,
        }

    def load_dwellings(self, dwellings: list[dict]) -> dict:
        """Load dwellings into the database using delete-recreate pattern.

        This is more efficient than individual updates because:
        1. Single DELETE query removes all existing dwellings for affected buildings
        2. Single bulk_create inserts all new data

        For GWR data where we receive complete snapshots, this is the optimal approach.
        """
        from django.db import transaction

        from apps.buildings.models import Dwelling

        result = LoadResult()

        if not dwellings:
            return {
                "created": 0,
                "updated": 0,
                "errors": 0,
                "error_details": [],
            }

        # Get unique building IDs
        building_ids = {d["egid"] for d in dwellings}

        with transaction.atomic():
            # Count existing for accurate stats (before delete)
            existing_count = Dwelling.objects.filter(
                building_id__in=building_ids
            ).count()

            # Delete all existing dwellings for these buildings (efficient bulk operation)
            Dwelling.objects.filter(building_id__in=building_ids).delete()

            # Prepare all dwellings for bulk create
            to_create = []
            for data in dwellings:
                try:
                    dwelling = Dwelling(
                        building_id=data["egid"],
                        ewid=data["ewid"],
                        edid=data["edid"],
                        dwelling_number=data["dwelling_number"],
                        physical_dwelling_number=data["physical_dwelling_number"],
                        floor_code=data["floor_code"],
                        status_code=data["status_code"],
                        area_m2=data["area_m2"],
                        room_count=data["room_count"],
                        kitchen_type_code=data["kitchen_type_code"],
                        construction_year=data["construction_year"],
                        demolition_year=data["demolition_year"],
                        is_multi_dwelling=data["is_multi_dwelling"],
                        export_date=data["export_date"],
                    )
                    to_create.append(dwelling)
                except Exception as e:
                    result.errors += 1
                    result.error_details.append(
                        f"Dwelling {data.get('egid')}/{data.get('ewid')}: {e}"
                    )

            # Bulk create all dwellings (ignore conflicts for race conditions)
            if to_create:
                Dwelling.objects.bulk_create(
                    to_create, batch_size=self.batch_size, ignore_conflicts=True
                )

            # Calculate stats: if there were existing entries, those are "updated"
            # New entries beyond the existing count are "created"
            total_inserted = len(to_create)
            result.updated = min(existing_count, total_inserted)
            result.created = max(0, total_inserted - existing_count)

        return {
            "created": result.created,
            "updated": result.updated,
            "errors": result.errors,
            "error_details": result.error_details,
        }

    def load_codes(self, codes: list[dict]) -> dict:
        """Load codes into the database using upsert."""
        from apps.buildings.models import Code

        result = LoadResult()

        # Get existing (code_type, code_value) pairs
        existing = set(Code.objects.values_list("code_type", "code_value"))

        to_create = []
        to_update = []

        for data in codes:
            try:
                key = (data["code_type"], data["code_value"])
                if key in existing:
                    to_update.append((data["code_type"], data["code_value"], data))
                else:
                    to_create.append(Code(**data))
            except Exception as e:
                result.errors += 1
                result.error_details.append(
                    f"Code {data.get('code_type')}/{data.get('code_value')}: {e}"
                )

        # Bulk create new codes (ignore conflicts for race conditions)
        if to_create:
            Code.objects.bulk_create(
                to_create, batch_size=self.batch_size, ignore_conflicts=True
            )
            result.created = len(to_create)

        # Update existing codes
        for code_type, code_value, data in to_update:
            Code.objects.filter(code_type=code_type, code_value=code_value).update(
                description_de=data["description_de"],
                description_short_de=data["description_short_de"],
                description_fr=data["description_fr"],
                description_short_fr=data["description_short_fr"],
                description_it=data["description_it"],
                description_short_it=data["description_short_it"],
            )
            result.updated += 1

        return {
            "created": result.created,
            "updated": result.updated,
            "errors": result.errors,
            "error_details": result.error_details,
        }


class GWRFastLoader:
    """Fast loader using PostgreSQL COPY for bulk data import.

    This loader is 10-20x faster than the ORM-based GWRLoader because:
    1. Uses TRUNCATE instead of DELETE (instant)
    2. Disables indexes during load
    3. Uses PostgreSQL COPY FROM for binary streaming
    4. Rebuilds indexes after load (much faster than maintaining during insert)

    This loader is destructive - it replaces all data in the tables.
    Use GWRLoader for incremental updates.
    """

    # Column definitions for each table
    BUILDING_COLUMNS = [
        "egid",
        "canton",
        "municipality_id",
        "municipality_name",
        "egrid",
        "coord_east_lv95",
        "coord_north_lv95",
        "longitude",
        "latitude",
        "status_code",
        "category_code",
        "class_code",
        "construction_year",
        "construction_month",
        "construction_period_code",
        "demolition_year",
        "area_m2",
        "volume_m3",
        "floors",
        "dwelling_count",
        "heating_system_1_code",
        "energy_source_1_code",
        "heating_system_2_code",
        "energy_source_2_code",
        "hot_water_system_1_code",
        "hot_water_energy_1_code",
        "export_date",
        "created_at",
        "updated_at",
    ]

    ENTRANCE_COLUMNS = [
        "id",
        "building_id",
        "edid",
        "egaid",
        "house_number",
        "street_name",
        "street_name_short",
        "postal_code",
        "postal_locality",
        "coord_east_lv95",
        "coord_north_lv95",
        "longitude",
        "latitude",
        "is_official_address",
        "export_date",
    ]

    DWELLING_COLUMNS = [
        "id",
        "building_id",
        "ewid",
        "edid",
        "dwelling_number",
        "physical_dwelling_number",
        "floor_code",
        "status_code",
        "area_m2",
        "room_count",
        "kitchen_type_code",
        "construction_year",
        "demolition_year",
        "is_multi_dwelling",
        "export_date",
    ]

    CODE_COLUMNS = [
        "id",
        "code_type",
        "code_value",
        "description_de",
        "description_short_de",
        "description_fr",
        "description_short_fr",
        "description_it",
        "description_short_it",
    ]

    def __init__(self):
        self._entrance_id = 0
        self._dwelling_id = 0
        self._code_id = 0

    def _get_db_connection(self):
        """Get raw database connection for COPY operations."""
        from django.db import connection

        return connection

    def _truncate_tables(self):
        """Truncate all GWR tables (fast delete)."""
        from django.db import connection

        with connection.cursor() as cursor:
            # TRUNCATE with CASCADE to handle foreign keys
            # RESTART IDENTITY to reset sequences
            cursor.execute("""
                TRUNCATE TABLE buildings_dwelling, buildings_entrance,
                               buildings_building, buildings_code
                RESTART IDENTITY CASCADE
            """)
        logger.info("Truncated all tables")

    def _get_table_indexes(self, table_name: str) -> list[dict]:
        """Get all non-primary indexes for a table."""
        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT indexname, indexdef
                FROM pg_indexes
                WHERE tablename = %s
                AND indexname NOT LIKE '%%_pkey'
                AND indexdef NOT LIKE '%%UNIQUE%%'
            """,
                [table_name],
            )
            return [{"name": row[0], "definition": row[1]} for row in cursor.fetchall()]

    def _drop_indexes(self, table_name: str) -> list[dict]:
        """Drop non-primary indexes and return their definitions for recreation."""
        from django.db import connection

        indexes = self._get_table_indexes(table_name)

        with connection.cursor() as cursor:
            for idx in indexes:
                cursor.execute(f'DROP INDEX IF EXISTS "{idx["name"]}"')
                logger.debug(f"Dropped index {idx['name']}")

        return indexes

    def _create_indexes(self, indexes: list[dict]):
        """Recreate indexes from their definitions."""
        from django.db import connection

        with connection.cursor() as cursor:
            for idx in indexes:
                cursor.execute(idx["definition"])
                logger.debug(f"Created index {idx['name']}")

    def _copy_from_iterator(
        self,
        table_name: str,
        columns: list[str],
        row_iterator: Iterator[list],
        total_hint: int = 0,
        unique_key: list[str] | None = None,
    ):
        """Stream data to PostgreSQL using COPY FROM (psycopg3 API).

        Args:
            table_name: Target table name.
            columns: List of column names.
            row_iterator: Iterator yielding row lists.
            total_hint: Estimated total rows (unused).
            unique_key: If specified, use staging table to handle duplicates.
                       Should be list of column names forming the unique key.
        """
        from django.db import connection

        count = 0
        log_interval = 100000  # Log progress every 100k rows

        with connection.cursor() as cursor:
            column_list = ", ".join(f'"{c}"' for c in columns)

            if unique_key:
                # Use staging table pattern for tables with potential duplicates
                staging_table = f"{table_name}_staging"
                cursor.execute(
                    f'CREATE TEMP TABLE "{staging_table}" '
                    f'(LIKE "{table_name}" INCLUDING DEFAULTS)'
                )

                # COPY into staging table
                copy_sql = f'COPY "{staging_table}" ({column_list}) FROM STDIN'
                with cursor.copy(copy_sql) as copy:
                    for row in row_iterator:
                        copy.write_row(row)
                        count += 1
                        if count % log_interval == 0:
                            logger.info(
                                f"{table_name}: {count:,} rows loaded to staging"
                            )

                # Insert from staging, handling duplicates (keep last)
                key_cols = ", ".join(f'"{k}"' for k in unique_key)
                update_cols = [c for c in columns if c not in unique_key and c != "id"]
                update_set = ", ".join(f'"{c}" = EXCLUDED."{c}"' for c in update_cols)

                insert_sql = f'''
                    INSERT INTO "{table_name}" ({column_list})
                    SELECT DISTINCT ON ({key_cols}) {column_list}
                    FROM "{staging_table}"
                    ORDER BY {key_cols}
                    ON CONFLICT ({key_cols}) DO UPDATE SET {update_set}
                '''
                cursor.execute(insert_sql)

                # Drop staging table
                cursor.execute(f'DROP TABLE "{staging_table}"')
            else:
                # Direct COPY for tables without duplicate concerns
                copy_sql = f'COPY "{table_name}" ({column_list}) FROM STDIN'
                with cursor.copy(copy_sql) as copy:
                    for row in row_iterator:
                        copy.write_row(row)
                        count += 1
                        if count % log_interval == 0:
                            logger.info(f"{table_name}: {count:,} rows loaded")

        return count

    def load_all(self, parser: "GWRParser") -> dict:
        """Load all data using fast COPY method.

        Args:
            parser: GWRParser instance with open database connection.

        Returns:
            Dict with statistics for each entity type.
        """
        from datetime import datetime as dt

        from django.db import connection, transaction

        result = {
            "codes": {"created": 0, "updated": 0, "errors": 0},
            "buildings": {"created": 0, "updated": 0, "errors": 0},
            "entrances": {"created": 0, "updated": 0, "errors": 0},
            "dwellings": {"created": 0, "updated": 0, "errors": 0},
        }

        # Collect all indexes to drop/recreate
        all_indexes = []

        try:
            with transaction.atomic():
                # Step 1: Drop indexes (except primary keys and unique constraints)
                logger.info("Dropping indexes...")
                for table in [
                    "buildings_building",
                    "buildings_entrance",
                    "buildings_dwelling",
                    "buildings_code",
                ]:
                    indexes = self._drop_indexes(table)
                    all_indexes.extend(indexes)
                logger.info(f"Dropped {len(all_indexes)} indexes")

                # Step 2: Truncate tables
                logger.info("Truncating tables...")
                self._truncate_tables()

                # Step 3: Load codes
                logger.info("Loading codes via COPY...")

                def code_rows():
                    for i, code in enumerate(parser.iter_codes(), 1):
                        yield [
                            i,  # id
                            code["code_type"],
                            code["code_value"],
                            code["description_de"],
                            code["description_short_de"],
                            code["description_fr"],
                            code["description_short_fr"],
                            code["description_it"],
                            code["description_short_it"],
                        ]

                code_count = self._copy_from_iterator(
                    "buildings_code", self.CODE_COLUMNS, code_rows()
                )
                result["codes"]["created"] = code_count
                logger.info(f"Loaded {code_count:,} codes")

                # Update sequence for codes
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT setval('buildings_code_id_seq', "
                        "(SELECT MAX(id) FROM buildings_code))"
                    )

                # Step 4: Load buildings
                logger.info("Loading buildings via COPY...")
                now = dt.now()

                def building_rows():
                    for building in parser.iter_buildings():
                        yield [
                            building["egid"],
                            building["canton"],
                            building["municipality_id"],
                            building["municipality_name"],
                            building["egrid"],
                            building["coord_east_lv95"],
                            building["coord_north_lv95"],
                            building["longitude"],
                            building["latitude"],
                            building["status_code"],
                            building["category_code"],
                            building["class_code"],
                            building["construction_year"],
                            building["construction_month"],
                            building["construction_period_code"],
                            building["demolition_year"],
                            building["area_m2"],
                            building["volume_m3"],
                            building["floors"],
                            building["dwelling_count"],
                            building["heating_system_1_code"],
                            building["energy_source_1_code"],
                            building["heating_system_2_code"],
                            building["energy_source_2_code"],
                            building["hot_water_system_1_code"],
                            building["hot_water_energy_1_code"],
                            building["export_date"],
                            now,  # created_at
                            now,  # updated_at
                        ]

                building_count = self._copy_from_iterator(
                    "buildings_building", self.BUILDING_COLUMNS, building_rows()
                )
                result["buildings"]["created"] = building_count
                logger.info(f"Loaded {building_count:,} buildings")

                # Step 5: Load entrances
                logger.info("Loading entrances via COPY...")
                entrance_id = 0

                def entrance_rows():
                    nonlocal entrance_id
                    for entrance in parser.iter_entrances():
                        entrance_id += 1
                        yield [
                            entrance_id,  # id
                            entrance["egid"],  # building_id
                            entrance["edid"],
                            entrance["egaid"],
                            entrance["house_number"],
                            entrance["street_name"],
                            entrance["street_name_short"],
                            entrance["postal_code"],
                            entrance["postal_locality"],
                            entrance["coord_east_lv95"],
                            entrance["coord_north_lv95"],
                            entrance["longitude"],
                            entrance["latitude"],
                            entrance["is_official_address"],
                            entrance["export_date"],
                        ]

                entrance_count = self._copy_from_iterator(
                    "buildings_entrance",
                    self.ENTRANCE_COLUMNS,
                    entrance_rows(),
                    unique_key=["building_id", "edid"],
                )
                result["entrances"]["created"] = entrance_count
                logger.info(f"Loaded {entrance_count:,} entrances")

                # Update sequence for entrances
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT setval('buildings_entrance_id_seq', "
                        "(SELECT MAX(id) FROM buildings_entrance))"
                    )

                # Step 6: Load dwellings
                logger.info("Loading dwellings via COPY...")
                dwelling_id = 0

                def dwelling_rows():
                    nonlocal dwelling_id
                    for dwelling in parser.iter_dwellings():
                        dwelling_id += 1
                        yield [
                            dwelling_id,  # id
                            dwelling["egid"],  # building_id
                            dwelling["ewid"],
                            dwelling["edid"],
                            dwelling["dwelling_number"],
                            dwelling["physical_dwelling_number"],
                            dwelling["floor_code"],
                            dwelling["status_code"],
                            dwelling["area_m2"],
                            dwelling["room_count"],
                            dwelling["kitchen_type_code"],
                            dwelling["construction_year"],
                            dwelling["demolition_year"],
                            dwelling["is_multi_dwelling"],
                            dwelling["export_date"],
                        ]

                dwelling_count = self._copy_from_iterator(
                    "buildings_dwelling",
                    self.DWELLING_COLUMNS,
                    dwelling_rows(),
                    unique_key=["building_id", "ewid"],
                )
                result["dwellings"]["created"] = dwelling_count
                logger.info(f"Loaded {dwelling_count:,} dwellings")

                # Update sequence for dwellings
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT setval('buildings_dwelling_id_seq', "
                        "(SELECT MAX(id) FROM buildings_dwelling))"
                    )

            # Step 7: Recreate indexes (outside transaction for better performance)
            logger.info(f"Recreating {len(all_indexes)} indexes...")
            for i, idx in enumerate(all_indexes):
                self._create_indexes([idx])
                if (i + 1) % 5 == 0:
                    logger.info(f"Created {i + 1}/{len(all_indexes)} indexes")
            logger.info("All indexes recreated")

        except Exception:
            logger.exception("Fast import failed")
            raise

        return result


class GWRImportOrchestrator:
    """Orchestrates the full GWR import process."""

    def __init__(
        self,
        work_dir: Path | None = None,
        url: str = GWR_DOWNLOAD_URL,
        batch_size: int = 10000,
        cleanup: bool = True,
        use_fast_loader: bool = True,
    ):
        self.work_dir = Path(work_dir) if work_dir else Path("/tmp/gwr_import")
        self.url = url
        self.batch_size = batch_size
        self.cleanup = cleanup
        self.use_fast_loader = use_fast_loader

    def _validate_import_complete(self) -> tuple[bool, str]:
        """Check if the database has a complete import.

        Validates that a reasonable amount of data exists in the database,
        indicating a previous import completed successfully.

        Returns:
            Tuple of (is_valid, message)
        """
        from apps.buildings.models import Building, Code, Dwelling, Entrance

        # Expected minimums based on GWR data (Switzerland has ~3.3M buildings)
        MIN_BUILDINGS = 3_000_000
        MIN_CODES = 300  # Various code types
        MIN_ENTRANCES = 3_000_000
        MIN_DWELLINGS = 5_000_000

        building_count = Building.objects.count()
        code_count = Code.objects.count()
        entrance_count = Entrance.objects.count()
        dwelling_count = Dwelling.objects.count()

        issues = []

        if building_count < MIN_BUILDINGS:
            issues.append(
                f"Buildings: {building_count:,} (expected >= {MIN_BUILDINGS:,})"
            )

        if code_count < MIN_CODES:
            issues.append(f"Codes: {code_count:,} (expected >= {MIN_CODES:,})")

        if entrance_count < MIN_ENTRANCES:
            issues.append(
                f"Entrances: {entrance_count:,} (expected >= {MIN_ENTRANCES:,})"
            )

        if dwelling_count < MIN_DWELLINGS:
            issues.append(
                f"Dwellings: {dwelling_count:,} (expected >= {MIN_DWELLINGS:,})"
            )

        if issues:
            return False, "Incomplete data: " + "; ".join(issues)

        return True, (
            f"Data complete: {building_count:,} buildings, {code_count:,} codes, "
            f"{entrance_count:,} entrances, {dwelling_count:,} dwellings"
        )

    def run_import(
        self,
        skip_download: bool = False,
        sqlite_path: Path | None = None,
        force_download: bool = False,
    ) -> dict:
        """Run the full import process.

        Args:
            skip_download: If True, skip download and use existing file.
            sqlite_path: Path to existing SQLite file (if skip_download).
            force_download: If True, force download even if ETag matches.

        Returns:
            Dict with success status and statistics.
        """
        result = {
            "success": False,
            "download_skipped": False,
            "buildings": {},
            "entrances": {},
            "dwellings": {},
            "codes": {},
            "error": None,
        }

        try:
            # Download
            if not skip_download:
                downloader = GWRDownloader(
                    download_dir=self.work_dir / "downloads", url=self.url
                )
                download_result = downloader.download(force=force_download)

                if not download_result.downloaded:
                    # ETag matched - but verify database has complete data
                    is_complete, message = self._validate_import_complete()

                    if is_complete:
                        logger.info(
                            "GWR data unchanged since last import (ETag match) "
                            "and database is complete - skipping"
                        )
                        logger.info(message)
                        result["success"] = True
                        result["download_skipped"] = True
                        return result
                    else:
                        # Data incomplete - need to re-import from cached file
                        logger.warning(
                            f"ETag matched but database incomplete: {message}"
                        )
                        logger.info("Re-importing from cached file...")
                        zip_path = download_result.path
                else:
                    zip_path = download_result.path

                # Extract
                extractor = GWRExtractor()
                sqlite_path = extractor.extract(zip_path, self.work_dir / "extracted")

            if sqlite_path is None:
                raise GWRImportError("No SQLite path provided and download skipped")

            # Parse and load - use fast loader by default
            with GWRParser(sqlite_path) as parser:
                if self.use_fast_loader:
                    logger.info("Using fast COPY-based loader...")
                    fast_loader = GWRFastLoader()
                    load_result = fast_loader.load_all(parser)
                    result["codes"] = load_result["codes"]
                    result["buildings"] = load_result["buildings"]
                    result["entrances"] = load_result["entrances"]
                    result["dwellings"] = load_result["dwellings"]
                else:
                    # Slow ORM-based loader (for incremental updates)
                    logger.info("Using ORM-based loader...")
                    loader = GWRLoader(batch_size=self.batch_size)

                    # Load codes first (reference data)
                    logger.info("Loading codes...")
                    codes = list(parser.iter_codes())
                    result["codes"] = loader.load_codes(codes)
                    logger.info(f"Codes: {result['codes']}")

                    # Load buildings
                    logger.info("Loading buildings...")
                    building_stats = LoadResult()
                    for batch in parser.iter_buildings_batched(self.batch_size):
                        batch_result = loader.load_buildings(batch)
                        building_stats.created += batch_result["created"]
                        building_stats.updated += batch_result["updated"]
                        building_stats.errors += batch_result["errors"]
                        logger.info(
                            f"Buildings progress: {building_stats.created + building_stats.updated} loaded"
                        )

                    result["buildings"] = {
                        "created": building_stats.created,
                        "updated": building_stats.updated,
                        "errors": building_stats.errors,
                    }

                    # Load entrances
                    logger.info("Loading entrances...")
                    entrance_stats = LoadResult()
                    for batch in parser.iter_entrances_batched(self.batch_size):
                        batch_result = loader.load_entrances(batch)
                        entrance_stats.created += batch_result["created"]
                        entrance_stats.updated += batch_result["updated"]
                        entrance_stats.errors += batch_result["errors"]
                        logger.info(
                            f"Entrances progress: {entrance_stats.created + entrance_stats.updated} loaded"
                        )

                    result["entrances"] = {
                        "created": entrance_stats.created,
                        "updated": entrance_stats.updated,
                        "errors": entrance_stats.errors,
                    }

                    # Load dwellings
                    logger.info("Loading dwellings...")
                    dwelling_stats = LoadResult()
                    for batch in parser.iter_dwellings_batched(self.batch_size):
                        batch_result = loader.load_dwellings(batch)
                        dwelling_stats.created += batch_result["created"]
                        dwelling_stats.updated += batch_result["updated"]
                        dwelling_stats.errors += batch_result["errors"]
                        logger.info(
                            f"Dwellings progress: {dwelling_stats.created + dwelling_stats.updated} loaded"
                        )

                    result["dwellings"] = {
                        "created": dwelling_stats.created,
                        "updated": dwelling_stats.updated,
                        "errors": dwelling_stats.errors,
                    }

            result["success"] = True
            logger.info("Import completed successfully")

        except Exception as e:
            logger.exception("Import failed")
            result["error"] = str(e)

        finally:
            # Cleanup
            if self.cleanup and (self.work_dir / "extracted").exists():
                import shutil

                shutil.rmtree(self.work_dir / "extracted", ignore_errors=True)

        return result
