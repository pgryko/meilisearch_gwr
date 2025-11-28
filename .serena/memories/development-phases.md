# Development Phases - TDD Approach

## Phase 1: Foundation (COMPLETED)
- [x] Docker Compose setup (PostgreSQL/PostGIS, Meilisearch, Redis)
- [x] Django project scaffold with uv
- [x] Test infrastructure (pytest, pytest-django, factory_boy)
- [x] Coordinate transformation module (TDD - 22 tests passing)

## Phase 2: Data Models (TDD) - COMPLETED
- [x] Write tests for Building, Dwelling, Entrance, Code models (27 tests)
- [x] Implement models (Building, Entrance, Dwelling, Code)
- [x] Create Factory Boy factories for testing
- [x] Write tests for coordinate transformation (LV95 ↔ WGS84) - DONE in Phase 1
- [x] Implement transformation utilities - DONE in Phase 1

## Phase 3: GWR Import (TDD) - COMPLETED
- [x] Write tests for ZIP download, extraction, parsing, loading (27 tests)
- [x] Implement GWRDownloader for downloading from official source
- [x] Implement GWRExtractor for ZIP extraction
- [x] Implement GWRParser for SQLite parsing with coordinate transformation
- [x] Implement GWRLoader with bulk upsert operations
- [x] Implement GWRImportOrchestrator for full workflow
- [x] Add Celery task for scheduled imports
- [x] Add management command: `python manage.py import_gwr`

## Phase 4: Search Integration (TDD) - COMPLETED
- [x] Write tests for Meilisearch indexing (33 tests)
- [x] Implement BuildingIndexConfig with searchable, filterable, sortable attributes
- [x] Implement BuildingDocumentSerializer for Meilisearch document format
- [x] Implement BuildingIndexer for index management and bulk operations
- [x] Implement FilterBuilder for building Meilisearch filter expressions
- [x] Implement SearchService with text search, filters, geo-radius, geo-bbox
- [x] Add Celery tasks for async indexing
- [x] Add management command: `python manage.py reindex_buildings`

## Phase 5: API Layer (TDD) - COMPLETED
- [x] Write tests for building detail, list, filter endpoints (25 tests)
- [x] Write tests for search endpoints (17 tests)
- [x] Write tests for geo-query endpoints (15 tests)
- [x] Implement Django Ninja API schemas (BuildingSchema, EntranceSchema, DwellingSchema, etc.)
- [x] Implement building CRUD endpoints with filters, pagination, sorting
- [x] Implement search endpoints (full-text, autocomplete, facets)
- [x] Implement geo endpoints (radius, bbox, nearest, coordinate transform)

## Phase 6: Frontend (HTMX + Leaflet) - COMPLETED
- [x] Base templates with HTMX, Leaflet, and Tailwind CSS setup
- [x] Search page with live autocomplete and filters
- [x] Leaflet map integration with marker clustering
- [x] Building popup/detail views
- [x] Geo search via draw controls (rectangle, circle, polygon)
- [x] Building detail page with map view
- [x] Frontend views with HTMX partials
- [x] 23 frontend tests passing

## Phase 7: Polish & Deploy - COMPLETED
- [x] ASGI configuration with uvicorn for async Django
- [x] Production Dockerfile (multi-stage, non-root user)
- [x] Production docker-compose with resource limits
- [x] nginx reverse proxy with rate limiting
- [x] Production settings (security hardened)
- [x] WhiteNoise for static files
- [x] Comprehensive health check endpoint
- [x] Deployment documentation (DEPLOYMENT.md)
- [ ] User authentication flow (optional - skipped for public registry)

## Current Status
- **Phase**: Phase 7 Complete - PROJECT COMPLETE
- **Tests**: 205 tests passing (1 integration test requires Meilisearch)
- **Ready for**: Production deployment
