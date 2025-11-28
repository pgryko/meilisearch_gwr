# Project Structure

```
meilisearch_gwr/
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml              # uv managed
├── uv.lock
├── README.md
├── .env.example
│
├── config/
│   ├── __init__.py
│   ├── settings/
│   │   ├── base.py
│   │   ├── local.py
│   │   └── test.py
│   ├── urls.py
│   └── wsgi.py
│
├── apps/
│   ├── buildings/              # Core domain models
│   │   ├── models.py           # Building, Dwelling, Entrance
│   │   ├── tests/
│   │   │   ├── test_models.py
│   │   │   └── test_api.py
│   │   └── api.py              # Ninja router
│   │
│   ├── search/                 # Meilisearch integration
│   │   ├── client.py           # Meilisearch client wrapper
│   │   ├── indexers.py         # Index building logic
│   │   ├── tests/
│   │   │   ├── test_indexing.py
│   │   │   └── test_search.py
│   │   └── api.py
│   │
│   ├── geodata/                # Spatial queries & map data
│   │   ├── services.py         # Geo queries, coord transforms
│   │   ├── tests/
│   │   │   └── test_geo_queries.py
│   │   └── api.py
│   │
│   ├── importer/               # GWR data import
│   │   ├── parsers.py          # ZIP/XML parsing
│   │   ├── loaders.py          # DB loading logic
│   │   ├── tasks.py            # Celery tasks
│   │   └── tests/
│   │       ├── test_parsers.py
│   │       └── test_loaders.py
│   │
│   └── accounts/               # User auth
│       ├── models.py
│       └── tests/
│
├── templates/
│   ├── base.html
│   ├── buildings/
│   │   ├── search.html         # Main search page
│   │   ├── detail.html
│   │   └── partials/           # HTMX partials
│   │       ├── results_list.html
│   │       └── map_popup.html
│   └── map/
│       └── index.html          # Full map view
│
├── static/
│   ├── css/
│   ├── js/
│   │   └── map.js              # Leaflet initialization
│   └── img/
│
├── tasks/                      # Celery task definitions
│   └── gwr_sync.py
│
├── tests/                      # Integration/E2E tests
│   ├── conftest.py             # pytest fixtures
│   ├── test_integration.py
│   └── fixtures/
│       └── gwr_sample.zip      # Test data
│
└── scripts/
    └── import_gwr.py           # Management command wrapper
```

## Django Apps Overview

| App | Purpose |
|-----|---------|
| `buildings` | Core domain models (Building, Dwelling, Entrance) |
| `search` | Meilisearch client, indexing, search API |
| `geodata` | Spatial queries, coordinate transforms, map endpoints |
| `importer` | GWR ZIP parsing, data loading, scheduled sync |
| `accounts` | User authentication and management |
