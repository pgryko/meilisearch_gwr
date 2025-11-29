"""
Meilisearch indexing and search services for GWR buildings.
"""

import logging
from dataclasses import dataclass, field
from typing import Any

import meilisearch

logger = logging.getLogger(__name__)


@dataclass
class BuildingIndexConfig:
    """Configuration for the buildings Meilisearch index."""

    index_name: str = "buildings"
    primary_key: str = "egid"

    def get_searchable_attributes(self) -> list[str]:
        """Get attributes that can be searched."""
        return [
            "street_name",
            "house_number",
            "postal_code",
            "postal_locality",
            "municipality_name",
            "full_address",
            "egid",
        ]

    def get_filterable_attributes(self) -> list[str]:
        """Get attributes that can be filtered."""
        return [
            "canton",
            "municipality_id",
            "status_code",
            "category_code",
            "class_code",
            "construction_year",
            "floors",
            "dwelling_count",
            "area_m2",
            "heating_system_1_code",
            "energy_source_1_code",
            "heating_system_2_code",
            "energy_source_2_code",
            "postal_code",
            "_geo",  # For geo filtering
        ]

    def get_sortable_attributes(self) -> list[str]:
        """Get attributes that can be sorted."""
        return [
            "construction_year",
            "area_m2",
            "dwelling_count",
            "floors",
            "egid",
        ]

    def get_displayed_attributes(self) -> list[str]:
        """Get attributes to display in results."""
        return [
            "egid",
            "canton",
            "municipality_id",
            "municipality_name",
            "street_name",
            "house_number",
            "postal_code",
            "postal_locality",
            "full_address",
            "status_code",
            "category_code",
            "construction_year",
            "area_m2",
            "floors",
            "dwelling_count",
            "heating_system_1_code",
            "energy_source_1_code",
            "latitude",
            "longitude",
            "_geo",
        ]

    def get_settings(self) -> dict:
        """Get complete index settings."""
        return {
            "searchableAttributes": self.get_searchable_attributes(),
            "filterableAttributes": self.get_filterable_attributes(),
            "sortableAttributes": self.get_sortable_attributes(),
            "displayedAttributes": self.get_displayed_attributes(),
            "typoTolerance": {
                "enabled": True,
                "minWordSizeForTypos": {
                    "oneTypo": 4,
                    "twoTypos": 8,
                },
            },
            "pagination": {
                "maxTotalHits": 10000,
            },
        }


class BuildingDocumentSerializer:
    """Serializes Building models to Meilisearch documents."""

    def serialize(self, building) -> dict:
        """Convert a building to a Meilisearch document.

        Args:
            building: Building model instance with prefetched entrances.

        Returns:
            Dict ready for Meilisearch indexing.
        """
        # Get primary entrance (edid=0) or first entrance
        entrance = None
        entrances = list(building.entrances.all())
        if entrances:
            entrance = next((e for e in entrances if e.edid == 0), entrances[0])

        doc = {
            "egid": building.egid,
            "canton": building.canton,
            "municipality_id": building.municipality_id,
            "municipality_name": building.municipality_name,
            "status_code": building.status_code,
            "category_code": building.category_code,
            "class_code": building.class_code,
            "construction_year": building.construction_year,
            "area_m2": building.area_m2,
            "floors": building.floors,
            "dwelling_count": building.dwelling_count,
            "heating_system_1_code": building.heating_system_1_code,
            "energy_source_1_code": building.energy_source_1_code,
            "heating_system_2_code": building.heating_system_2_code,
            "energy_source_2_code": building.energy_source_2_code,
            "latitude": building.latitude,
            "longitude": building.longitude,
        }

        # Add entrance address if available
        if entrance:
            doc["street_name"] = entrance.street_name
            doc["house_number"] = entrance.house_number
            doc["postal_code"] = entrance.postal_code
            doc["postal_locality"] = entrance.postal_locality

            # Build full address string
            address_parts = []
            if entrance.street_name:
                street = entrance.street_name
                if entrance.house_number:
                    street = f"{street} {entrance.house_number}"
                address_parts.append(street)
            if entrance.postal_code or entrance.postal_locality:
                location = " ".join(
                    filter(None, [entrance.postal_code, entrance.postal_locality])
                )
                address_parts.append(location)
            doc["full_address"] = ", ".join(address_parts)
        else:
            doc["street_name"] = None
            doc["house_number"] = None
            doc["postal_code"] = None
            doc["postal_locality"] = None
            doc["full_address"] = building.municipality_name

        # Add geo coordinates in Meilisearch format
        if building.latitude is not None and building.longitude is not None:
            doc["_geo"] = {
                "lat": building.latitude,
                "lng": building.longitude,
            }

        return doc

    def serialize_batch(self, buildings) -> list[dict]:
        """Serialize multiple buildings."""
        return [self.serialize(b) for b in buildings]


class BuildingIndexer:
    """Handles indexing buildings in Meilisearch."""

    def __init__(self, config: BuildingIndexConfig | None = None):
        self.config = config or BuildingIndexConfig()
        self.serializer = BuildingDocumentSerializer()

    @property
    def client(self) -> meilisearch.Client:
        """Get Meilisearch client from singleton."""
        from apps.search.client import get_meilisearch_client

        return get_meilisearch_client()

    @property
    def index(self):
        """Get the buildings index."""
        return self.client.index(self.config.index_name)

    def ensure_index_exists(self) -> None:
        """Create the index if it doesn't exist."""
        try:
            self.client.get_index(self.config.index_name)
            logger.info(f"Index '{self.config.index_name}' exists")
        except Exception:
            logger.info(f"Creating index '{self.config.index_name}'")
            self.client.create_index(
                self.config.index_name,
                {"primaryKey": self.config.primary_key},
            )

    def configure_index(self) -> dict:
        """Configure index settings."""
        logger.info(f"Configuring index '{self.config.index_name}'")
        task = self.index.update_settings(self.config.get_settings())
        return task

    def index_building(self, building) -> dict:
        """Index a single building.

        Args:
            building: Building model instance.

        Returns:
            Meilisearch task info.
        """
        doc = self.serializer.serialize(building)
        return self.index.add_documents([doc], self.config.primary_key)

    def index_buildings(self, buildings, batch_size: int = 1000) -> dict:
        """Index multiple buildings.

        Args:
            buildings: Iterable of Building model instances.
            batch_size: Documents per batch.

        Returns:
            Meilisearch task info.
        """
        docs = self.serializer.serialize_batch(buildings)
        return self.index.add_documents(docs, self.config.primary_key)

    def delete_building(self, egid: int) -> dict:
        """Delete a building from the index.

        Args:
            egid: Building EGID to delete.

        Returns:
            Meilisearch task info.
        """
        return self.index.delete_document(egid)

    def delete_all(self) -> dict:
        """Delete all documents from the index."""
        return self.index.delete_all_documents()

    def reindex_all(self, batch_size: int = 5000) -> dict:
        """Reindex all buildings from the database.

        Args:
            batch_size: Documents per batch.

        Returns:
            Statistics about the reindex operation.
        """
        from apps.buildings.models import Building

        logger.info("Starting full reindex")

        # Clear existing documents and wait for completion
        delete_task = self.delete_all()
        task_uid = getattr(delete_task, "task_uid", None) or getattr(
            delete_task, "taskUid", None
        )
        if task_uid:
            self.client.wait_for_task(task_uid)

        total_indexed = 0
        queryset = Building.objects.prefetch_related("entrances").iterator(
            chunk_size=batch_size
        )

        batch = []
        for building in queryset:
            batch.append(building)
            if len(batch) >= batch_size:
                self.index_buildings(batch)
                total_indexed += len(batch)
                logger.info(f"Indexed {total_indexed} buildings")
                batch = []

        # Index remaining
        if batch:
            self.index_buildings(batch)
            total_indexed += len(batch)

        logger.info(f"Reindex complete: {total_indexed} buildings indexed")
        return {"indexed": total_indexed}

    def reindex_with_swap(self, batch_size: int = 5000) -> dict:
        """Zero-downtime reindex using index swap.

        Creates a temporary index, populates it, then atomically swaps
        with the production index. This ensures search remains available
        throughout the reindex process.

        Args:
            batch_size: Documents per batch.

        Returns:
            Statistics about the reindex operation.
        """
        import time

        from apps.buildings.models import Building

        # Generate temporary index name with timestamp
        temp_index_name = f"{self.config.index_name}_temp_{int(time.time())}"

        logger.info(f"Starting zero-downtime reindex to temp index '{temp_index_name}'")

        # Create and configure temp index
        self.client.create_index(
            temp_index_name, {"primaryKey": self.config.primary_key}
        )
        temp_index = self.client.index(temp_index_name)

        # Wait for index creation and apply settings
        task = temp_index.update_settings(self.config.get_settings())
        self.client.wait_for_task(task.task_uid)

        # Index all buildings to temp index
        total_indexed = 0
        queryset = Building.objects.prefetch_related("entrances").iterator(
            chunk_size=batch_size
        )

        batch = []
        for building in queryset:
            batch.append(building)
            if len(batch) >= batch_size:
                docs = self.serializer.serialize_batch(batch)
                task = temp_index.add_documents(docs, self.config.primary_key)
                self.client.wait_for_task(task.task_uid)
                total_indexed += len(batch)
                logger.info(f"Indexed {total_indexed} buildings to temp index")
                batch = []

        # Index remaining
        if batch:
            docs = self.serializer.serialize_batch(batch)
            task = temp_index.add_documents(docs, self.config.primary_key)
            self.client.wait_for_task(task.task_uid)
            total_indexed += len(batch)

        logger.info(f"Temp index complete: {total_indexed} buildings")

        # Atomic swap - this is instantaneous for users
        swap_task = self.client.swap_indexes(
            [(temp_index_name, self.config.index_name)]
        )
        self.client.wait_for_task(swap_task.task_uid)

        # Delete old index (now named temp_index_name after swap)
        try:
            self.client.delete_index(temp_index_name)
        except Exception as e:
            logger.warning(f"Could not delete old index {temp_index_name}: {e}")

        logger.info(
            f"Swap complete: {self.config.index_name} now has {total_indexed} documents"
        )
        return {"indexed": total_indexed, "swapped": True}

    def get_stats(self) -> dict:
        """Get index statistics."""
        return self.index.get_stats()


class FilterBuilder:
    """Builds Meilisearch filter expressions."""

    # Map of filter keys to field names (for range filters)
    RANGE_FILTERS = {
        "construction_year_min": ("construction_year", ">="),
        "construction_year_max": ("construction_year", "<="),
        "area_min": ("area_m2", ">="),
        "area_max": ("area_m2", "<="),
        "floors_min": ("floors", ">="),
        "floors_max": ("floors", "<="),
        "dwelling_count_min": ("dwelling_count", ">="),
        "dwelling_count_max": ("dwelling_count", "<="),
    }

    def build(self, filters: dict) -> str:
        """Build a filter expression from a dict of filters.

        Args:
            filters: Dict mapping field names to values.
                     Lists create OR conditions.
                     Special keys like 'construction_year_min' create range filters.

        Returns:
            Meilisearch filter string.
        """
        conditions = []

        for key, value in filters.items():
            if value is None:
                continue

            # Handle range filters
            if key in self.RANGE_FILTERS:
                field, operator = self.RANGE_FILTERS[key]
                conditions.append(f"{field} {operator} {value}")
            # Handle list values (OR condition)
            elif isinstance(value, list):
                or_conditions = []
                for v in value:
                    or_conditions.append(self._format_condition(key, v))
                if or_conditions:
                    conditions.append(f"({' OR '.join(or_conditions)})")
            # Handle single value
            else:
                conditions.append(self._format_condition(key, value))

        return " AND ".join(conditions)

    def _format_condition(self, field: str, value: Any) -> str:
        """Format a single filter condition."""
        if isinstance(value, str):
            # Escape quotes in strings
            escaped = value.replace('"', '\\"')
            return f'{field} = "{escaped}"'
        elif isinstance(value, bool):
            return f"{field} = {str(value).lower()}"
        else:
            return f"{field} = {value}"

    def build_geo_radius(
        self, latitude: float, longitude: float, radius_meters: int
    ) -> str:
        """Build a geo radius filter.

        Args:
            latitude: Center latitude.
            longitude: Center longitude.
            radius_meters: Search radius in meters.

        Returns:
            Meilisearch geo radius filter string.
        """
        return f"_geoRadius({latitude}, {longitude}, {radius_meters})"

    def build_geo_bbox(
        self, top_left: tuple[float, float], bottom_right: tuple[float, float]
    ) -> str:
        """Build a geo bounding box filter.

        Args:
            top_left: (latitude, longitude) of top-left corner.
            bottom_right: (latitude, longitude) of bottom-right corner.

        Returns:
            Meilisearch geo bounding box filter string.
        """
        return (
            f"_geoBoundingBox([{top_left[0]}, {top_left[1]}], "
            f"[{bottom_right[0]}, {bottom_right[1]}])"
        )


@dataclass
class SearchResult:
    """Container for search results."""

    hits: list[dict] = field(default_factory=list)
    estimated_total_hits: int = 0
    processing_time_ms: int = 0
    offset: int = 0
    limit: int = 20
    facet_distribution: dict = field(default_factory=dict)


class SearchService:
    """Handles search queries against the Meilisearch index."""

    def __init__(self, config: BuildingIndexConfig | None = None):
        self.config = config or BuildingIndexConfig()
        self.filter_builder = FilterBuilder()

    @property
    def client(self) -> meilisearch.Client:
        """Get Meilisearch client from singleton."""
        from apps.search.client import get_meilisearch_client

        return get_meilisearch_client()

    @property
    def index(self):
        """Get the buildings index."""
        return self.client.index(self.config.index_name)

    def search(
        self,
        query: str = "",
        filters: dict | None = None,
        sort: list[str] | None = None,
        page: int = 1,
        per_page: int = 20,
        facets: list[str] | None = None,
        highlight_fields: list[str] | None = None,
    ) -> dict:
        """Perform a search query.

        Args:
            query: Text search query.
            filters: Dict of filters to apply.
            sort: List of sort expressions (e.g., ['construction_year:desc']).
            page: Page number (1-indexed).
            per_page: Results per page.
            facets: List of facet fields to include.
            highlight_fields: Fields to highlight matches in.

        Returns:
            Meilisearch search response.
        """
        search_params = {
            "offset": (page - 1) * per_page,
            "limit": per_page,
        }

        # Build filter expression
        if filters:
            filter_expr = self.filter_builder.build(filters)
            if filter_expr:
                search_params["filter"] = filter_expr

        # Add sort
        if sort:
            search_params["sort"] = sort

        # Add facets
        if facets:
            search_params["facets"] = facets

        # Add highlighting
        if highlight_fields:
            search_params["attributesToHighlight"] = highlight_fields

        result = self.index.search(query, search_params)
        return result

    def search_geo_radius(
        self,
        latitude: float,
        longitude: float,
        radius_meters: int,
        query: str = "",
        filters: dict | None = None,
        sort: list[str] | None = None,
        page: int = 1,
        per_page: int = 20,
    ) -> dict:
        """Search within a radius of a point.

        Args:
            latitude: Center point latitude.
            longitude: Center point longitude.
            radius_meters: Search radius in meters.
            query: Optional text query.
            filters: Additional filters.
            sort: Sort expressions.
            page: Page number.
            per_page: Results per page.

        Returns:
            Meilisearch search response.
        """
        # Build combined filter
        geo_filter = self.filter_builder.build_geo_radius(
            latitude, longitude, radius_meters
        )

        combined_filters = []
        combined_filters.append(geo_filter)

        if filters:
            attr_filter = self.filter_builder.build(filters)
            if attr_filter:
                combined_filters.append(attr_filter)

        search_params = {
            "filter": " AND ".join(combined_filters),
            "offset": (page - 1) * per_page,
            "limit": per_page,
        }

        if sort:
            search_params["sort"] = sort

        return self.index.search(query, search_params)

    def search_geo_bbox(
        self,
        top_left: tuple[float, float],
        bottom_right: tuple[float, float],
        query: str = "",
        filters: dict | None = None,
        sort: list[str] | None = None,
        page: int = 1,
        per_page: int = 20,
    ) -> dict:
        """Search within a bounding box.

        Args:
            top_left: (latitude, longitude) of top-left corner.
            bottom_right: (latitude, longitude) of bottom-right corner.
            query: Optional text query.
            filters: Additional filters.
            sort: Sort expressions.
            page: Page number.
            per_page: Results per page.

        Returns:
            Meilisearch search response.
        """
        geo_filter = self.filter_builder.build_geo_bbox(top_left, bottom_right)

        combined_filters = [geo_filter]
        if filters:
            attr_filter = self.filter_builder.build(filters)
            if attr_filter:
                combined_filters.append(attr_filter)

        search_params = {
            "filter": " AND ".join(combined_filters),
            "offset": (page - 1) * per_page,
            "limit": per_page,
        }

        if sort:
            search_params["sort"] = sort

        return self.index.search(query, search_params)

    def autocomplete(
        self,
        query: str,
        limit: int = 10,
    ) -> list[dict]:
        """Get autocomplete suggestions.

        Args:
            query: Partial query string.
            limit: Maximum suggestions.

        Returns:
            List of suggestion hits.
        """
        result = self.index.search(
            query,
            {
                "limit": limit,
                "attributesToRetrieve": [
                    "egid",
                    "street_name",
                    "house_number",
                    "postal_code",
                    "postal_locality",
                    "full_address",
                ],
            },
        )
        return result.get("hits", [])
