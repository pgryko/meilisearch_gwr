# Swiss Building Registry (GWR) Search Service

A high-performance microservice providing fast, searchable access to the Swiss Federal Building and Dwelling Registry (Gebäude- und Wohnungsregister, GWR). Built with Django, Meilisearch, and PostGIS for full-text search across 12+ million records with geospatial query capabilities.

## Features

- **Full-Text Search**: Typo-tolerant search across 3.3M buildings, 3.4M entrances, and 5.3M dwellings
- **Geospatial Queries**: Radius search, bounding box, and polygon selection
- **Interactive Maps**: Leaflet-based visualization with clustering and heatmaps
- **Coordinate Transformation**: LV95 (Swiss) ↔ WGS84 (Web) conversion API
- **Building Details**: Complete information including entrances, dwellings, and energy systems
- **Code Reference**: Decode GWR codes (status, category, heating, energy sources)
- **Automatic Updates**: Daily synchronization from official BFS sources via Celery Beat
- **Rate Limiting**: nginx-based protection per IP and endpoint
- **Health Monitoring**: Detailed dependency checks for all services

## Tech Stack

| Component | Technology |
|-----------|------------|
| Backend | Django 5.2, Django Ninja |
| Search Engine | Meilisearch 1.11 |
| Database | PostgreSQL 16 + PostGIS 3.4 |
| Task Queue | Celery 5.5 + Redis 7 |
| Frontend | HTMX + Leaflet.js |
| Reverse Proxy | nginx |
| Package Manager | uv |

## Prerequisites

- Docker and Docker Compose
- 8GB+ RAM recommended (Meilisearch indexes large dataset)
- 10GB+ disk space for data

## Quick Start

### 1. Clone and Configure

```bash
git clone <repository-url>
cd meilisearch_gwr

# Copy environment configuration
cp .env.example .env
```

### 2. Start Services

```bash
# Start all services
docker compose up -d --build

# Wait for services to be healthy
docker compose ps
```

### 3. Initialize Database

```bash
# Run migrations
docker compose exec web uv run python manage.py migrate

# Create admin user (optional)
docker compose exec web uv run python manage.py createsuperuser
```

### 4. Import GWR Data

```bash
# Download and import Swiss building registry (~15-30 minutes)
docker compose exec web uv run python manage.py import_gwr
```

### 5. Access the Application

| Service | URL |
|---------|-----|
| Web Application | http://localhost:8000 |
| API Documentation | http://localhost:8000/api/v1/docs |
| Meilisearch Dashboard | http://localhost:7700 |
| Django Admin | http://localhost:8000/admin |

## Configuration

### Environment Variables

Key variables in `.env`:

```env
# Django
DJANGO_SETTINGS_MODULE=config.settings.local
SECRET_KEY=your-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# PostgreSQL/PostGIS
POSTGRES_DB=gwr
POSTGRES_USER=gwr
POSTGRES_PASSWORD=gwr
POSTGRES_HOST=db
POSTGRES_PORT=5432

# Meilisearch
MEILISEARCH_URL=http://meilisearch:7700
MEILISEARCH_KEY=dev_master_key

# Redis
REDIS_URL=redis://redis:6379/0

# GWR Data Source
GWR_DOWNLOAD_URL=https://public.madd.bfs.admin.ch/ch.zip
```

See `.env.example` for full configuration options.

## API Endpoints

### Buildings API (`/api/v1/buildings/`)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health/` | GET | Service health check |
| `/codes/` | GET | List all reference codes |
| `/codes/{type}/{value}/` | GET | Get specific code |
| `/{egid}/` | GET | Building details |
| `/{egid}/entrances/` | GET | Building entrances |
| `/{egid}/dwellings/` | GET | Building dwellings |

### Search API (`/api/v1/search/`)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/buildings/` | GET | Full-text search with filters |

**Query Parameters:**
- `q` - Search query (address, locality, etc.)
- `canton` - Filter by canton code
- `municipality_id` - Filter by municipality
- `status_code` - Building status
- `category_code` - Building category
- `construction_year_min/max` - Year range
- `sort` - Sort field
- `page`, `per_page` - Pagination

### Geodata API (`/api/v1/geo/`)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health/` | GET | Service health check |
| `/transform/` | POST | Coordinate transformation |

## Development

### Running Tests

```bash
# Run all tests
docker compose exec web uv run pytest

# Run with coverage
docker compose exec web uv run pytest --cov=apps --cov-report=term-missing

# Run specific test file
docker compose exec web uv run pytest apps/buildings/tests/test_models.py
```

### Code Quality

```bash
# Lint code
docker compose exec web uv run ruff check .

# Format code
docker compose exec web uv run ruff format .
```

### Management Commands

```bash
# Import GWR data
docker compose exec web uv run python manage.py import_gwr

# Import only codes
docker compose exec web uv run python manage.py import_gwr --codes-only

# Import from local SQLite file
docker compose exec web uv run python manage.py import_gwr --sqlite-path /path/to/data.sqlite

# Run as async Celery task
docker compose exec web uv run python manage.py import_gwr --async
```

### Local Development (without Docker)

```bash
# Install dependencies
uv sync

# Set environment variables
export DJANGO_SETTINGS_MODULE=config.settings.local
export DATABASE_URL=postgres://user:pass@localhost:5432/gwr

# Run migrations
uv run python manage.py migrate

# Start development server
uv run python manage.py runserver
```

## Production Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for detailed production deployment instructions.

### Quick Production Setup

```bash
# Copy production environment
cp .env.prod.example .env.prod

# Edit with secure values
vim .env.prod

# Start production stack
docker compose -f docker-compose.prod.yml up -d --build

# Run migrations
docker compose -f docker-compose.prod.yml exec web uv run python manage.py migrate

# Import data
docker compose -f docker-compose.prod.yml exec web uv run python manage.py import_gwr
```

Production features:
- Multi-stage Docker build with non-root user
- uvicorn with 4 workers (uvloop + httptools)
- nginx reverse proxy with rate limiting
- Memory limits for all services
- Redis persistence enabled

## Project Structure

```
meilisearch_gwr/
├── apps/
│   ├── buildings/      # Core domain: models, API, import logic
│   ├── search/         # Meilisearch integration
│   ├── geodata/        # Geospatial transforms and queries
│   ├── importer/       # Scheduled import tasks
│   └── frontend/       # Web UI views
├── config/
│   ├── settings/       # Django settings (base, local, production, test)
│   ├── urls.py         # URL routing
│   └── celery.py       # Celery configuration
├── templates/          # Django templates
├── nginx/              # nginx configuration
├── docs/               # Technical documentation
├── docker-compose.yml          # Development services
├── docker-compose.prod.yml     # Production services
└── pyproject.toml      # Dependencies and project config
```

## Data Source

Data is sourced from the Swiss Federal Statistical Office (BFS):
- **URL**: https://public.madd.bfs.admin.ch/ch.zip
- **Format**: SQLite database inside ZIP archive
- **Update Frequency**: Daily at 3:00 AM UTC (via Celery Beat)

### Data Statistics

| Entity | Count |
|--------|-------|
| Buildings | 3,334,910 |
| Entrances | 3,427,185 |
| Dwellings | 5,287,674 |
| Reference Codes | 405 |

## Coordinate Systems

The application supports two coordinate systems:

- **LV95 (EPSG:2056)**: Swiss national coordinate system (source data)
- **WGS84 (EPSG:4326)**: Web standard (GPS, maps)

Both systems are stored in the database. The `/api/v1/geo/transform/` endpoint provides conversion between systems.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## Acknowledgments

- Swiss Federal Statistical Office (BFS) for providing the GWR data
- [Meilisearch](https://www.meilisearch.com/) for the search engine
- [PostGIS](https://postgis.net/) for geospatial database capabilities
