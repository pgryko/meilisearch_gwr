# GWR Microservice - Project Specification

## Project Overview
Swiss Federal Building Registry (GWR/RegBL) microservice with Meilisearch full-text search and geodata visualization.

## Data Source
**URL**: `https://public.madd.bfs.admin.ch/ch.zip`
**Format**: SQLite database (`data.sqlite`) - NOT XML as originally assumed
**Size**: ~1.9GB SQLite, ~720MB compressed

## Database Statistics (as of 2025-11-26)
| Table | Row Count |
|-------|-----------|
| building | 3,334,910 |
| entrance | 3,427,185 |
| dwelling | 5,287,674 |
| codes | 405 |

## Confirmed Requirements

### Data Source
- **Source**: GWR ZIP download (SQLite format)
- **Update Frequency**: Daily batch import
- **Data Scope**: All available data (buildings, dwellings, entrances, energy, coordinates)

### Technology Stack
| Component | Technology |
|-----------|------------|
| Backend Framework | Django 5.2+ + Django Ninja 1.5+ |
| Database | PostgreSQL 16+ + PostGIS 3.4+ |
| Search Engine | Meilisearch 1.6+ |
| Task Queue | Celery 5.5+ + Redis 7+ |
| Frontend | Django templates + HTMX |
| Maps | OpenStreetMap + Leaflet.js |
| Coord Transform | pyproj 3.7+ |
| Package Manager | uv |
| Deployment | Docker Compose |

### Coordinate System
- **Source**: LV95 (EPSG:2056) - Swiss national coordinate system
- **Target**: WGS84 (EPSG:4326) for web maps and Meilisearch
- **Strategy**: Store both systems, transform on import

## Key Code Types
| Code Type | Description | Example Values |
|-----------|-------------|----------------|
| GSTAT | Building status | 1004 = existing |
| GKAT | Building category | 1020 = residential |
| GWAERZH1 | Heating system | 7410 = heat pump |
| GENH1 | Energy source | 7511 = ambient heat |
| WSTWK | Floor level | 3100 = ground floor |

## Development Approach
- **Methodology**: Test-Driven Development (TDD)
- **Testing Stack**: pytest, pytest-django, factory_boy, hypothesis, ruff
