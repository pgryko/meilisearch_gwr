# GWR Building Registry

A microservice for searching and visualizing the Swiss Federal Building Registry (GWR/RegBL) with full-text search, geospatial queries, and interactive maps.

## Features

- **Full-text Search** - Typo-tolerant search across 3.3M+ buildings via Meilisearch
- **Geospatial Queries** - Radius, bounding box, and polygon searches with PostGIS
- **Interactive Maps** - Leaflet with marker clustering, draw controls, and popups
- **Live Autocomplete** - Address suggestions as you type
- **Coordinate Transform** - Automatic LV95 (Swiss) ↔ WGS84 conversion
- **REST API** - Django Ninja API with OpenAPI documentation
- **HTMX Frontend** - Server-rendered UI with dynamic updates

## Tech Stack

| Component | Technology |
|-----------|------------|
| Backend | Django 5.2 + Django Ninja |
| Database | PostgreSQL 16 + PostGIS 3.4 |
| Search | Meilisearch 1.11 |
| Task Queue | Celery + Redis |
| Frontend | HTMX + Tailwind CSS + Leaflet |
| Package Manager | uv |

## Quick Start

### Prerequisites

- Docker & Docker Compose v2+
- ~4GB disk space for GWR data

### 1. Clone and Configure

```bash
git clone <repository-url>
cd meilisearch_gwr

# Create environment file
cp .env.example .env
```

### 2. Start Services

```bash
docker compose up -d
```

### 3. Initialize Database

```bash
# Run migrations
docker compose exec web uv run python manage.py migrate

# Import GWR data (~20 min for full dataset)
docker compose exec web uv run python manage.py import_gwr

# Index buildings in Meilisearch (~10 min)
docker compose exec web uv run python manage.py reindex_buildings
```

### 4. Access the Application

- **Web UI**: http://localhost:8000
- **API Docs**: http://localhost:8000/api/docs
- **Meilisearch**: http://localhost:7700

## Data Source

The GWR (Gebäude- und Wohnungsregister) is the official Swiss Building and Dwelling Registry maintained by the Federal Statistical Office (BFS).

- **URL**: https://public.madd.bfs.admin.ch/ch.zip
- **Format**: SQLite database (~1.9GB)
- **Update Frequency**: Quarterly
- **Coverage**: All registered buildings in Switzerland

### Data Statistics

| Entity | Count |
|--------|-------|
| Buildings | 3,334,910 |
| Entrances | 3,427,185 |
| Dwellings | 5,287,674 |
| Code Types | 405 |

## API Endpoints

### Buildings

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/buildings/` | List buildings with filters |
| GET | `/api/v1/buildings/{egid}/` | Get building details |
| GET | `/api/v1/buildings/{egid}/entrances/` | List building entrances |
| GET | `/api/v1/buildings/{egid}/dwellings/` | List building dwellings |
| GET | `/api/v1/buildings/codes/` | List GWR codes |
| GET | `/api/v1/buildings/stats/` | Building statistics |

### Search

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/search/buildings/` | Full-text search |
| GET | `/api/v1/search/autocomplete/` | Address autocomplete |
| GET | `/api/v1/search/buildings/radius/` | Geo radius search |
| GET | `/api/v1/search/buildings/bbox/` | Geo bounding box search |
| GET | `/api/v1/search/facets/` | Facet distribution |

### Geodata

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/geo/transform/` | LV95 ↔ WGS84 conversion |
| GET | `/api/v1/geo/buildings/radius/` | PostGIS radius query |
| GET | `/api/v1/geo/buildings/bbox/` | PostGIS bbox query |
| GET | `/api/v1/geo/buildings/nearest/` | Find nearest buildings |
| GET | `/api/v1/geo/municipalities/{id}/` | Municipality info |

## Project Structure

```
meilisearch_gwr/
├── apps/
│   ├── buildings/      # Core models (Building, Dwelling, Entrance)
│   ├── search/         # Meilisearch integration
│   ├── geodata/        # Spatial queries & coordinate transforms
│   ├── importer/       # GWR data import pipeline
│   └── frontend/       # HTMX views
├── config/             # Django settings
├── templates/          # HTML templates
├── nginx/              # Production nginx config
├── docker-compose.yml  # Development setup
└── docker-compose.prod.yml  # Production setup
```

## Development

### Running Tests

```bash
# Run all tests (excluding integration tests)
uv run pytest apps/ -m "not integration"

# Run with coverage
uv run pytest apps/ --cov=apps --cov-report=html

# Run specific app tests
uv run pytest apps/buildings/tests/
```

### Code Quality

```bash
# Format and lint
uv run ruff format .
uv run ruff check . --fix
```

### Management Commands

```bash
# Import GWR data
docker compose exec web uv run python manage.py import_gwr

# Force re-import (overwrites existing data)
docker compose exec web uv run python manage.py import_gwr --force

# Reindex all buildings in Meilisearch
docker compose exec web uv run python manage.py reindex_buildings
```

## Production Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for production deployment instructions including:

- SSL/TLS configuration
- nginx reverse proxy with rate limiting
- Resource limits and scaling
- Backup procedures
- Monitoring setup

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Browser   │────▶│   nginx     │────▶│   Django    │
│  (HTMX +    │     │ (rate limit)│     │  (uvicorn)  │
│   Leaflet)  │     └─────────────┘     └──────┬──────┘
└─────────────┘                                │
                              ┌────────────────┼────────────────┐
                              │                │                │
                        ┌─────▼─────┐    ┌─────▼─────┐    ┌─────▼─────┐
                        │  PostGIS  │    │Meilisearch│    │   Redis   │
                        │(source of │    │ (search   │    │ (cache +  │
                        │  truth)   │    │  index)   │    │  broker)  │
                        └───────────┘    └───────────┘    └─────┬─────┘
                                                                │
                                                          ┌─────▼─────┐
                                                          │  Celery   │
                                                          │ (tasks)   │
                                                          └───────────┘
```

## Coordinate Systems

The GWR uses LV95 (EPSG:2056), the Swiss national coordinate system. This application:

1. Stores both LV95 and WGS84 coordinates
2. Transforms coordinates on import using pyproj
3. Uses WGS84 for web maps and Meilisearch geo queries
4. Provides an API endpoint for coordinate conversion

## License

MIT License - see [LICENSE](LICENSE) for details.

## Acknowledgments

- Data: [Swiss Federal Statistical Office (BFS)](https://www.bfs.admin.ch/)
- Search: [Meilisearch](https://www.meilisearch.com/)
- Maps: [OpenStreetMap](https://www.openstreetmap.org/) + [Leaflet](https://leafletjs.com/)
