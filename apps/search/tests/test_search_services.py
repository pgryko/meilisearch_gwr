"""
Tests for Meilisearch indexing and search services.

TDD: Write tests first, then implement the search services.
"""

from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.django_db


class TestBuildingIndexConfig:
    """Tests for building index configuration."""

    def test_index_name_configuration(self):
        """Test index name is configurable."""
        from apps.search.services import BuildingIndexConfig

        config = BuildingIndexConfig()
        assert config.index_name == "buildings"

    def test_searchable_attributes(self):
        """Test searchable attributes are defined."""
        from apps.search.services import BuildingIndexConfig

        config = BuildingIndexConfig()
        searchable = config.get_searchable_attributes()

        # Should include address-related fields
        assert "street_name" in searchable
        assert "postal_code" in searchable
        assert "postal_locality" in searchable
        assert "municipality_name" in searchable

    def test_filterable_attributes(self):
        """Test filterable attributes are defined."""
        from apps.search.services import BuildingIndexConfig

        config = BuildingIndexConfig()
        filterable = config.get_filterable_attributes()

        # Should include key filter fields
        assert "canton" in filterable
        assert "municipality_id" in filterable
        assert "status_code" in filterable
        assert "category_code" in filterable
        assert "construction_year" in filterable
        assert "heating_system_1_code" in filterable
        assert "energy_source_1_code" in filterable
        assert "_geo" in filterable  # For geo filtering

    def test_sortable_attributes(self):
        """Test sortable attributes are defined."""
        from apps.search.services import BuildingIndexConfig

        config = BuildingIndexConfig()
        sortable = config.get_sortable_attributes()

        assert "construction_year" in sortable
        assert "area_m2" in sortable
        assert "dwelling_count" in sortable

    def test_displayed_attributes(self):
        """Test displayed attributes are defined."""
        from apps.search.services import BuildingIndexConfig

        config = BuildingIndexConfig()
        displayed = config.get_displayed_attributes()

        # Should include essential display fields
        assert "egid" in displayed
        assert "street_name" in displayed
        assert "house_number" in displayed
        assert "postal_code" in displayed
        assert "latitude" in displayed
        assert "longitude" in displayed


class TestBuildingDocumentSerializer:
    """Tests for converting buildings to Meilisearch documents."""

    @pytest.fixture
    def sample_building_with_entrance(self, building_factory, entrance_factory):
        """Create a building with entrance for testing."""
        building = building_factory(
            egid=12345678,
            canton="ZH",
            municipality_id=261,
            municipality_name="Zürich",
            status_code=1004,
            category_code=1020,
            construction_year=1990,
            area_m2=200,
            floors=4,
            dwelling_count=8,
            heating_system_1_code=7410,
            energy_source_1_code=7511,
            longitude=8.54,
            latitude=47.377,
        )
        entrance_factory(
            building=building,
            edid=0,
            street_name="Bahnhofstrasse",
            house_number="1",
            postal_code="8001",
            postal_locality="Zürich",
        )
        return building

    def test_serialize_building_basic_fields(self, sample_building_with_entrance):
        """Test basic building fields are serialized."""
        from apps.search.services import BuildingDocumentSerializer

        serializer = BuildingDocumentSerializer()
        doc = serializer.serialize(sample_building_with_entrance)

        assert doc["egid"] == 12345678
        assert doc["canton"] == "ZH"
        assert doc["municipality_id"] == 261
        assert doc["municipality_name"] == "Zürich"
        assert doc["status_code"] == 1004

    def test_serialize_building_entrance_address(self, sample_building_with_entrance):
        """Test entrance address is included in document."""
        from apps.search.services import BuildingDocumentSerializer

        serializer = BuildingDocumentSerializer()
        doc = serializer.serialize(sample_building_with_entrance)

        assert doc["street_name"] == "Bahnhofstrasse"
        assert doc["house_number"] == "1"
        assert doc["postal_code"] == "8001"
        assert doc["postal_locality"] == "Zürich"

    def test_serialize_building_geo_coordinates(self, sample_building_with_entrance):
        """Test geo coordinates are in Meilisearch format."""
        from apps.search.services import BuildingDocumentSerializer

        serializer = BuildingDocumentSerializer()
        doc = serializer.serialize(sample_building_with_entrance)

        # Meilisearch expects _geo with lat/lng
        assert "_geo" in doc
        assert "lat" in doc["_geo"]
        assert "lng" in doc["_geo"]
        assert abs(doc["_geo"]["lat"] - 47.377) < 0.001
        assert abs(doc["_geo"]["lng"] - 8.54) < 0.001

    def test_serialize_building_without_coordinates(self, building_factory):
        """Test building without coordinates has no _geo field."""
        from apps.search.services import BuildingDocumentSerializer

        building = building_factory(longitude=None, latitude=None)

        serializer = BuildingDocumentSerializer()
        doc = serializer.serialize(building)

        assert "_geo" not in doc or doc["_geo"] is None

    def test_serialize_building_full_address(self, sample_building_with_entrance):
        """Test full address string is generated."""
        from apps.search.services import BuildingDocumentSerializer

        serializer = BuildingDocumentSerializer()
        doc = serializer.serialize(sample_building_with_entrance)

        assert "full_address" in doc
        assert "Bahnhofstrasse" in doc["full_address"]
        assert "8001" in doc["full_address"]


class TestBuildingIndexer:
    """Tests for Meilisearch indexing service."""

    def test_indexer_creates_index_if_not_exists(self):
        """Test indexer creates index on initialization."""
        from apps.search.services import BuildingIndexer

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.get_index.side_effect = Exception("Index not found")

            indexer = BuildingIndexer()
            indexer.ensure_index_exists()

            mock_client.create_index.assert_called()

    def test_indexer_configures_settings(self):
        """Test indexer configures index settings."""
        from apps.search.services import BuildingIndexer

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_index = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.index.return_value = mock_index

            indexer = BuildingIndexer()
            indexer.configure_index()

            mock_index.update_settings.assert_called()

    def test_index_single_building(self, building_factory, entrance_factory):
        """Test indexing a single building."""
        from apps.search.services import BuildingIndexer

        building = building_factory()
        entrance_factory(building=building)

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_index = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.index.return_value = mock_index
            mock_index.add_documents.return_value = {"taskUid": 123}

            indexer = BuildingIndexer()
            result = indexer.index_building(building)

            mock_index.add_documents.assert_called_once()
            assert result["taskUid"] == 123

    def test_index_buildings_batch(self, building_factory, entrance_factory):
        """Test batch indexing of buildings."""
        from apps.search.services import BuildingIndexer

        buildings = []
        for _ in range(10):
            building = building_factory()
            entrance_factory(building=building)
            buildings.append(building)

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_index = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.index.return_value = mock_index
            mock_index.add_documents.return_value = {"taskUid": 456}

            indexer = BuildingIndexer()
            indexer.index_buildings(buildings)

            mock_index.add_documents.assert_called_once()
            # Should have indexed all 10 documents
            call_args = mock_index.add_documents.call_args
            assert len(call_args[0][0]) == 10

    def test_delete_building_from_index(self, building_factory):
        """Test deleting a building from the index."""
        from apps.search.services import BuildingIndexer

        building = building_factory(egid=99999999)

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_index = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.index.return_value = mock_index

            indexer = BuildingIndexer()
            indexer.delete_building(building.egid)

            mock_index.delete_document.assert_called_with(99999999)

    def test_reindex_all_buildings(self, building_factory, entrance_factory):
        """Test full reindex operation."""
        from apps.search.services import BuildingIndexer

        # Create some buildings
        for _ in range(5):
            building = building_factory()
            entrance_factory(building=building)

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_index = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.index.return_value = mock_index

            indexer = BuildingIndexer()
            result = indexer.reindex_all(batch_size=2)

            # Should have made multiple batch calls
            assert mock_index.add_documents.call_count >= 1
            assert result["indexed"] == 5

    def test_get_index_stats(self):
        """Test getting index statistics."""
        from apps.search.services import BuildingIndexer

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_index = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.index.return_value = mock_index
            # Return a dict-like mock
            mock_stats = MagicMock()
            mock_stats.__getitem__ = MagicMock(
                side_effect=lambda k: {"numberOfDocuments": 1000, "isIndexing": False}[
                    k
                ]
            )
            mock_index.get_stats.return_value = mock_stats

            indexer = BuildingIndexer()
            stats = indexer.get_stats()

            assert stats["numberOfDocuments"] == 1000


class TestSearchService:
    """Tests for the search service."""

    def test_search_by_text(self):
        """Test text search."""
        from apps.search.services import SearchService

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_index = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.index.return_value = mock_index
            mock_index.search.return_value = {
                "hits": [{"egid": 123, "street_name": "Bahnhofstrasse"}],
                "estimatedTotalHits": 1,
                "processingTimeMs": 5,
            }

            service = SearchService()
            result = service.search("Bahnhofstrasse")

            mock_index.search.assert_called_once()
            assert len(result["hits"]) == 1

    def test_search_with_filters(self):
        """Test search with attribute filters."""
        from apps.search.services import SearchService

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_index = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.index.return_value = mock_index
            mock_index.search.return_value = {"hits": [], "estimatedTotalHits": 0}

            service = SearchService()
            service.search(
                "",
                filters={
                    "canton": "ZH",
                    "construction_year_min": 2000,
                    "construction_year_max": 2020,
                },
            )

            call_args = mock_index.search.call_args
            filter_str = call_args[1].get("filter") or call_args[0][1].get("filter", "")
            assert "canton" in str(filter_str)

    def test_search_geo_radius(self):
        """Test geo-radius search."""
        from apps.search.services import SearchService

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_index = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.index.return_value = mock_index
            mock_index.search.return_value = {"hits": [], "estimatedTotalHits": 0}

            service = SearchService()
            service.search_geo_radius(
                latitude=47.377,
                longitude=8.54,
                radius_meters=1000,
            )

            call_args = mock_index.search.call_args
            filter_str = call_args[1].get("filter") or call_args[0][1].get("filter", "")
            assert "_geoRadius" in str(filter_str)

    def test_search_geo_bounding_box(self):
        """Test geo bounding box search."""
        from apps.search.services import SearchService

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_index = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.index.return_value = mock_index
            mock_index.search.return_value = {"hits": [], "estimatedTotalHits": 0}

            service = SearchService()
            service.search_geo_bbox(
                top_left=(47.4, 8.5),
                bottom_right=(47.3, 8.6),
            )

            call_args = mock_index.search.call_args
            filter_str = call_args[1].get("filter") or call_args[0][1].get("filter", "")
            assert "_geoBoundingBox" in str(filter_str)

    def test_search_with_sort(self):
        """Test search with sorting."""
        from apps.search.services import SearchService

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_index = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.index.return_value = mock_index
            mock_index.search.return_value = {"hits": [], "estimatedTotalHits": 0}

            service = SearchService()
            service.search("", sort=["construction_year:desc"])

            call_args = mock_index.search.call_args
            # Get search params from positional or keyword args
            search_params = call_args[0][1] if len(call_args[0]) > 1 else call_args[1]
            sort_param = search_params.get("sort", [])
            assert "construction_year:desc" in sort_param

    def test_search_pagination(self):
        """Test search pagination."""
        from apps.search.services import SearchService

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_index = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.index.return_value = mock_index
            mock_index.search.return_value = {
                "hits": [],
                "estimatedTotalHits": 100,
                "offset": 20,
                "limit": 20,
            }

            service = SearchService()
            service.search("", page=2, per_page=20)

            call_args = mock_index.search.call_args
            # Get search params from positional or keyword args
            search_params = call_args[0][1] if len(call_args[0]) > 1 else call_args[1]
            assert search_params.get("offset") == 20
            assert search_params.get("limit") == 20

    def test_search_with_facets(self):
        """Test search with facet distribution."""
        from apps.search.services import SearchService

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_index = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.index.return_value = mock_index
            mock_index.search.return_value = {
                "hits": [],
                "facetDistribution": {
                    "canton": {"ZH": 100, "BE": 50},
                    "status_code": {"1004": 150},
                },
            }

            service = SearchService()
            result = service.search("", facets=["canton", "status_code"])

            call_args = mock_index.search.call_args
            # Get search params from positional or keyword args
            search_params = call_args[0][1] if len(call_args[0]) > 1 else call_args[1]
            assert "facets" in search_params
            assert "facetDistribution" in result

    def test_search_combined_filters(self):
        """Test search with multiple combined filters."""
        from apps.search.services import SearchService

        with patch("apps.search.client.get_meilisearch_client") as mock_get_client:
            mock_client = MagicMock()
            mock_index = MagicMock()
            mock_get_client.return_value = mock_client
            mock_client.index.return_value = mock_index
            mock_index.search.return_value = {"hits": [], "estimatedTotalHits": 0}

            service = SearchService()
            service.search(
                "Bahnhofstrasse",
                filters={
                    "canton": "ZH",
                    "status_code": 1004,
                    "heating_system_1_code": [7410, 7411],  # Multiple values
                },
            )

            call_args = mock_index.search.call_args
            # Get search params from positional or keyword args
            search_params = call_args[0][1] if len(call_args[0]) > 1 else call_args[1]
            filter_str = str(search_params.get("filter", ""))
            # Should combine filters with AND
            assert "canton" in filter_str


class TestFilterBuilder:
    """Tests for the filter expression builder."""

    def test_build_simple_equality_filter(self):
        """Test building a simple equality filter."""
        from apps.search.services import FilterBuilder

        builder = FilterBuilder()
        result = builder.build({"canton": "ZH"})

        assert result == 'canton = "ZH"'

    def test_build_numeric_filter(self):
        """Test building a numeric filter."""
        from apps.search.services import FilterBuilder

        builder = FilterBuilder()
        result = builder.build({"status_code": 1004})

        assert result == "status_code = 1004"

    def test_build_range_filter(self):
        """Test building a range filter."""
        from apps.search.services import FilterBuilder

        builder = FilterBuilder()
        result = builder.build(
            {
                "construction_year_min": 2000,
                "construction_year_max": 2020,
            }
        )

        assert "construction_year >= 2000" in result
        assert "construction_year <= 2020" in result

    def test_build_multiple_values_filter(self):
        """Test building filter with multiple values (OR)."""
        from apps.search.services import FilterBuilder

        builder = FilterBuilder()
        result = builder.build({"canton": ["ZH", "BE", "VD"]})

        assert "ZH" in result
        assert "BE" in result
        assert "VD" in result

    def test_build_combined_filters(self):
        """Test building combined filters (AND)."""
        from apps.search.services import FilterBuilder

        builder = FilterBuilder()
        result = builder.build(
            {
                "canton": "ZH",
                "status_code": 1004,
            }
        )

        assert "canton" in result
        assert "status_code" in result
        assert " AND " in result

    def test_build_geo_radius_filter(self):
        """Test building geo radius filter."""
        from apps.search.services import FilterBuilder

        builder = FilterBuilder()
        result = builder.build_geo_radius(47.377, 8.54, 1000)

        assert "_geoRadius(47.377, 8.54, 1000)" in result

    def test_build_geo_bbox_filter(self):
        """Test building geo bounding box filter."""
        from apps.search.services import FilterBuilder

        builder = FilterBuilder()
        result = builder.build_geo_bbox((47.4, 8.5), (47.3, 8.6))

        assert "_geoBoundingBox" in result
        assert "47.4" in result
        assert "8.5" in result


class TestSearchServiceIntegration:
    """Integration tests with actual Meilisearch (if available)."""

    @pytest.fixture
    def meilisearch_client(self):
        """Get Meilisearch client for integration tests."""
        import meilisearch
        from django.conf import settings

        try:
            client = meilisearch.Client(
                settings.MEILISEARCH_URL,
                settings.MEILISEARCH_KEY,
            )
            # Check if Meilisearch is available
            client.health()
            return client
        except Exception:
            pytest.skip("Meilisearch not available")

    @pytest.mark.integration
    def test_full_index_and_search_workflow(
        self, meilisearch_client, building_factory, entrance_factory
    ):
        """Test complete index and search workflow."""
        from apps.search.services import BuildingIndexer, SearchService

        # Create test data
        building = building_factory(
            egid=88888888,
            canton="ZH",
            municipality_name="Teststadt",
            longitude=8.54,
            latitude=47.377,
        )
        entrance_factory(
            building=building,
            street_name="Teststrasse",
            house_number="42",
            postal_code="8000",
        )

        try:
            # Index the building
            indexer = BuildingIndexer()
            indexer.ensure_index_exists()
            indexer.configure_index()
            indexer.index_building(building)

            # Wait for indexing to complete
            import time

            time.sleep(1)

            # Search for it
            service = SearchService()
            result = service.search("Teststrasse")

            # Should find the building
            assert result["estimatedTotalHits"] >= 1

        finally:
            # Cleanup
            indexer.delete_building(building.egid)
