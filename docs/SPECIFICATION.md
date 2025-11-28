# GWR Microservice - Detailed Technical Specification

## 1. Project Overview

### 1.1 Purpose
A microservice that provides fast, searchable access to the Swiss Federal Building and Dwelling Registry (Gebäude- und Wohnungsregister, GWR) with geospatial visualization capabilities.

### 1.2 Core Features
- Full-text search across 3.3M buildings, 3.4M entrances, and 5.3M dwellings
- Geospatial queries (radius search, bounding box, polygon selection)
- Interactive map visualization with clustering and heatmaps
- Daily automated data synchronization from official source
- RESTful API with OpenAPI documentation

---

## 2. Data Source

### 2.1 Official Source
```bash
curl -J -O "https://public.madd.bfs.admin.ch/ch.zip"
```

### 2.2 Data Format
The ZIP archive contains a SQLite database (`data.sqlite`) with the complete registry.

### 2.3 Database Schema

#### 2.3.1 Building Table (`building`)
| Column | Description | Example |
|--------|-------------|---------|
| `EGID` | Federal building ID (primary key) | `11513432` |
| `GDEKT` | Canton code | `ZH` |
| `GGDENR` | Municipality BFS number | `1` |
| `GGDENAME` | Municipality name | `Aeugst am Albis` |
| `EGRID` | Federal land registry ID | `CH540120777857` |
| `GKODE` | East coordinate (LV95) | `2679647.268` |
| `GKODN` | North coordinate (LV95) | `1237500.347` |
| `GSTAT` | Building status code | `1004` (existing) |
| `GKAT` | Building category code | `1020` (residential) |
| `GKLAS` | Building class code | `1121` |
| `GBAUJ` | Construction year | `2000` |
| `GBAUP` | Construction period code | `8019` |
| `GAREA` | Building footprint area (m²) | `166` |
| `GASTW` | Number of floors | `3` |
| `GANZWHG` | Number of dwellings | `2` |
| `GWAERZH1` | Primary heating system code | `7410` (heat pump) |
| `GENH1` | Primary energy source code | `7511` |
| `GWAERZW1` | Hot water system code | `7610` |

**Row count**: 3,334,910 buildings

#### 2.3.2 Entrance Table (`entrance`)
| Column | Description | Example |
|--------|-------------|---------|
| `EGID` | Building reference (FK) | `1` |
| `EDID` | Entrance ID within building | `0` |
| `EGAID` | Federal address ID | `100000334` |
| `DEINR` | House number | `20` |
| `STRNAME` | Street name | `Grossholzerstrasse` |
| `STRNAMK` | Street name (short) | `Grossholzerstr.` |
| `DPLZ4` | Postal code | `8910` |
| `DPLZNAME` | Postal locality name | `Affoltern am Albis` |
| `DKODE` | Entrance east coordinate (LV95) | (may be null) |
| `DKODN` | Entrance north coordinate (LV95) | (may be null) |

**Row count**: 3,427,185 entrances

#### 2.3.3 Dwelling Table (`dwelling`)
| Column | Description | Example |
|--------|-------------|---------|
| `EGID` | Building reference (FK) | `1` |
| `EWID` | Dwelling ID within building | `1` |
| `EDID` | Entrance reference | `0` |
| `WHGNR` | Dwelling number | `1` |
| `WSTWK` | Floor code | `3100` (ground floor) |
| `WSTAT` | Dwelling status code | `3004` (existing) |
| `WAREA` | Dwelling area (m²) | `40` |
| `WAZIM` | Number of rooms | `1` |
| `WKCHE` | Kitchen type code | `1` |
| `WBAUJ` | Dwelling construction year | `1999` |

**Row count**: 5,287,674 dwellings

#### 2.3.4 Codes Table (`codes`)
Reference table for decoding all coded values.

| Column | Description |
|--------|-------------|
| `CECODID` | Code value |
| `CMERKM` | Code type (e.g., `GSTAT`, `GKAT`) |
| `CODTXTLD` | Long description (German) |
| `CODTXTKD` | Short description (German) |
| `CODTXTLF` | Long description (French) |
| `CODTXTLI` | Long description (Italian) |

**Code types**: `GSTAT`, `GKAT`, `GKLAS`, `GWAERZH1`, `GENH1`, `WSTWK`, `WSTAT`, etc.

### 2.4 Coordinate System
- **Source**: LV95 (EPSG:2056) - Swiss national coordinate system
- **East range**: 2,485,000 - 2,833,000 (approximate)
- **North range**: 1,075,000 - 1,295,000 (approximate)
- **Target**: WGS84 (EPSG:4326) for web maps and Meilisearch geo-search

---

## 3. Architecture

### 3.1 System Components

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Docker Compose Stack                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌────────────────┐    ┌─────────────────┐    ┌─────────────────┐   │
│  │    Django      │    │   PostgreSQL    │    │   Meilisearch   │   │
│  │  + Ninja API   │◄──►│   + PostGIS     │    │   (Search)      │   │
│  │    :8000       │    │    :5432        │    │    :7700        │   │
│  └───────┬────────┘    └─────────────────┘    └────────▲────────┘   │
│          │                                              │            │
│          │             ┌─────────────────┐              │            │
│          └────────────►│     Celery      │──────────────┘            │
│                        │    + Redis      │  (async indexing)        │
│                        │    + Beat       │  (scheduled imports)     │
│                        │    :6379        │                          │
│                        └────────┬────────┘                          │
│                                 │                                    │
│                        ┌────────▼────────┐                          │
│                        │   GWR Import    │                          │
│                        │  (Daily Job)    │                          │
│                        │  Downloads &    │                          │
│                        │  syncs ch.zip   │                          │
│                        └─────────────────┘                          │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.2 Data Flow

```
1. IMPORT FLOW
   ch.zip (BFS) ──► SQLite ──► Parse ──► PostgreSQL ──► Index ──► Meilisearch
                    extract    transform    canonical      sync     search index

2. SEARCH FLOW
   User Query ──► Django API ──► Meilisearch ──► Results ──► Response
                  (validation)   (search)        (enrich)    (JSON/HTML)

3. GEO FLOW
   Geo Query ──► Django API ──► PostGIS ──► Filter ──► Meilisearch ──► Results
                 (parse)        (spatial)   (EGIDs)   (full-text)
```

### 3.3 Technology Stack

| Layer | Technology | Version | Purpose |
|-------|------------|---------|---------|
| API Framework | Django | 5.2+ | Web framework |
| API Router | Django Ninja | 1.5+ | OpenAPI, validation |
| Database | PostgreSQL | 16+ | Primary data store |
| Geo Extension | PostGIS | 3.4+ | Spatial queries |
| Search Engine | Meilisearch | 1.6+ | Full-text search |
| Task Queue | Celery | 5.5+ | Async processing |
| Message Broker | Redis | 7+ | Celery broker/cache |
| Coord Transform | pyproj | 3.7+ | LV95 ↔ WGS84 |
| HTTP Client | httpx | 0.28+ | Async HTTP |
| Frontend | Django Templates | - | Server-side rendering |
| UI Enhancement | HTMX | 2.0+ | Dynamic updates |
| Maps | Leaflet.js | 1.9+ | Map visualization |
| Map Tiles | OpenStreetMap | - | Base map layer |
| Package Manager | uv | latest | Dependency management |
| Testing | pytest | 9.0+ | Test framework |

---

## 4. Django Project Structure

```
meilisearch_gwr/
├── pyproject.toml              # uv-managed dependencies
├── uv.lock                     # Locked dependencies
├── docker-compose.yml          # Service orchestration
├── Dockerfile                  # Django app container
├── manage.py
├── .env.example
│
├── config/                     # Django configuration
│   ├── __init__.py
│   ├── settings/
│   │   ├── __init__.py
│   │   ├── base.py            # Common settings
│   │   ├── local.py           # Development overrides
│   │   └── test.py            # Test configuration
│   ├── urls.py                # Root URL configuration
│   ├── wsgi.py
│   └── celery.py              # Celery configuration
│
├── apps/
│   ├── __init__.py
│   │
│   ├── buildings/             # Core domain
│   │   ├── __init__.py
│   │   ├── models.py          # Building, Entrance, Dwelling, Code
│   │   ├── admin.py           # Django admin configuration
│   │   ├── api.py             # Django Ninja router
│   │   ├── schemas.py         # Pydantic schemas for API
│   │   ├── services.py        # Business logic
│   │   ├── filters.py         # Query filtering logic
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── conftest.py    # Fixtures
│   │       ├── factories.py   # Factory Boy factories
│   │       ├── test_models.py
│   │       ├── test_api.py
│   │       └── test_services.py
│   │
│   ├── search/                # Meilisearch integration
│   │   ├── __init__.py
│   │   ├── client.py          # Meilisearch client wrapper
│   │   ├── indexers.py        # Index building/sync logic
│   │   ├── api.py             # Search API endpoints
│   │   ├── schemas.py         # Search request/response schemas
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── test_client.py
│   │       ├── test_indexing.py
│   │       └── test_search_api.py
│   │
│   ├── geodata/               # Geospatial functionality
│   │   ├── __init__.py
│   │   ├── transforms.py      # LV95 ↔ WGS84 conversion
│   │   ├── queries.py         # PostGIS spatial queries
│   │   ├── api.py             # Geo endpoints (bbox, radius, polygon)
│   │   ├── schemas.py         # GeoJSON schemas
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── test_transforms.py
│   │       └── test_queries.py
│   │
│   ├── importer/              # Data import pipeline
│   │   ├── __init__.py
│   │   ├── downloader.py      # ZIP download from BFS
│   │   ├── parser.py          # SQLite parsing
│   │   ├── loader.py          # PostgreSQL upsert logic
│   │   ├── tasks.py           # Celery tasks
│   │   ├── management/
│   │   │   └── commands/
│   │   │       └── import_gwr.py  # ./manage.py import_gwr
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── fixtures/
│   │       │   └── sample.sqlite  # Test data subset
│   │       ├── test_downloader.py
│   │       ├── test_parser.py
│   │       └── test_loader.py
│   │
│   └── accounts/              # User authentication
│       ├── __init__.py
│       ├── models.py          # Custom user model (optional)
│       ├── api.py             # Auth endpoints
│       └── tests/
│           └── test_auth.py
│
├── templates/
│   ├── base.html              # Base template with HTMX
│   ├── components/            # Reusable HTMX components
│   │   ├── search_input.html
│   │   ├── results_list.html
│   │   └── pagination.html
│   ├── buildings/
│   │   ├── search.html        # Main search page
│   │   ├── detail.html        # Building detail view
│   │   └── partials/
│   │       ├── building_card.html
│   │       └── dwelling_list.html
│   └── map/
│       ├── index.html         # Full map view
│       └── partials/
│           └── popup.html     # Map popup content
│
├── static/
│   ├── css/
│   │   └── main.css
│   └── js/
│       ├── htmx.min.js
│       ├── leaflet/
│       └── map.js             # Map initialization & interactions
│
├── tests/                     # Integration tests
│   ├── conftest.py
│   └── test_e2e.py
│
├── data/                      # Data directory (gitignored)
│   ├── data.sqlite            # Downloaded GWR database
│   └── kodes_codes_codici.csv
│
└── docs/
    └── SPECIFICATION.md       # This file
```

---

## 5. Database Design

### 5.1 PostgreSQL Schema

```sql
-- Enable PostGIS
CREATE EXTENSION IF NOT EXISTS postgis;

-- Building table
CREATE TABLE buildings_building (
    egid BIGINT PRIMARY KEY,                    -- Federal building ID
    canton VARCHAR(2) NOT NULL,                 -- Canton code (ZH, BE, etc.)
    municipality_id INTEGER NOT NULL,           -- BFS municipality number
    municipality_name VARCHAR(100) NOT NULL,    -- Municipality name
    egrid VARCHAR(20),                          -- Land registry ID

    -- Coordinates (stored in both systems)
    coord_east_lv95 DECIMAL(12, 3),            -- LV95 East
    coord_north_lv95 DECIMAL(12, 3),           -- LV95 North
    location GEOGRAPHY(POINT, 4326),           -- WGS84 for PostGIS queries

    -- Building attributes
    status_code INTEGER NOT NULL,              -- GSTAT
    category_code INTEGER NOT NULL,            -- GKAT
    class_code INTEGER,                        -- GKLAS
    construction_year INTEGER,                 -- GBAUJ
    construction_period_code INTEGER,          -- GBAUP
    demolition_year INTEGER,                   -- GABBJ

    -- Physical characteristics
    area_m2 INTEGER,                           -- GAREA (footprint)
    volume_m3 INTEGER,                         -- GVOL
    floors INTEGER,                            -- GASTW
    dwelling_count INTEGER,                    -- GANZWHG

    -- Energy systems
    heating_system_1_code INTEGER,             -- GWAERZH1
    energy_source_1_code INTEGER,              -- GENH1
    heating_system_2_code INTEGER,             -- GWAERZH2
    energy_source_2_code INTEGER,              -- GENH2
    hot_water_system_1_code INTEGER,           -- GWAERZW1
    hot_water_energy_1_code INTEGER,           -- GENW1

    -- Metadata
    export_date DATE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Entrance table
CREATE TABLE buildings_entrance (
    id BIGSERIAL PRIMARY KEY,
    egid BIGINT NOT NULL REFERENCES buildings_building(egid) ON DELETE CASCADE,
    edid INTEGER NOT NULL,                     -- Entrance ID within building
    egaid BIGINT,                              -- Federal address ID

    -- Address
    house_number VARCHAR(20),                  -- DEINR
    street_name VARCHAR(100),                  -- STRNAME
    street_name_short VARCHAR(50),             -- STRNAMK
    postal_code VARCHAR(10),                   -- DPLZ4
    postal_locality VARCHAR(100),              -- DPLZNAME

    -- Entrance coordinates (if available)
    coord_east_lv95 DECIMAL(12, 3),
    coord_north_lv95 DECIMAL(12, 3),
    location GEOGRAPHY(POINT, 4326),

    is_official_address BOOLEAN DEFAULT TRUE,  -- DOFFADR
    export_date DATE NOT NULL,

    UNIQUE(egid, edid)
);

-- Dwelling table
CREATE TABLE buildings_dwelling (
    id BIGSERIAL PRIMARY KEY,
    egid BIGINT NOT NULL REFERENCES buildings_building(egid) ON DELETE CASCADE,
    ewid INTEGER NOT NULL,                     -- Dwelling ID within building
    edid INTEGER NOT NULL,                     -- Entrance reference

    -- Dwelling attributes
    dwelling_number VARCHAR(20),               -- WHGNR
    floor_code INTEGER,                        -- WSTWK
    status_code INTEGER NOT NULL,              -- WSTAT
    area_m2 INTEGER,                           -- WAREA
    room_count INTEGER,                        -- WAZIM
    kitchen_type_code INTEGER,                 -- WKCHE
    construction_year INTEGER,                 -- WBAUJ
    demolition_year INTEGER,                   -- WABBJ
    is_multi_dwelling BOOLEAN,                 -- WMEHRG

    export_date DATE NOT NULL,

    UNIQUE(egid, ewid)
);

-- Code reference table
CREATE TABLE buildings_code (
    id SERIAL PRIMARY KEY,
    code_type VARCHAR(20) NOT NULL,            -- CMERKM (GSTAT, GKAT, etc.)
    code_value INTEGER NOT NULL,               -- CECODID
    description_de VARCHAR(200),               -- CODTXTLD
    description_short_de VARCHAR(100),         -- CODTXTKD
    description_fr VARCHAR(200),               -- CODTXTLF
    description_it VARCHAR(200),               -- CODTXTLI

    UNIQUE(code_type, code_value)
);

-- Indexes
CREATE INDEX idx_building_canton ON buildings_building(canton);
CREATE INDEX idx_building_municipality ON buildings_building(municipality_id);
CREATE INDEX idx_building_status ON buildings_building(status_code);
CREATE INDEX idx_building_category ON buildings_building(category_code);
CREATE INDEX idx_building_year ON buildings_building(construction_year);
CREATE INDEX idx_building_location ON buildings_building USING GIST(location);

CREATE INDEX idx_entrance_egid ON buildings_entrance(egid);
CREATE INDEX idx_entrance_postal ON buildings_entrance(postal_code);
CREATE INDEX idx_entrance_street ON buildings_entrance(street_name);

CREATE INDEX idx_dwelling_egid ON buildings_dwelling(egid);
CREATE INDEX idx_dwelling_rooms ON buildings_dwelling(room_count);
CREATE INDEX idx_dwelling_area ON buildings_dwelling(area_m2);
```

---

## 6. Meilisearch Index Design

### 6.1 Building Index

```json
{
  "uid": "buildings",
  "primaryKey": "egid",
  "settings": {
    "searchableAttributes": [
      "municipality_name",
      "address",
      "street_name",
      "postal_code",
      "postal_locality",
      "canton",
      "egid"
    ],
    "filterableAttributes": [
      "canton",
      "municipality_id",
      "status_code",
      "category_code",
      "construction_year",
      "dwelling_count",
      "floors",
      "heating_system_1_code",
      "energy_source_1_code",
      "_geo"
    ],
    "sortableAttributes": [
      "construction_year",
      "dwelling_count",
      "area_m2",
      "floors"
    ],
    "displayedAttributes": ["*"],
    "typoTolerance": {
      "enabled": true,
      "minWordSizeForTypos": {
        "oneTypo": 4,
        "twoTypos": 8
      }
    }
  }
}
```

### 6.2 Document Structure

```json
{
  "egid": 11513432,
  "canton": "ZH",
  "municipality_id": 1,
  "municipality_name": "Aeugst am Albis",
  "address": "Grossholzerstrasse 20, 8910 Affoltern am Albis",
  "street_name": "Grossholzerstrasse",
  "house_number": "20",
  "postal_code": "8910",
  "postal_locality": "Affoltern am Albis",
  "status_code": 1004,
  "status_label": "Bestehend",
  "category_code": 1020,
  "category_label": "Wohnnutzung",
  "construction_year": 2000,
  "area_m2": 166,
  "floors": 3,
  "dwelling_count": 2,
  "heating_system_1_code": 7410,
  "heating_label": "Wärmepumpe",
  "energy_source_1_code": 7511,
  "_geo": {
    "lat": 47.2654,
    "lng": 8.4872
  }
}
```

---

## 7. API Design

### 7.1 Endpoints Overview

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/buildings/` | List/search buildings |
| GET | `/api/v1/buildings/{egid}/` | Building detail |
| GET | `/api/v1/buildings/{egid}/entrances/` | Building entrances |
| GET | `/api/v1/buildings/{egid}/dwellings/` | Building dwellings |
| GET | `/api/v1/search/` | Full-text search |
| GET | `/api/v1/geo/radius/` | Buildings within radius |
| GET | `/api/v1/geo/bbox/` | Buildings in bounding box |
| POST | `/api/v1/geo/polygon/` | Buildings in polygon |
| GET | `/api/v1/codes/{code_type}/` | Code reference lookup |
| GET | `/api/v1/stats/` | Database statistics |

### 7.2 Search Endpoint

```
GET /api/v1/search/?q=Bahnhofstrasse+Zürich&canton=ZH&year_min=1900&year_max=2000&category=1020&limit=20&offset=0
```

**Query Parameters**:
- `q` (string): Full-text search query
- `canton` (string): Filter by canton code
- `municipality_id` (int): Filter by BFS municipality number
- `category` (int): Filter by building category code
- `status` (int): Filter by building status code
- `year_min` / `year_max` (int): Construction year range
- `dwelling_min` / `dwelling_max` (int): Dwelling count range
- `heating` (int): Filter by heating system code
- `energy` (int): Filter by energy source code
- `limit` (int): Results per page (default: 20, max: 100)
- `offset` (int): Pagination offset
- `sort` (string): Sort field (`construction_year`, `-construction_year`, `dwelling_count`, etc.)

**Response**:
```json
{
  "query": "Bahnhofstrasse Zürich",
  "total": 1542,
  "limit": 20,
  "offset": 0,
  "processing_time_ms": 12,
  "results": [
    {
      "egid": 123456,
      "address": "Bahnhofstrasse 1, 8001 Zürich",
      "canton": "ZH",
      "municipality_name": "Zürich",
      "construction_year": 1890,
      "category_label": "Wohnnutzung",
      "dwelling_count": 24,
      "location": {"lat": 47.3686, "lng": 8.5391}
    }
  ],
  "facets": {
    "canton": {"ZH": 1542},
    "category_code": {"1020": 1200, "1040": 342},
    "construction_decade": {"1890": 45, "1900": 123}
  }
}
```

### 7.3 Geo Radius Endpoint

```
GET /api/v1/geo/radius/?lat=47.3686&lng=8.5391&radius=500&unit=m
```

**Parameters**:
- `lat`, `lng` (float): Center point in WGS84
- `radius` (float): Search radius
- `unit` (string): `m` (meters), `km` (kilometers)
- All filter parameters from search endpoint

### 7.4 Geo Polygon Endpoint

```
POST /api/v1/geo/polygon/
Content-Type: application/json

{
  "polygon": {
    "type": "Polygon",
    "coordinates": [[[8.5, 47.3], [8.6, 47.3], [8.6, 47.4], [8.5, 47.4], [8.5, 47.3]]]
  },
  "filters": {
    "category": 1020,
    "year_min": 1900
  }
}
```

---

## 8. Frontend Design

### 8.1 Pages

1. **Search Page** (`/`)
   - Search input with live suggestions (HTMX)
   - Filter sidebar (canton, category, year range)
   - Results list with infinite scroll
   - Mini-map showing result locations

2. **Map Page** (`/map/`)
   - Full-screen Leaflet map
   - Cluster markers for dense areas
   - Polygon selection tool
   - Sidebar with selected building details
   - Heatmap toggle (construction year distribution)

3. **Building Detail** (`/buildings/{egid}/`)
   - Building attributes
   - Entrance list with addresses
   - Dwelling list with details
   - Location map
   - Link to official GWR entry

### 8.2 HTMX Interactions

```html
<!-- Live search -->
<input type="search"
       name="q"
       hx-get="/api/v1/search/"
       hx-trigger="keyup changed delay:300ms"
       hx-target="#results"
       hx-indicator="#spinner">

<!-- Infinite scroll -->
<div id="results"
     hx-get="/api/v1/search/?offset={{ next_offset }}"
     hx-trigger="revealed"
     hx-swap="afterend">
</div>

<!-- Filter update -->
<select name="canton"
        hx-get="/api/v1/search/"
        hx-trigger="change"
        hx-include="[name='q']"
        hx-target="#results">
</select>
```

### 8.3 Leaflet Map Configuration

```javascript
const map = L.map('map').setView([46.8, 8.2], 8);  // Switzerland center

// OpenStreetMap tiles
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap contributors'
}).addTo(map);

// Marker clustering
const markers = L.markerClusterGroup({
    chunkedLoading: true,
    maxClusterRadius: 50
});

// GeoJSON layer for buildings
const buildingsLayer = L.geoJSON(null, {
    pointToLayer: (feature, latlng) => L.circleMarker(latlng, {
        radius: 6,
        fillColor: getColorByYear(feature.properties.construction_year),
        color: '#000',
        weight: 1,
        fillOpacity: 0.8
    }),
    onEachFeature: (feature, layer) => {
        layer.bindPopup(/* HTMX partial load */);
    }
});

// Polygon selection
const drawnItems = new L.FeatureGroup();
map.addLayer(drawnItems);

const drawControl = new L.Control.Draw({
    draw: {
        polygon: true,
        rectangle: true,
        circle: false,
        marker: false,
        polyline: false
    }
});
```

---

## 9. Import Pipeline

### 9.1 Process Flow

```
1. Download
   └─► Download ch.zip from BFS
   └─► Verify checksum (if available)
   └─► Extract data.sqlite

2. Parse
   └─► Read buildings from SQLite
   └─► Transform coordinates (LV95 → WGS84)
   └─► Decode code values

3. Load
   └─► Upsert buildings to PostgreSQL
   └─► Upsert entrances
   └─► Upsert dwellings
   └─► Update codes table

4. Index
   └─► Generate Meilisearch documents
   └─► Batch index (1000 docs/batch)
   └─► Update index settings if needed

5. Cleanup
   └─► Remove old SQLite file
   └─► Log statistics
```

### 9.2 Celery Tasks

```python
# apps/importer/tasks.py

@shared_task(bind=True, max_retries=3)
def download_gwr_data(self):
    """Download ch.zip from BFS."""
    ...

@shared_task(bind=True)
def import_gwr_data(self, sqlite_path: str):
    """Parse SQLite and load to PostgreSQL."""
    ...

@shared_task(bind=True)
def index_buildings(self, batch_size: int = 1000):
    """Index buildings to Meilisearch."""
    ...

@shared_task
def full_gwr_sync():
    """Chain: download → import → index."""
    chain(
        download_gwr_data.s(),
        import_gwr_data.s(),
        index_buildings.s()
    ).apply_async()
```

### 9.3 Celery Beat Schedule

```python
# config/celery.py

CELERY_BEAT_SCHEDULE = {
    'daily-gwr-sync': {
        'task': 'apps.importer.tasks.full_gwr_sync',
        'schedule': crontab(hour=3, minute=0),  # 3:00 AM daily
    },
}
```

---

## 10. Testing Strategy

### 10.1 Test Pyramid

```
         ╱╲
        ╱  ╲           E2E Tests (Playwright)
       ╱────╲          - Full user flows
      ╱      ╲         - Map interactions
     ╱────────╲
    ╱          ╲       Integration Tests
   ╱────────────╲      - API endpoints
  ╱              ╲     - Database queries
 ╱────────────────╲    - Meilisearch indexing
╱                  ╲
╱════════════════════╲  Unit Tests
                       - Coordinate transforms
                       - Data parsing
                       - Business logic
```

### 10.2 Test Categories

1. **Unit Tests** (`apps/*/tests/test_*.py`)
   - Coordinate transformation accuracy
   - SQLite parser correctness
   - Filter building logic
   - Schema validation

2. **Integration Tests** (`tests/test_integration.py`)
   - API endpoint responses
   - Database queries with PostGIS
   - Meilisearch search results
   - Celery task execution

3. **Property-Based Tests** (hypothesis)
   - Coordinate round-trip: LV95 → WGS84 → LV95
   - Search result consistency
   - Filter combination coverage

### 10.3 Test Fixtures

```python
# apps/buildings/tests/factories.py

class BuildingFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Building

    egid = factory.Sequence(lambda n: 1000000 + n)
    canton = factory.Faker('random_element', elements=['ZH', 'BE', 'VD', 'GE'])
    municipality_name = factory.Faker('city')
    construction_year = factory.Faker('random_int', min=1800, max=2024)
    status_code = 1004  # Existing
    category_code = 1020  # Residential

    @factory.lazy_attribute
    def coord_east_lv95(self):
        return Decimal(str(random.uniform(2485000, 2833000)))

    @factory.lazy_attribute
    def coord_north_lv95(self):
        return Decimal(str(random.uniform(1075000, 1295000)))
```

---

## 11. Docker Configuration

### 11.1 docker-compose.yml

```yaml
services:
  web:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - .:/app
      - ./data:/app/data
    environment:
      - DATABASE_URL=postgis://gwr:gwr@db:5432/gwr
      - MEILISEARCH_URL=http://meilisearch:7700
      - MEILISEARCH_KEY=masterKey
      - REDIS_URL=redis://redis:6379/0
      - DJANGO_SETTINGS_MODULE=config.settings.local
    depends_on:
      - db
      - meilisearch
      - redis
    command: python manage.py runserver 0.0.0.0:8000

  db:
    image: postgis/postgis:16-3.4
    volumes:
      - postgres_data:/var/lib/postgresql/data
    environment:
      - POSTGRES_DB=gwr
      - POSTGRES_USER=gwr
      - POSTGRES_PASSWORD=gwr
    ports:
      - "5432:5432"

  meilisearch:
    image: getmeili/meilisearch:v1.6
    volumes:
      - meilisearch_data:/meili_data
    environment:
      - MEILI_MASTER_KEY=masterKey
    ports:
      - "7700:7700"

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

  celery:
    build: .
    command: celery -A config worker -l info
    volumes:
      - .:/app
      - ./data:/app/data
    environment:
      - DATABASE_URL=postgis://gwr:gwr@db:5432/gwr
      - MEILISEARCH_URL=http://meilisearch:7700
      - MEILISEARCH_KEY=masterKey
      - REDIS_URL=redis://redis:6379/0
      - DJANGO_SETTINGS_MODULE=config.settings.local
    depends_on:
      - db
      - redis

  celery-beat:
    build: .
    command: celery -A config beat -l info
    volumes:
      - .:/app
    environment:
      - DATABASE_URL=postgis://gwr:gwr@db:5432/gwr
      - REDIS_URL=redis://redis:6379/0
      - DJANGO_SETTINGS_MODULE=config.settings.local
    depends_on:
      - redis

volumes:
  postgres_data:
  meilisearch_data:
```

### 11.2 Dockerfile

```dockerfile
FROM python:3.12-slim

# Install system dependencies for PostGIS
RUN apt-get update && apt-get install -y \
    libpq-dev \
    gdal-bin \
    libgdal-dev \
    && rm -rf /var/lib/apt/lists/*

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /app

# Install dependencies
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen

# Copy application
COPY . .

# Collect static files
RUN uv run python manage.py collectstatic --noinput

EXPOSE 8000

CMD ["uv", "run", "gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000"]
```

---

## 12. Development Phases

### Phase 1: Foundation (Week 1)
- [x] Project setup with uv
- [ ] Docker Compose configuration
- [ ] Django project scaffold
- [ ] PostgreSQL + PostGIS setup
- [ ] Test infrastructure (pytest, factories)

### Phase 2: Data Models (Week 2)
- [ ] Building, Entrance, Dwelling models (TDD)
- [ ] Code reference model
- [ ] Coordinate transformation utilities (TDD)
- [ ] Model factories for testing

### Phase 3: Import Pipeline (Week 3)
- [ ] SQLite parser (TDD)
- [ ] PostgreSQL loader with upsert (TDD)
- [ ] Celery task setup
- [ ] Management command: `import_gwr`

### Phase 4: Search (Week 4)
- [ ] Meilisearch client wrapper (TDD)
- [ ] Index configuration
- [ ] Indexing task (TDD)
- [ ] Search API endpoint (TDD)

### Phase 5: Geo Features (Week 5)
- [ ] PostGIS spatial queries (TDD)
- [ ] Radius/bbox/polygon endpoints (TDD)
- [ ] GeoJSON response format

### Phase 6: API & Frontend (Week 6)
- [ ] Django Ninja API completion
- [ ] OpenAPI documentation
- [ ] Base templates with HTMX
- [ ] Search page with live results

### Phase 7: Map & Polish (Week 7)
- [ ] Leaflet map integration
- [ ] Marker clustering
- [ ] Polygon selection
- [ ] Heatmap visualization
- [ ] User authentication

---

## 13. Code Reference (GWR Codes)

### 13.1 Building Status (GSTAT)
| Code | Description |
|------|-------------|
| 1001 | Projected |
| 1002 | Approved |
| 1003 | Under construction |
| 1004 | **Existing** |
| 1005 | Not usable |
| 1007 | Demolished |
| 1008 | Not realized |

### 13.2 Building Category (GKAT)
| Code | Description |
|------|-------------|
| 1010 | Temporary shelter |
| 1020 | **Residential only** |
| 1030 | Residential with secondary use |
| 1040 | Partially residential |
| 1060 | Non-residential |
| 1080 | Special building |

### 13.3 Heating System (GWAERZH1)
| Code | Description |
|------|-------------|
| 7400 | No heating |
| 7410 | Heat pump (single building) |
| 7411 | Heat pump (multiple buildings) |
| 7420 | Solar thermal (single) |
| 7430 | Boiler (generic) |
| 7436 | Condensing boiler |
| 7440 | Combined heat and power |
| 7450 | Electric heating |
| 7460 | District heating |
| 7499 | Other |

### 13.4 Energy Source (GENH1)
| Code | Description |
|------|-------------|
| 7500 | No energy |
| 7501 | Heating oil |
| 7502 | Coal |
| 7503 | Natural gas |
| 7504 | Electricity |
| 7510 | Wood |
| 7511 | **Ambient heat (air, water, ground)** |
| 7512 | Solar |
| 7513 | Biomass (non-wood) |
| 7520 | District heating |

---

## 14. Environment Variables

```bash
# .env.example

# Django
DJANGO_SETTINGS_MODULE=config.settings.local
SECRET_KEY=your-secret-key-here
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Database
DATABASE_URL=postgis://gwr:gwr@localhost:5432/gwr

# Meilisearch
MEILISEARCH_URL=http://localhost:7700
MEILISEARCH_KEY=masterKey

# Redis
REDIS_URL=redis://localhost:6379/0

# GWR Data Source
GWR_DOWNLOAD_URL=https://public.madd.bfs.admin.ch/ch.zip
GWR_DATA_DIR=/app/data
```

---

## 15. Acceptance Criteria

### 15.1 Functional Requirements
- [ ] Full-text search returns results in < 100ms
- [ ] Geo-radius search works within 500m accuracy
- [ ] All 3.3M buildings are indexed and searchable
- [ ] Daily import completes within 2 hours
- [ ] Map displays up to 10,000 markers with clustering
- [ ] Polygon selection works for arbitrary shapes

### 15.2 Non-Functional Requirements
- [ ] API response time < 200ms (95th percentile)
- [ ] Docker Compose starts all services in < 60s
- [ ] Test coverage > 80%
- [ ] All tests pass in CI

---

## Appendix A: Coordinate Transformation

```python
# apps/geodata/transforms.py

from pyproj import CRS, Transformer

# Swiss LV95 (EPSG:2056) to WGS84 (EPSG:4326)
LV95 = CRS.from_epsg(2056)
WGS84 = CRS.from_epsg(4326)

transformer_to_wgs84 = Transformer.from_crs(LV95, WGS84, always_xy=True)
transformer_to_lv95 = Transformer.from_crs(WGS84, LV95, always_xy=True)

def lv95_to_wgs84(east: float, north: float) -> tuple[float, float]:
    """Convert LV95 coordinates to WGS84 (lng, lat)."""
    lng, lat = transformer_to_wgs84.transform(east, north)
    return (lng, lat)

def wgs84_to_lv95(lng: float, lat: float) -> tuple[float, float]:
    """Convert WGS84 coordinates to LV95 (east, north)."""
    east, north = transformer_to_lv95.transform(lng, lat)
    return (east, north)

# Example:
# lv95_to_wgs84(2679647.268, 1237500.347) → (8.4872, 47.2654)
```

---

## Appendix B: Sample Queries

### B.1 Find buildings within radius (PostGIS)
```sql
SELECT b.*, ST_Distance(b.location::geography,
    ST_SetSRID(ST_MakePoint(8.5391, 47.3686), 4326)::geography) AS distance_m
FROM buildings_building b
WHERE ST_DWithin(b.location::geography,
    ST_SetSRID(ST_MakePoint(8.5391, 47.3686), 4326)::geography,
    500)  -- 500 meters
ORDER BY distance_m;
```

### B.2 Find buildings in polygon (PostGIS)
```sql
SELECT b.*
FROM buildings_building b
WHERE ST_Contains(
    ST_GeomFromGeoJSON('{"type":"Polygon","coordinates":[[[8.5,47.3],[8.6,47.3],[8.6,47.4],[8.5,47.4],[8.5,47.3]]]}'),
    b.location::geometry
);
```

### B.3 Meilisearch geo-radius search
```python
client.index('buildings').search(
    'Bahnhofstrasse',
    {
        'filter': '_geoRadius(47.3686, 8.5391, 500)',
        'sort': ['_geoPoint(47.3686, 8.5391):asc']
    }
)
```
