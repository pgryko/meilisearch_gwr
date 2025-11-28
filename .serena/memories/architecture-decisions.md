# Architecture Decisions Record

## ADR-001: Django + Django Ninja for API
**Decision**: Use Django with Django Ninja instead of FastAPI
**Rationale**: 
- Django's mature ORM and admin interface
- PostGIS integration via django.contrib.gis
- Built-in user authentication
- Django Ninja provides FastAPI-like syntax with Django benefits

## ADR-002: Dual Coordinate Storage
**Decision**: Store coordinates in both LV95 and WGS84
**Rationale**:
- LV95 (EPSG:2056) is the native Swiss system used by GWR
- WGS84 (EPSG:4326) is required for web maps and Meilisearch geo
- Storing both avoids runtime conversion overhead
- PostGIS handles transforms during import

## ADR-003: Meilisearch for Search
**Decision**: Use Meilisearch as the search engine
**Rationale**:
- Typo-tolerant full-text search out of the box
- Built-in geo-search (radius, bounding box)
- Faceted filtering support
- Simple deployment via Docker
- Fast indexing and querying

## ADR-004: PostgreSQL as Source of Truth
**Decision**: PostgreSQL/PostGIS is the canonical data store, Meilisearch is a read index
**Rationale**:
- PostGIS provides advanced spatial queries (polygon contains, intersects)
- Relational integrity for building/dwelling/entrance hierarchy
- Meilisearch indexed from PostgreSQL via Celery tasks
- If Meilisearch needs rebuild, PostgreSQL is the source

## ADR-005: HTMX Over SPA
**Decision**: Use Django templates with HTMX instead of React/Vue SPA
**Rationale**:
- Simpler architecture, less JavaScript
- Server-side rendering with progressive enhancement
- HTMX provides dynamic UI without full SPA complexity
- Easier to maintain for a microservice

## ADR-006: Test-Driven Development
**Decision**: TDD approach with pytest
**Rationale**:
- Complex data import logic benefits from test coverage
- Geo transformations need property-based testing (hypothesis)
- API contracts defined by tests first
- Factory Boy for test data generation

## ADR-007: UV Package Manager
**Decision**: Use uv instead of pip/poetry
**Rationale**:
- Fast dependency resolution
- Lockfile support
- Modern Python packaging
- User preference
