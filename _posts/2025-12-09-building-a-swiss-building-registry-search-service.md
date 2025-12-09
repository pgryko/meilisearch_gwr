---
layout: post
title: "Building a Swiss Building Registry Search Service with Meilisearch and Django"
date: 2025-12-09
author: Philip Maybank
categories: [python, django, search, geospatial]
tags: [meilisearch, postgis, htmx, leaflet, gwr, switzerland, full-text-search]
description: "How we built a modern search service for Switzerland's 3.3 million buildings using Meilisearch, PostGIS, and Django"
---

Switzerland maintains one of the world's most comprehensive building registries—the **Gebäude- und Wohnungsregister (GWR)**. This federal database contains detailed information on over 3.3 million buildings, 3.4 million entrances, and 5.2 million dwellings. But accessing this data programmatically? That's where things get interesting.

In this post, I'll walk through how we built a modern, full-text search service that makes this massive dataset instantly searchable with typo tolerance, geospatial queries, and an interactive map interface.

## The Challenge

The GWR dataset is impressive in scale:

| Data Type | Count |
|-----------|-------|
| Buildings | 3,334,910 |
| Entrances | 3,427,185 |
| Dwellings | 5,287,674 |
| Code Types | 405 |

Each building record contains rich metadata: construction year, floor count, area, heating systems, energy sources, and precise coordinates in both Swiss (LV95) and standard (WGS84) coordinate systems.

The challenge was building a search service that could:

1. **Search instantly** across millions of records with typo tolerance
2. **Filter flexibly** by canton, construction year, heating type, and dozens of other attributes
3. **Query spatially** to find buildings within a radius or bounding box
4. **Display visually** on an interactive map without melting the browser

## Architecture Overview

We settled on a pragmatic architecture that separates concerns cleanly:

```
┌─────────────────────────────────────────────────────────────┐
│                     Browser (HTMX + Leaflet)                │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│                    nginx (Reverse Proxy)                     │
└──────────────────────────┬──────────────────────────────────┘
                           │
         ┌─────────────────┼─────────────────┐
         │                 │                 │
    ┌────▼─────┐      ┌────▼─────┐     ┌────▼──────┐
    │PostgreSQL│      │Meilisearch│    │   Redis   │
    │ + PostGIS│      │ (Search)  │    │ (Cache)   │
    └──────────┘      └───────────┘    └───────────┘
```

**PostgreSQL + PostGIS** serves as the source of truth, storing the complete GWR dataset with spatial indexes for geographic queries.

**Meilisearch** handles full-text search, providing sub-50ms response times with typo tolerance and faceted filtering across millions of documents.

**Redis** provides caching and serves as the message broker for Celery background tasks.

## Why Meilisearch?

We evaluated several search engines, but Meilisearch stood out for this use case:

1. **Typo tolerance out of the box**: Users searching for "Zürich" will find results even if they type "Zurich" or "Zuerich"
2. **Blazing fast**: Sub-50ms searches across millions of documents
3. **Simple deployment**: Single binary, no JVM, minimal configuration
4. **Geo-search built in**: Native support for radius and bounding box queries
5. **Faceted search**: Get filter distributions without separate queries

Here's how we configure the search index:

```python
MEILISEARCH_SETTINGS = {
    "searchableAttributes": [
        "street_name",
        "house_number",
        "postal_code",
        "municipality_name",
        "full_address",
        "egid",
    ],
    "filterableAttributes": [
        "canton",
        "municipality_id",
        "status_code",
        "category_code",
        "construction_year",
        "heating_system_1_code",
        "energy_source_1_code",
        "_geo",
    ],
    "sortableAttributes": [
        "construction_year",
        "area",
        "dwelling_count",
        "floors",
    ],
}
```

## The Search Service

The core search service wraps Meilisearch with a clean Python interface:

```python
class SearchService:
    def __init__(self, client: meilisearch.Client):
        self.client = client
        self.index = client.index("buildings")

    def search(
        self,
        query: str,
        filters: dict | None = None,
        sort: list[str] | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> SearchResult:
        search_params = {
            "limit": limit,
            "offset": offset,
            "attributesToRetrieve": ["*"],
        }

        if filters:
            search_params["filter"] = self._build_filter_string(filters)

        if sort:
            search_params["sort"] = sort

        result = self.index.search(query, search_params)

        return SearchResult(
            hits=result["hits"],
            total=result["estimatedTotalHits"],
            processing_time_ms=result["processingTimeMs"],
        )
```

## Geospatial Queries

For spatial searches, we use both Meilisearch's built-in geo-search and PostGIS for more complex queries.

**Radius search with Meilisearch:**

```python
def search_radius(
    self,
    lat: float,
    lng: float,
    radius_meters: int,
    query: str = "",
) -> list[Building]:
    return self.index.search(
        query,
        {
            "filter": f"_geoRadius({lat}, {lng}, {radius_meters})",
            "limit": 1000,
        }
    )
```

**Nearest building with PostGIS:**

```python
def get_nearest_buildings(
    lat: float,
    lng: float,
    limit: int = 5,
) -> QuerySet[Building]:
    point = Point(lng, lat, srid=4326)
    return (
        Building.objects
        .annotate(distance=Distance("location", point))
        .order_by("distance")[:limit]
    )
```

## Coordinate Transformation

Swiss authorities use the LV95 coordinate system (EPSG:2056), but web maps expect WGS84 (EPSG:4326). We handle this transparently:

```python
from pyproj import Transformer

# LV95 (Swiss) to WGS84 (Web)
transformer = Transformer.from_crs("EPSG:2056", "EPSG:4326", always_xy=True)

def lv95_to_wgs84(e: float, n: float) -> tuple[float, float]:
    """Convert Swiss LV95 coordinates to WGS84."""
    lng, lat = transformer.transform(e, n)
    return lat, lng
```

## Frontend: HTMX + Leaflet

We chose **HTMX** for the frontend to keep things simple—no build step, no JavaScript framework complexity. Combined with **Leaflet** for maps and **Tailwind CSS** for styling, we get a responsive, modern interface.

The search form uses HTMX to fetch results without full page reloads:

```html
<input
    type="search"
    name="q"
    hx-get="/search/"
    hx-trigger="keyup changed delay:300ms"
    hx-target="#search-results"
    placeholder="Search addresses..."
/>

<div id="search-results">
    <!-- Results loaded here via HTMX -->
</div>
```

For the map, we use Leaflet with marker clustering to handle thousands of points:

```javascript
const map = L.map('map').setView([46.8, 8.2], 8);
const markers = L.markerClusterGroup();

function loadBuildings(bounds) {
    fetch(`/api/v1/search/buildings/bbox/?${bounds}`)
        .then(res => res.json())
        .then(data => {
            markers.clearLayers();
            data.hits.forEach(building => {
                const marker = L.marker([building.lat, building.lng]);
                marker.bindPopup(buildingPopup(building));
                markers.addLayer(marker);
            });
        });
}
```

## Data Import Pipeline

Importing 3.3 million buildings requires careful orchestration. We use Django management commands with batch processing:

```python
@transaction.atomic
def import_buildings(sqlite_path: str, batch_size: int = 10000):
    """Import buildings from GWR SQLite database."""

    conn = sqlite3.connect(sqlite_path)
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM buildings")

    batch = []
    for row in cursor:
        building = transform_row_to_building(row)
        batch.append(building)

        if len(batch) >= batch_size:
            Building.objects.bulk_create(batch, ignore_conflicts=True)
            batch = []

    if batch:
        Building.objects.bulk_create(batch, ignore_conflicts=True)
```

After database import, we reindex to Meilisearch with zero-downtime swapping:

```python
def reindex_with_zero_downtime():
    """Reindex without search interruption."""
    temp_index = f"buildings_{uuid4().hex[:8]}"

    # Create and populate temporary index
    client.create_index(temp_index, {"primaryKey": "egid"})
    populate_index(temp_index)

    # Atomic swap
    client.swap_indexes([
        {"indexes": ["buildings", temp_index]}
    ])

    # Cleanup
    client.delete_index(temp_index)
```

## API Design

We use **Django Ninja** for the REST API—it's fast, has great OpenAPI support, and feels more Pythonic than Django REST Framework:

```python
from ninja import NinjaAPI, Query

api = NinjaAPI(title="GWR Search API", version="1.0.0")

@api.get("/search/buildings/", response=SearchResponse)
def search_buildings(
    request,
    q: str = "",
    canton: str | None = None,
    construction_year_min: int | None = None,
    construction_year_max: int | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    filters = build_filters(canton, construction_year_min, construction_year_max)
    return search_service.search(q, filters, limit=limit, offset=offset)
```

## Deployment

The entire stack runs in Docker containers, orchestrated with Docker Compose:

```yaml
services:
  web:
    build: .
    environment:
      - DATABASE_URL=postgis://user:pass@db:5432/gwr
      - MEILISEARCH_URL=http://meilisearch:7700
    depends_on:
      - db
      - meilisearch
      - redis

  db:
    image: postgis/postgis:16-3.4
    volumes:
      - postgres_data:/var/lib/postgresql/data

  meilisearch:
    image: getmeili/meilisearch:v1.11
    volumes:
      - meilisearch_data:/meili_data

  redis:
    image: redis:8-alpine
```

## Performance Results

With this architecture, we achieve:

- **Search latency**: < 50ms for full-text queries across 3.3M documents
- **Autocomplete**: < 30ms response time
- **Geo queries**: < 100ms for radius searches returning 1000+ results
- **Import time**: ~15 minutes for full dataset refresh

## What We Learned

1. **Meilisearch is production-ready**: For document search at this scale, it's a compelling alternative to Elasticsearch with far less operational complexity.

2. **HTMX simplifies everything**: We got 90% of SPA interactivity with 10% of the complexity. No build step, no state management headaches.

3. **PostGIS and Meilisearch complement each other**: Use Meilisearch for search-first queries, PostGIS for complex spatial analysis.

4. **Batch everything**: When dealing with millions of records, batch inserts and chunked processing are essential.

5. **Plan for zero-downtime updates**: Index swapping in Meilisearch makes this straightforward.

## Try It Yourself

The project is open source under the MIT license. To get started:

```bash
git clone https://github.com/pgryko/meilisearch_gwr.git
cd meilisearch_gwr
docker compose up -d
python manage.py import_gwr
python manage.py reindex_buildings
```

Then visit `http://localhost:8000` to explore Switzerland's building registry.

---

*Have questions or suggestions? Open an issue on [GitHub](https://github.com/pgryko/meilisearch_gwr) or reach out on Twitter.*
