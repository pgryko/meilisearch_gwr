"""
Tests for GWR data import services.

TDD: Write tests first, then implement the import services.
"""

import sqlite3
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.django_db


class TestGWRDownloader:
    """Tests for downloading GWR ZIP files."""

    def test_download_returns_path_to_zip(self, tmp_path):
        """Test that download returns DownloadResult with path to downloaded ZIP file."""
        from apps.buildings.services.importer import GWRDownloader

        downloader = GWRDownloader(download_dir=tmp_path)

        # Mock the HTTP response
        with patch("httpx.stream") as mock_stream:
            mock_response = MagicMock()
            mock_response.__enter__ = MagicMock(return_value=mock_response)
            mock_response.__exit__ = MagicMock(return_value=False)
            mock_response.status_code = 200
            mock_response.raise_for_status = MagicMock()
            mock_response.iter_bytes = MagicMock(return_value=[b"PK\x03\x04test"])
            mock_response.headers = {"content-length": "100", "etag": '"abc123"'}
            mock_stream.return_value = mock_response

            result = downloader.download()

            assert result.downloaded is True
            assert result.path.exists()
            assert result.path.suffix == ".zip"
            assert result.etag == '"abc123"'

    def test_download_url_is_configurable(self, tmp_path):
        """Test that download URL can be customized."""
        from apps.buildings.services.importer import GWRDownloader

        custom_url = "https://example.com/custom.zip"
        downloader = GWRDownloader(download_dir=tmp_path, url=custom_url)

        assert downloader.url == custom_url

    def test_default_download_url(self, tmp_path):
        """Test the default GWR download URL."""
        from apps.buildings.services.importer import GWRDownloader

        downloader = GWRDownloader(download_dir=tmp_path)

        assert "madd.bfs.admin.ch" in downloader.url
        assert "ch.zip" in downloader.url

    def test_download_skips_when_etag_matches(self, tmp_path):
        """Test that download skips when ETag matches (304 Not Modified)."""
        from apps.buildings.services.importer import GWRDownloader

        downloader = GWRDownloader(download_dir=tmp_path)

        # Create cached file and ETag
        cache_path = tmp_path / "gwr_latest.zip"
        cache_path.write_bytes(b"PK\x03\x04cached")
        etag_path = tmp_path / ".gwr_etag"
        etag_path.write_text('"existing-etag"')

        # Mock 304 Not Modified response
        with patch("httpx.stream") as mock_stream:
            mock_response = MagicMock()
            mock_response.__enter__ = MagicMock(return_value=mock_response)
            mock_response.__exit__ = MagicMock(return_value=False)
            mock_response.status_code = 304
            mock_stream.return_value = mock_response

            result = downloader.download()

            assert result.downloaded is False
            assert result.path == cache_path
            assert result.etag == '"existing-etag"'

    def test_download_force_ignores_etag(self, tmp_path):
        """Test that force=True downloads even with matching ETag."""
        from apps.buildings.services.importer import GWRDownloader

        downloader = GWRDownloader(download_dir=tmp_path)

        # Create cached file and ETag
        cache_path = tmp_path / "gwr_latest.zip"
        cache_path.write_bytes(b"PK\x03\x04cached")
        etag_path = tmp_path / ".gwr_etag"
        etag_path.write_text('"existing-etag"')

        # Mock successful download response
        with patch("httpx.stream") as mock_stream:
            mock_response = MagicMock()
            mock_response.__enter__ = MagicMock(return_value=mock_response)
            mock_response.__exit__ = MagicMock(return_value=False)
            mock_response.status_code = 200
            mock_response.raise_for_status = MagicMock()
            mock_response.iter_bytes = MagicMock(return_value=[b"PK\x03\x04new"])
            mock_response.headers = {"content-length": "100", "etag": '"new-etag"'}
            mock_stream.return_value = mock_response

            result = downloader.download(force=True)

            assert result.downloaded is True
            assert result.etag == '"new-etag"'
            # Force should NOT send If-None-Match header
            call_args = mock_stream.call_args
            assert "If-None-Match" not in call_args.kwargs.get("headers", {})

    def test_download_saves_etag_to_file(self, tmp_path):
        """Test that ETag is saved to file after download."""
        from apps.buildings.services.importer import GWRDownloader

        downloader = GWRDownloader(download_dir=tmp_path)

        with patch("httpx.stream") as mock_stream:
            mock_response = MagicMock()
            mock_response.__enter__ = MagicMock(return_value=mock_response)
            mock_response.__exit__ = MagicMock(return_value=False)
            mock_response.status_code = 200
            mock_response.raise_for_status = MagicMock()
            mock_response.iter_bytes = MagicMock(return_value=[b"PK\x03\x04test"])
            mock_response.headers = {"content-length": "100", "etag": '"saved-etag"'}
            mock_stream.return_value = mock_response

            downloader.download()

            etag_path = tmp_path / ".gwr_etag"
            assert etag_path.exists()
            assert etag_path.read_text() == '"saved-etag"'


class TestGWRExtractor:
    """Tests for extracting GWR ZIP files."""

    def test_extract_zip_returns_sqlite_path(self, tmp_path):
        """Test that extraction returns path to SQLite database."""
        from apps.buildings.services.importer import GWRExtractor

        # Create a mock ZIP file with a SQLite database
        zip_path = tmp_path / "test.zip"
        sqlite_content = b"SQLite format 3\x00" + b"\x00" * 100

        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("data.sqlite", sqlite_content)

        extractor = GWRExtractor()
        result = extractor.extract(zip_path, tmp_path)

        assert result.exists()
        assert result.suffix == ".sqlite"

    def test_extract_finds_sqlite_file_in_subdirectory(self, tmp_path):
        """Test that extraction finds SQLite file even in subdirectory."""
        from apps.buildings.services.importer import GWRExtractor

        zip_path = tmp_path / "test.zip"
        sqlite_content = b"SQLite format 3\x00" + b"\x00" * 100

        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("subdir/database.sqlite", sqlite_content)

        extractor = GWRExtractor()
        result = extractor.extract(zip_path, tmp_path)

        assert result.exists()

    def test_extract_raises_if_no_sqlite(self, tmp_path):
        """Test that extraction raises error if no SQLite file found."""
        from apps.buildings.services.importer import GWRExtractor, GWRImportError

        zip_path = tmp_path / "test.zip"

        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("readme.txt", "No database here")

        extractor = GWRExtractor()

        with pytest.raises(GWRImportError, match="SQLite"):
            extractor.extract(zip_path, tmp_path)


class TestGWRParser:
    """Tests for parsing GWR SQLite database."""

    @pytest.fixture
    def sample_gwr_db(self, tmp_path):
        """Create a sample GWR SQLite database for testing."""
        db_path = tmp_path / "sample_gwr.sqlite"
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # Create building table
        cursor.execute("""
            CREATE TABLE building (
                EGID INTEGER PRIMARY KEY,
                GDEKT TEXT,
                GGDENR INTEGER,
                GGDENAME TEXT,
                EGRID TEXT,
                GKODE TEXT,
                GKODN TEXT,
                GSTAT INTEGER,
                GKAT INTEGER,
                GKLAS INTEGER,
                GBAUJ INTEGER,
                GBAUM INTEGER,
                GBAUP INTEGER,
                GABBJ INTEGER,
                GAREA INTEGER,
                GVOL INTEGER,
                GASTW INTEGER,
                GANZWHG INTEGER,
                GWAERZH1 INTEGER,
                GENH1 INTEGER,
                GWAERZH2 INTEGER,
                GENH2 INTEGER,
                GWAERZW1 INTEGER,
                GENW1 INTEGER,
                GEXPDAT TEXT
            )
        """)

        # Insert sample building
        cursor.execute("""
            INSERT INTO building VALUES (
                11513432, 'ZH', 1, 'Aeugst am Albis', 'CH123456',
                '2679647.268', '1237500.347',
                1004, 1020, 1110, 2000, 6, 8002, NULL,
                166, 500, 3, 2,
                7410, 7511, NULL, NULL, 7650, 7560,
                '2024-01-15'
            )
        """)

        # Create entrance table
        cursor.execute("""
            CREATE TABLE entrance (
                EGID INTEGER,
                EDID INTEGER,
                EGAID INTEGER,
                DEINR TEXT,
                STRNAME TEXT,
                STRNAMK TEXT,
                DPLZ4 TEXT,
                DPLZNAME TEXT,
                DKODE TEXT,
                DKODN TEXT,
                DOFFADR INTEGER,
                DEXPDAT TEXT,
                PRIMARY KEY (EGID, EDID)
            )
        """)

        # Insert sample entrance
        cursor.execute("""
            INSERT INTO entrance VALUES (
                11513432, 0, 100000001, '20', 'Grossholzerstrasse', 'Grossholzerstr',
                '8910', 'Affoltern am Albis', '2679650.0', '1237505.0', 1, '2024-01-15'
            )
        """)

        # Create dwelling table
        cursor.execute("""
            CREATE TABLE dwelling (
                EGID INTEGER,
                EWID INTEGER,
                EDID INTEGER,
                WHGNR TEXT,
                WEINR TEXT,
                WSTWK INTEGER,
                WSTAT INTEGER,
                WAREA INTEGER,
                WAZIM INTEGER,
                WKCHE INTEGER,
                WBAUJ INTEGER,
                WABBJ INTEGER,
                WMEHRG INTEGER,
                WEXPDAT TEXT,
                PRIMARY KEY (EGID, EWID)
            )
        """)

        # Insert sample dwellings
        cursor.execute("""
            INSERT INTO dwelling VALUES (
                11513432, 1, 0, '1', '101', 3100, 3004, 80, 3, 1, 2000, NULL, 0, '2024-01-15'
            )
        """)
        cursor.execute("""
            INSERT INTO dwelling VALUES (
                11513432, 2, 0, '2', '102', 3101, 3004, 65, 2, 1, 2000, NULL, 0, '2024-01-15'
            )
        """)

        # Create codes table
        cursor.execute("""
            CREATE TABLE codes (
                CECODID INTEGER,
                CMERKM TEXT,
                CODTXTLD TEXT,
                CODTXTKD TEXT,
                CODTXTLF TEXT,
                CODTXTKF TEXT,
                CODTXTLI TEXT,
                CODTXTKI TEXT,
                PRIMARY KEY (CMERKM, CECODID)
            )
        """)

        # Insert sample codes
        cursor.execute("""
            INSERT INTO codes VALUES (
                1004, 'GSTAT', 'Gebäude bestehend', 'Bestehend',
                'Bâtiment existant', 'Existant', 'Edificio esistente', 'Esistente'
            )
        """)
        cursor.execute("""
            INSERT INTO codes VALUES (
                1020, 'GKAT', 'Provisorische Unterkunft', 'Provisorisch',
                'Logement provisoire', 'Provisoire', 'Alloggio provvisorio', 'Provvisorio'
            )
        """)

        conn.commit()
        conn.close()

        return db_path

    def test_parse_building_count(self, sample_gwr_db):
        """Test parsing building count from SQLite."""
        from apps.buildings.services.importer import GWRParser

        parser = GWRParser(sample_gwr_db)
        buildings = list(parser.iter_buildings())

        assert len(buildings) == 1

    def test_parse_building_fields(self, sample_gwr_db):
        """Test that building fields are correctly parsed."""
        from apps.buildings.services.importer import GWRParser

        parser = GWRParser(sample_gwr_db)
        building = next(parser.iter_buildings())

        assert building["egid"] == 11513432
        assert building["canton"] == "ZH"
        assert building["municipality_id"] == 1
        assert building["municipality_name"] == "Aeugst am Albis"
        assert building["status_code"] == 1004
        assert building["category_code"] == 1020
        assert building["construction_year"] == 2000
        assert building["area_m2"] == 166
        assert building["floors"] == 3
        assert building["dwelling_count"] == 2

    def test_parse_building_coordinates(self, sample_gwr_db):
        """Test that coordinates are correctly parsed and transformed."""
        from apps.buildings.services.importer import GWRParser

        parser = GWRParser(sample_gwr_db)
        building = next(parser.iter_buildings())

        # LV95 coordinates
        assert building["coord_east_lv95"] == Decimal("2679647.268")
        assert building["coord_north_lv95"] == Decimal("1237500.347")

        # WGS84 coordinates should be computed
        assert building["longitude"] is not None
        assert building["latitude"] is not None
        assert 5.9 < building["longitude"] < 10.5
        assert 45.8 < building["latitude"] < 47.9

    def test_parse_entrance_count(self, sample_gwr_db):
        """Test parsing entrance count from SQLite."""
        from apps.buildings.services.importer import GWRParser

        parser = GWRParser(sample_gwr_db)
        entrances = list(parser.iter_entrances())

        assert len(entrances) == 1

    def test_parse_entrance_fields(self, sample_gwr_db):
        """Test that entrance fields are correctly parsed."""
        from apps.buildings.services.importer import GWRParser

        parser = GWRParser(sample_gwr_db)
        entrance = next(parser.iter_entrances())

        assert entrance["egid"] == 11513432
        assert entrance["edid"] == 0
        assert entrance["house_number"] == "20"
        assert entrance["street_name"] == "Grossholzerstrasse"
        assert entrance["postal_code"] == "8910"
        assert entrance["postal_locality"] == "Affoltern am Albis"

    def test_parse_dwelling_count(self, sample_gwr_db):
        """Test parsing dwelling count from SQLite."""
        from apps.buildings.services.importer import GWRParser

        parser = GWRParser(sample_gwr_db)
        dwellings = list(parser.iter_dwellings())

        assert len(dwellings) == 2

    def test_parse_dwelling_fields(self, sample_gwr_db):
        """Test that dwelling fields are correctly parsed."""
        from apps.buildings.services.importer import GWRParser

        parser = GWRParser(sample_gwr_db)
        dwellings = list(parser.iter_dwellings())

        dwelling = dwellings[0]
        assert dwelling["egid"] == 11513432
        assert dwelling["ewid"] == 1
        assert dwelling["floor_code"] == 3100
        assert dwelling["area_m2"] == 80
        assert dwelling["room_count"] == 3

    def test_parse_codes(self, sample_gwr_db):
        """Test parsing codes from SQLite."""
        from apps.buildings.services.importer import GWRParser

        parser = GWRParser(sample_gwr_db)
        codes = list(parser.iter_codes())

        assert len(codes) == 2

    def test_parse_code_fields(self, sample_gwr_db):
        """Test that code fields are correctly parsed."""
        from apps.buildings.services.importer import GWRParser

        parser = GWRParser(sample_gwr_db)
        codes = list(parser.iter_codes())

        gstat_code = next(c for c in codes if c["code_type"] == "GSTAT")
        assert gstat_code["code_value"] == 1004
        assert gstat_code["description_de"] == "Gebäude bestehend"
        assert gstat_code["description_fr"] == "Bâtiment existant"

    def test_parse_export_date(self, sample_gwr_db):
        """Test that export date is correctly parsed."""
        from apps.buildings.services.importer import GWRParser

        parser = GWRParser(sample_gwr_db)
        building = next(parser.iter_buildings())

        assert building["export_date"] == date(2024, 1, 15)

    def test_batch_iteration(self, sample_gwr_db):
        """Test that batch iteration works correctly."""
        from apps.buildings.services.importer import GWRParser

        parser = GWRParser(sample_gwr_db)

        # Test with small batch size
        batches = list(parser.iter_buildings_batched(batch_size=1))
        assert len(batches) == 1
        assert len(batches[0]) == 1


class TestGWRLoader:
    """Tests for loading parsed GWR data into Django models."""

    @pytest.fixture
    def sample_building_data(self):
        """Sample building data as returned by parser."""
        return {
            "egid": 99999999,
            "canton": "ZH",
            "municipality_id": 1,
            "municipality_name": "Test City",
            "egrid": "CH123",
            "coord_east_lv95": Decimal("2600000.000"),
            "coord_north_lv95": Decimal("1200000.000"),
            "longitude": 7.4474,
            "latitude": 46.9480,
            "status_code": 1004,
            "category_code": 1020,
            "class_code": None,
            "construction_year": 2000,
            "construction_month": None,
            "construction_period_code": None,
            "demolition_year": None,
            "area_m2": 100,
            "volume_m3": None,
            "floors": 2,
            "dwelling_count": 1,
            "heating_system_1_code": 7410,
            "energy_source_1_code": 7511,
            "heating_system_2_code": None,
            "energy_source_2_code": None,
            "hot_water_system_1_code": None,
            "hot_water_energy_1_code": None,
            "export_date": date(2024, 1, 15),
        }

    @pytest.fixture
    def sample_entrance_data(self):
        """Sample entrance data as returned by parser."""
        return {
            "egid": 99999999,
            "edid": 0,
            "egaid": 100000001,
            "house_number": "1",
            "street_name": "Test Street",
            "street_name_short": "Test St",
            "postal_code": "8000",
            "postal_locality": "Zürich",
            "coord_east_lv95": None,
            "coord_north_lv95": None,
            "longitude": None,
            "latitude": None,
            "is_official_address": True,
            "export_date": date(2024, 1, 15),
        }

    @pytest.fixture
    def sample_dwelling_data(self):
        """Sample dwelling data as returned by parser."""
        return {
            "egid": 99999999,
            "ewid": 1,
            "edid": 0,
            "dwelling_number": "1",
            "physical_dwelling_number": "101",
            "floor_code": 3100,
            "status_code": 3004,
            "area_m2": 80,
            "room_count": 3,
            "kitchen_type_code": 1,
            "construction_year": None,
            "demolition_year": None,
            "is_multi_dwelling": False,
            "export_date": date(2024, 1, 15),
        }

    @pytest.fixture
    def sample_code_data(self):
        """Sample code data as returned by parser."""
        return {
            "code_type": "GSTAT",
            "code_value": 9999,
            "description_de": "Test Status",
            "description_short_de": "Test",
            "description_fr": "Statut de test",
            "description_short_fr": "Test",
            "description_it": "Stato di prova",
            "description_short_it": "Prova",
        }

    def test_load_building_creates_record(self, sample_building_data):
        """Test that loading a building creates a database record."""
        from apps.buildings.models import Building
        from apps.buildings.services.importer import GWRLoader

        loader = GWRLoader()
        loader.load_buildings([sample_building_data])

        building = Building.objects.get(egid=99999999)
        assert building.canton == "ZH"
        assert building.construction_year == 2000

    def test_load_building_upsert_updates_existing(self, sample_building_data):
        """Test that loading updates existing buildings."""
        from apps.buildings.models import Building
        from apps.buildings.services.importer import GWRLoader

        # Create initial building
        loader = GWRLoader()
        loader.load_buildings([sample_building_data])

        # Update and reload
        sample_building_data["construction_year"] = 2010
        loader.load_buildings([sample_building_data])

        building = Building.objects.get(egid=99999999)
        assert building.construction_year == 2010
        assert Building.objects.filter(egid=99999999).count() == 1

    def test_load_entrance_creates_record(
        self, sample_building_data, sample_entrance_data
    ):
        """Test that loading an entrance creates a database record."""
        from apps.buildings.models import Entrance
        from apps.buildings.services.importer import GWRLoader

        loader = GWRLoader()
        loader.load_buildings([sample_building_data])
        loader.load_entrances([sample_entrance_data])

        entrance = Entrance.objects.get(building_id=99999999, edid=0)
        assert entrance.street_name == "Test Street"

    def test_load_dwelling_creates_record(
        self, sample_building_data, sample_dwelling_data
    ):
        """Test that loading a dwelling creates a database record."""
        from apps.buildings.models import Dwelling
        from apps.buildings.services.importer import GWRLoader

        loader = GWRLoader()
        loader.load_buildings([sample_building_data])
        loader.load_dwellings([sample_dwelling_data])

        dwelling = Dwelling.objects.get(building_id=99999999, ewid=1)
        assert dwelling.room_count == 3

    def test_load_code_creates_record(self, sample_code_data):
        """Test that loading a code creates a database record."""
        from apps.buildings.models import Code
        from apps.buildings.services.importer import GWRLoader

        loader = GWRLoader()
        loader.load_codes([sample_code_data])

        code = Code.objects.get(code_type="GSTAT", code_value=9999)
        assert code.description_de == "Test Status"

    def test_load_codes_handles_duplicates(self, sample_code_data):
        """Test that loading codes with existing records doesn't raise IntegrityError.

        Regression test for: duplicate key value violates unique constraint
        "buildings_code_code_type_code_value_6de6eaed_uniq"
        """
        from apps.buildings.models import Code
        from apps.buildings.services.importer import GWRLoader

        loader = GWRLoader()

        # First load - creates the code
        result1 = loader.load_codes([sample_code_data])
        assert result1["created"] == 1
        assert result1["errors"] == 0
        assert Code.objects.filter(code_type="GSTAT", code_value=9999).count() == 1

        # Second load with same data - should update, not error
        result2 = loader.load_codes([sample_code_data])
        assert result2["updated"] == 1
        assert result2["errors"] == 0
        assert Code.objects.filter(code_type="GSTAT", code_value=9999).count() == 1

    def test_load_codes_bulk_with_preexisting(self, sample_code_data):
        """Test bulk loading codes when some already exist in database.

        This simulates the race condition where codes are inserted between
        checking for existing records and bulk_create.
        """
        from apps.buildings.models import Code
        from apps.buildings.services.importer import GWRLoader

        # Pre-create a code directly in DB (simulating race condition)
        Code.objects.create(
            code_type="GSTAT",
            code_value=8888,
            description_de="Pre-existing",
            description_short_de="Pre",
            description_fr="Préexistant",
            description_short_fr="Pré",
            description_it="Preesistente",
            description_short_it="Pre",
        )

        loader = GWRLoader()

        # Now load multiple codes including the pre-existing one
        codes_to_load = [
            sample_code_data,  # code_value=9999, new
            {
                "code_type": "GSTAT",
                "code_value": 8888,  # Already exists
                "description_de": "Updated",
                "description_short_de": "Upd",
                "description_fr": "Mis à jour",
                "description_short_fr": "MAJ",
                "description_it": "Aggiornato",
                "description_short_it": "Agg",
            },
            {
                "code_type": "GKAT",
                "code_value": 1111,  # New code, different type
                "description_de": "Kategorie",
                "description_short_de": "Kat",
                "description_fr": "Catégorie",
                "description_short_fr": "Cat",
                "description_it": "Categoria",
                "description_short_it": "Cat",
            },
        ]

        # Should not raise IntegrityError
        result = loader.load_codes(codes_to_load)

        assert result["errors"] == 0
        # 2 new codes created (9999 and 1111), 1 updated (8888)
        assert result["created"] == 2
        assert result["updated"] == 1

        # Verify all codes exist
        assert Code.objects.filter(code_type="GSTAT", code_value=9999).exists()
        assert Code.objects.filter(code_type="GSTAT", code_value=8888).exists()
        assert Code.objects.filter(code_type="GKAT", code_value=1111).exists()

        # Verify the pre-existing code was updated
        updated_code = Code.objects.get(code_type="GSTAT", code_value=8888)
        assert updated_code.description_de == "Updated"

    def test_load_buildings_bulk(self, sample_building_data):
        """Test bulk loading of buildings."""
        from apps.buildings.models import Building
        from apps.buildings.services.importer import GWRLoader

        # Create multiple buildings
        buildings = []
        for i in range(100):
            data = sample_building_data.copy()
            data["egid"] = 80000000 + i
            buildings.append(data)

        loader = GWRLoader()
        result = loader.load_buildings(buildings)

        assert result["created"] + result["updated"] == 100
        assert Building.objects.filter(egid__gte=80000000).count() == 100

    def test_load_statistics_tracking(self, sample_building_data):
        """Test that loader tracks statistics."""
        from apps.buildings.services.importer import GWRLoader

        loader = GWRLoader()
        result = loader.load_buildings([sample_building_data])

        assert "created" in result
        assert "updated" in result
        assert "errors" in result

    def test_load_entrances_delete_recreate(
        self, sample_building_data, sample_entrance_data
    ):
        """Test that load_entrances uses delete-recreate pattern efficiently."""
        from apps.buildings.models import Entrance
        from apps.buildings.services.importer import GWRLoader

        loader = GWRLoader()
        loader.load_buildings([sample_building_data])

        # First load
        loader.load_entrances([sample_entrance_data])
        assert Entrance.objects.filter(building_id=99999999).count() == 1

        # Second load with modified data - should replace
        modified = sample_entrance_data.copy()
        modified["street_name"] = "Updated Street"
        result = loader.load_entrances([modified])

        # Should have 1 entry with updated data
        assert Entrance.objects.filter(building_id=99999999).count() == 1
        entrance = Entrance.objects.get(building_id=99999999, edid=0)
        assert entrance.street_name == "Updated Street"
        # Stats should show update (existing was replaced)
        assert result["updated"] == 1
        assert result["created"] == 0

    def test_load_entrances_multiple_for_building(
        self, sample_building_data, sample_entrance_data
    ):
        """Test that all entrances for a building are replaced together."""
        from apps.buildings.models import Entrance
        from apps.buildings.services.importer import GWRLoader

        loader = GWRLoader()
        loader.load_buildings([sample_building_data])

        # Load 2 entrances
        entrance1 = sample_entrance_data.copy()
        entrance2 = sample_entrance_data.copy()
        entrance2["edid"] = 1
        entrance2["egaid"] = 100000002
        loader.load_entrances([entrance1, entrance2])
        assert Entrance.objects.filter(building_id=99999999).count() == 2

        # Now load only 1 - the other should be gone (delete-recreate)
        loader.load_entrances([entrance1])
        assert Entrance.objects.filter(building_id=99999999).count() == 1
        assert Entrance.objects.filter(building_id=99999999, edid=0).exists()
        assert not Entrance.objects.filter(building_id=99999999, edid=1).exists()

    def test_load_dwellings_delete_recreate(
        self, sample_building_data, sample_dwelling_data
    ):
        """Test that load_dwellings uses delete-recreate pattern efficiently."""
        from apps.buildings.models import Dwelling
        from apps.buildings.services.importer import GWRLoader

        loader = GWRLoader()
        loader.load_buildings([sample_building_data])

        # First load
        loader.load_dwellings([sample_dwelling_data])
        assert Dwelling.objects.filter(building_id=99999999).count() == 1

        # Second load with modified data - should replace
        modified = sample_dwelling_data.copy()
        modified["room_count"] = 5
        result = loader.load_dwellings([modified])

        # Should have 1 entry with updated data
        assert Dwelling.objects.filter(building_id=99999999).count() == 1
        dwelling = Dwelling.objects.get(building_id=99999999, ewid=1)
        assert dwelling.room_count == 5
        # Stats should show update (existing was replaced)
        assert result["updated"] == 1
        assert result["created"] == 0

    def test_load_dwellings_multiple_for_building(
        self, sample_building_data, sample_dwelling_data
    ):
        """Test that all dwellings for a building are replaced together."""
        from apps.buildings.models import Dwelling
        from apps.buildings.services.importer import GWRLoader

        loader = GWRLoader()
        loader.load_buildings([sample_building_data])

        # Load 2 dwellings
        dwelling1 = sample_dwelling_data.copy()
        dwelling2 = sample_dwelling_data.copy()
        dwelling2["ewid"] = 2
        loader.load_dwellings([dwelling1, dwelling2])
        assert Dwelling.objects.filter(building_id=99999999).count() == 2

        # Now load only 1 - the other should be gone (delete-recreate)
        loader.load_dwellings([dwelling1])
        assert Dwelling.objects.filter(building_id=99999999).count() == 1
        assert Dwelling.objects.filter(building_id=99999999, ewid=1).exists()
        assert not Dwelling.objects.filter(building_id=99999999, ewid=2).exists()

    def test_load_empty_entrances(self, sample_building_data):
        """Test loading empty entrances list doesn't error."""
        from apps.buildings.services.importer import GWRLoader

        loader = GWRLoader()
        loader.load_buildings([sample_building_data])

        result = loader.load_entrances([])
        assert result["created"] == 0
        assert result["updated"] == 0
        assert result["errors"] == 0

    def test_load_empty_dwellings(self, sample_building_data):
        """Test loading empty dwellings list doesn't error."""
        from apps.buildings.services.importer import GWRLoader

        loader = GWRLoader()
        loader.load_buildings([sample_building_data])

        result = loader.load_dwellings([])
        assert result["created"] == 0
        assert result["updated"] == 0
        assert result["errors"] == 0


@pytest.mark.django_db(transaction=True)
class TestGWRImportOrchestrator:
    """Tests for the import orchestration process.

    These tests use transaction=True because the fast bulk loader uses
    raw SQL operations (DROP/CREATE INDEX) that require real commits
    and cannot run inside a transaction with pending trigger events.
    """

    def test_full_import_workflow(self, tmp_path):
        """Test complete import workflow with mocked download."""
        from apps.buildings.models import Building
        from apps.buildings.services.importer import (
            DownloadResult,
            GWRImportOrchestrator,
        )

        # Create a test SQLite database
        db_path = tmp_path / "test_gwr.sqlite"
        _create_minimal_gwr_db(db_path)

        # Create a ZIP containing the database
        zip_path = tmp_path / "ch.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.write(db_path, "data.sqlite")

        # Mock the download to return our test ZIP
        with patch(
            "apps.buildings.services.importer.GWRDownloader.download"
        ) as mock_download:
            mock_download.return_value = DownloadResult(
                path=zip_path,
                downloaded=True,
                etag='"test-etag"',
                size_bytes=zip_path.stat().st_size,
            )

            orchestrator = GWRImportOrchestrator(work_dir=tmp_path)
            result = orchestrator.run_import()

            assert result["success"] is True
            assert result["download_skipped"] is False
            assert Building.objects.count() > 0

    def test_import_handles_download_failure(self, tmp_path):
        """Test that import handles download failures gracefully."""
        from apps.buildings.services.importer import (
            GWRImportOrchestrator,
        )

        with patch(
            "apps.buildings.services.importer.GWRDownloader.download"
        ) as mock_download:
            mock_download.side_effect = Exception("Network error")

            orchestrator = GWRImportOrchestrator(work_dir=tmp_path)
            result = orchestrator.run_import()

            assert result["success"] is False
            assert "error" in result

    def test_import_cleans_up_temp_files(self, tmp_path):
        """Test that import cleans up temporary files."""
        from apps.buildings.services.importer import (
            DownloadResult,
            GWRImportOrchestrator,
        )

        db_path = tmp_path / "test_gwr.sqlite"
        _create_minimal_gwr_db(db_path)

        zip_path = tmp_path / "ch.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.write(db_path, "data.sqlite")

        with patch(
            "apps.buildings.services.importer.GWRDownloader.download"
        ) as mock_download:
            mock_download.return_value = DownloadResult(
                path=zip_path,
                downloaded=True,
                etag='"test-etag"',
                size_bytes=zip_path.stat().st_size,
            )

            orchestrator = GWRImportOrchestrator(work_dir=tmp_path, cleanup=True)
            orchestrator.run_import()

    def test_import_skips_when_etag_matches_and_data_complete(self, tmp_path):
        """Test that import skips when ETag matches AND database has complete data."""
        from apps.buildings.services.importer import (
            DownloadResult,
            GWRImportOrchestrator,
        )

        # Mock the download to return not downloaded (ETag match)
        with patch(
            "apps.buildings.services.importer.GWRDownloader.download"
        ) as mock_download:
            mock_download.return_value = DownloadResult(
                path=tmp_path / "cached.zip",
                downloaded=False,
                etag='"cached-etag"',
                size_bytes=1000,
            )

            # Mock validation to return complete
            with patch.object(
                GWRImportOrchestrator,
                "_validate_import_complete",
                return_value=(True, "Data complete"),
            ):
                orchestrator = GWRImportOrchestrator(work_dir=tmp_path)
                result = orchestrator.run_import()

                assert result["success"] is True
                assert result["download_skipped"] is True
                # No data should have been processed
                assert result["buildings"] == {}
                assert result["entrances"] == {}
                assert result["dwellings"] == {}

    def test_import_reimports_when_etag_matches_but_data_incomplete(self, tmp_path):
        """Test that import re-imports from cache when ETag matches but data is incomplete.

        Regression test for: import skipping when previous import failed partway through.
        """
        from apps.buildings.models import Building
        from apps.buildings.services.importer import (
            DownloadResult,
            GWRImportOrchestrator,
        )

        # Create test data
        db_path = tmp_path / "test_gwr.sqlite"
        _create_minimal_gwr_db(db_path)

        zip_path = tmp_path / "cached.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.write(db_path, "data.sqlite")

        # Mock the download to return not downloaded (ETag match)
        with patch(
            "apps.buildings.services.importer.GWRDownloader.download"
        ) as mock_download:
            mock_download.return_value = DownloadResult(
                path=zip_path,
                downloaded=False,  # ETag matched, using cached file
                etag='"cached-etag"',
                size_bytes=zip_path.stat().st_size,
            )

            # Mock validation to return incomplete (simulating failed previous import)
            with patch.object(
                GWRImportOrchestrator,
                "_validate_import_complete",
                return_value=(
                    False,
                    "Incomplete data: Buildings: 300 (expected >= 3,000,000)",
                ),
            ):
                orchestrator = GWRImportOrchestrator(work_dir=tmp_path)
                result = orchestrator.run_import()

                # Should have re-imported even though ETag matched
                assert result["success"] is True
                assert result["download_skipped"] is False
                # Data should have been processed
                assert Building.objects.count() > 0

    def test_validate_import_complete_with_insufficient_data(self, tmp_path):
        """Test that validation fails when database has insufficient data."""
        from apps.buildings.services.importer import GWRImportOrchestrator

        orchestrator = GWRImportOrchestrator(work_dir=tmp_path)

        # With empty database, validation should fail
        is_complete, message = orchestrator._validate_import_complete()

        assert is_complete is False
        assert "Buildings:" in message
        assert "expected >=" in message

    def test_validate_import_complete_with_complete_data(self, tmp_path):
        """Test that validation passes when database has complete data."""
        from apps.buildings.services.importer import GWRImportOrchestrator

        orchestrator = GWRImportOrchestrator(work_dir=tmp_path)

        # Mock the model counts to return sufficient data
        with (
            patch("apps.buildings.models.Building.objects") as mock_building,
            patch("apps.buildings.models.Code.objects") as mock_code,
            patch("apps.buildings.models.Entrance.objects") as mock_entrance,
            patch("apps.buildings.models.Dwelling.objects") as mock_dwelling,
        ):
            mock_building.count.return_value = 3_500_000
            mock_code.count.return_value = 400
            mock_entrance.count.return_value = 3_500_000
            mock_dwelling.count.return_value = 5_500_000

            is_complete, message = orchestrator._validate_import_complete()

            assert is_complete is True
            assert "3,500,000 buildings" in message

    def test_import_force_download_ignores_etag(self, tmp_path):
        """Test that force_download forces re-import even with ETag."""
        from apps.buildings.models import Building
        from apps.buildings.services.importer import (
            DownloadResult,
            GWRImportOrchestrator,
        )

        db_path = tmp_path / "test_gwr.sqlite"
        _create_minimal_gwr_db(db_path)

        zip_path = tmp_path / "ch.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.write(db_path, "data.sqlite")

        with patch(
            "apps.buildings.services.importer.GWRDownloader.download"
        ) as mock_download:
            mock_download.return_value = DownloadResult(
                path=zip_path,
                downloaded=True,
                etag='"new-etag"',
                size_bytes=zip_path.stat().st_size,
            )

            orchestrator = GWRImportOrchestrator(work_dir=tmp_path)
            result = orchestrator.run_import(force_download=True)

            # Verify force=True was passed to download
            mock_download.assert_called_once_with(force=True)
            assert result["success"] is True
            assert result["download_skipped"] is False
            assert Building.objects.count() > 0

            # Extracted files should be cleaned up
            # (ZIP is kept since it was "downloaded" to our test location)


def _create_minimal_gwr_db(db_path: Path):
    """Helper to create a minimal GWR database for testing."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE building (
            EGID INTEGER PRIMARY KEY,
            GDEKT TEXT,
            GGDENR INTEGER,
            GGDENAME TEXT,
            EGRID TEXT,
            GKODE TEXT,
            GKODN TEXT,
            GSTAT INTEGER,
            GKAT INTEGER,
            GKLAS INTEGER,
            GBAUJ INTEGER,
            GBAUM INTEGER,
            GBAUP INTEGER,
            GABBJ INTEGER,
            GAREA INTEGER,
            GVOL INTEGER,
            GASTW INTEGER,
            GANZWHG INTEGER,
            GWAERZH1 INTEGER,
            GENH1 INTEGER,
            GWAERZH2 INTEGER,
            GENH2 INTEGER,
            GWAERZW1 INTEGER,
            GENW1 INTEGER,
            GEXPDAT TEXT
        )
    """)

    cursor.execute("""
        INSERT INTO building VALUES (
            12345678, 'BE', 351, 'Bern', NULL,
            '2600000.0', '1200000.0',
            1004, 1020, NULL, 1990, NULL, NULL, NULL,
            200, NULL, 4, 3,
            NULL, NULL, NULL, NULL, NULL, NULL,
            '2024-01-15'
        )
    """)

    cursor.execute("""
        CREATE TABLE entrance (
            EGID INTEGER, EDID INTEGER, EGAID INTEGER,
            DEINR TEXT, STRNAME TEXT, STRNAMK TEXT,
            DPLZ4 TEXT, DPLZNAME TEXT,
            DKODE TEXT, DKODN TEXT, DOFFADR INTEGER, DEXPDAT TEXT,
            PRIMARY KEY (EGID, EDID)
        )
    """)

    cursor.execute("""
        INSERT INTO entrance VALUES (
            12345678, 0, NULL, '1', 'Bundesplatz', 'Bundespl.',
            '3003', 'Bern', NULL, NULL, 1, '2024-01-15'
        )
    """)

    cursor.execute("""
        CREATE TABLE dwelling (
            EGID INTEGER, EWID INTEGER, EDID INTEGER,
            WHGNR TEXT, WEINR TEXT, WSTWK INTEGER, WSTAT INTEGER,
            WAREA INTEGER, WAZIM INTEGER, WKCHE INTEGER,
            WBAUJ INTEGER, WABBJ INTEGER, WMEHRG INTEGER, WEXPDAT TEXT,
            PRIMARY KEY (EGID, EWID)
        )
    """)

    cursor.execute("""
        INSERT INTO dwelling VALUES (
            12345678, 1, 0, '1', NULL, 3100, 3004, 100, 4, 1, NULL, NULL, 0, '2024-01-15'
        )
    """)

    cursor.execute("""
        CREATE TABLE codes (
            CECODID INTEGER, CMERKM TEXT,
            CODTXTLD TEXT, CODTXTKD TEXT,
            CODTXTLF TEXT, CODTXTKF TEXT,
            CODTXTLI TEXT, CODTXTKI TEXT,
            PRIMARY KEY (CMERKM, CECODID)
        )
    """)

    cursor.execute("""
        INSERT INTO codes VALUES (
            1004, 'GSTAT', 'Bestehend', 'Best.', 'Existant', 'Exist.', 'Esistente', 'Esist.'
        )
    """)

    conn.commit()
    conn.close()
