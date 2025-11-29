# Implementation Plan: Code Analysis Fixes

Based on the code analysis findings, this document outlines the implementation plan for addressing identified issues across security, performance, code quality, and architecture domains.

---

## Priority 1: Immediate (Week 1)

### 1.1 Add Rate Limiting to API

**Problem**: No rate limiting configured. API vulnerable to abuse/DoS.

**Solution**: Use Django Ninja's built-in throttling (no new dependencies needed).

**Files to modify**:
- `config/urls.py` - Add global throttling to NinjaAPI instance

**Implementation**:
```python
# config/urls.py
from ninja.throttling import AnonRateThrottle, AuthRateThrottle

api = NinjaAPI(
    title="GWR API",
    version="1.0.0",
    description="Swiss Federal Building Registry (GWR) API",
    throttle=[
        AnonRateThrottle('100/m'),   # 100 requests/minute for anonymous
        AuthRateThrottle('1000/m'),  # 1000 requests/minute for authenticated
    ],
)
```

**For sensitive endpoints (search)**, add router-level throttling:
```python
# apps/search/api.py
from ninja.throttling import AnonRateThrottle

router = Router(throttle=[AnonRateThrottle('60/m')])  # Stricter for search
```

**Estimated effort**: 30 minutes

---

### 1.2 Cache Stats Queries

**Problem**: `Building.objects.count()`, `Dwelling.objects.count()`, `Entrance.objects.count()` on 3.3M+ records per request.

**Solution**: Use Django's cache framework (Redis already configured in production).

**Files to modify**:
- `apps/frontend/views.py` - Add caching to `api_stats()`
- `config/settings/local.py` - Add cache configuration for development

**Implementation**:
```python
# apps/frontend/views.py
from django.core.cache import cache

STATS_CACHE_TTL = 300  # 5 minutes

def api_stats(request):
    """API endpoint for stats (used by HTMX on home page)."""
    stat = request.GET.get("stat")
    cache_key = f"gwr_stats_{stat}"

    # Try cache first
    cached_value = cache.get(cache_key)
    if cached_value is not None:
        return HttpResponse(cached_value)

    if stat == "buildings":
        count = Building.objects.count()
    elif stat == "dwellings":
        count = Dwelling.objects.count()
    elif stat == "entrances":
        count = Entrance.objects.count()
    else:
        return HttpResponse("0")

    formatted = f"{count:,}"
    cache.set(cache_key, formatted, STATS_CACHE_TTL)
    return HttpResponse(formatted)
```

```python
# config/settings/local.py (add)
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}
```

**Estimated effort**: 30 minutes

---

### 1.3 Enable OpenAPI Documentation

**Problem**: API documentation not accessible.

**Solution**: Django Ninja has OpenAPI built-in, just need to ensure it's accessible.

**Files to modify**:
- `config/urls.py` - Verify docs_url is set

**Implementation**:
```python
# config/urls.py
from ninja import Swagger

api = NinjaAPI(
    title="GWR API",
    version="1.0.0",
    description="Swiss Federal Building Registry (GWR) API",
    docs_url="/docs",  # Swagger UI at /api/v1/docs
    docs=Swagger(settings={"persistAuthorization": True}),
    openapi_url="/openapi.json",
)
```

**Result**: Swagger UI available at `/api/v1/docs`

**Estimated effort**: 15 minutes

---

## Priority 2: Short-term (Month 1)

### 2.1 Zero-Downtime Reindex

**Problem**: `delete_all()` then reindex causes search downtime.

**Solution**: Use Meilisearch index swapping pattern.

**Files to modify**:
- `apps/search/services.py` - Add zero-downtime reindex method
- `apps/search/management/commands/reindex_buildings.py` - Add swap option

**Implementation**:
```python
# apps/search/services.py - Add to BuildingIndexer class

def reindex_with_swap(self, batch_size: int = 5000) -> dict:
    """Zero-downtime reindex using index swap.

    Creates a temporary index, populates it, then swaps with production index.
    """
    from apps.buildings.models import Building
    import time

    # Generate temporary index name
    temp_index_name = f"{self.config.index_name}_temp_{int(time.time())}"

    logger.info(f"Starting zero-downtime reindex to temp index '{temp_index_name}'")

    # Create and configure temp index
    self.client.create_index(temp_index_name, {"primaryKey": self.config.primary_key})
    temp_index = self.client.index(temp_index_name)

    # Wait for index creation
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

    # Atomic swap
    swap_task = self.client.swap_indexes([
        (temp_index_name, self.config.index_name)
    ])
    self.client.wait_for_task(swap_task.task_uid)

    # Delete old index (now named temp_index_name after swap)
    try:
        self.client.delete_index(temp_index_name)
    except Exception:
        logger.warning(f"Could not delete old index {temp_index_name}")

    logger.info(f"Swap complete: {self.config.index_name} now has {total_indexed} documents")
    return {"indexed": total_indexed, "swapped": True}
```

**Estimated effort**: 2 hours

---

### 2.2 Consolidate Filter Parsing

**Problem**: Filter parsing logic duplicated in `apps/frontend/views.py` and `apps/search/api.py`.

**Solution**: Create shared filter utilities module.

**Files to create**:
- `apps/search/filters.py` - Shared filter parsing

**Files to modify**:
- `apps/frontend/views.py` - Use shared filters
- `apps/search/api.py` - Use shared filters (already uses FilterBuilder)

**Implementation**:
```python
# apps/search/filters.py (new file)
"""Shared filter parsing utilities."""

from typing import Any


def parse_int_filter(value: str | None) -> int | None:
    """Parse an integer filter value, returning None if invalid."""
    if not value:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def parse_request_filters(request) -> dict[str, Any]:
    """Parse filter parameters from HTTP request.

    Extracts and validates filter values from request.GET.

    Args:
        request: Django HTTP request object.

    Returns:
        Dict of validated filter values.
    """
    filters = {}

    if canton := request.GET.get("filter-canton") or request.GET.get("canton"):
        filters["canton"] = canton

    if status := parse_int_filter(
        request.GET.get("filter-status") or request.GET.get("status_code")
    ):
        filters["status_code"] = status

    if year_min := parse_int_filter(
        request.GET.get("filter-year-min") or request.GET.get("construction_year_min")
    ):
        filters["construction_year_min"] = year_min

    if year_max := parse_int_filter(
        request.GET.get("filter-year-max") or request.GET.get("construction_year_max")
    ):
        filters["construction_year_max"] = year_max

    if category := parse_int_filter(
        request.GET.get("filter-category") or request.GET.get("category_code")
    ):
        filters["category_code"] = category

    if municipality_id := parse_int_filter(request.GET.get("municipality_id")):
        filters["municipality_id"] = municipality_id

    if heating := parse_int_filter(request.GET.get("heating_system_1_code")):
        filters["heating_system_1_code"] = heating

    return filters


def get_sort_param(request) -> list[str] | None:
    """Extract sort parameter from request.

    Args:
        request: Django HTTP request object.

    Returns:
        List with single sort expression, or None.
    """
    sort_by = request.GET.get("sort-by") or request.GET.get("sort")
    if sort_by and sort_by != "egid":
        return [sort_by]
    return None
```

**Usage in views.py**:
```python
from apps.search.filters import parse_request_filters, get_sort_param

def htmx_search_results(request):
    query = request.GET.get("q", "")
    if not query or len(query) < 2:
        return HttpResponse("")

    filters = parse_request_filters(request)
    sort_list = get_sort_param(request)
    # ... rest of function
```

**Estimated effort**: 1 hour

---

## Priority 3: Medium-term (Quarter 1)

### 3.1 Add Monitoring and Metrics

**Problem**: No visibility into search latency, DB query times, etc.

**Solution**: Add `django-prometheus` for metrics export.

**Dependencies to add**:
```toml
# pyproject.toml
dependencies = [
    ...
    "django-prometheus>=2.3.1",
]
```

**Files to modify**:
- `pyproject.toml` - Add dependency
- `config/settings/base.py` - Add to INSTALLED_APPS and MIDDLEWARE
- `config/urls.py` - Add metrics endpoint

**Implementation**:
```python
# config/settings/base.py
INSTALLED_APPS = [
    ...
    "django_prometheus",
]

MIDDLEWARE = [
    "django_prometheus.middleware.PrometheusBeforeMiddleware",
    ...
    "django_prometheus.middleware.PrometheusAfterMiddleware",
]

# For database metrics
DATABASES = {
    "default": {
        "ENGINE": "django_prometheus.db.backends.postgis",  # Changed from gis
        ...
    }
}
```

```python
# config/urls.py
urlpatterns = [
    ...
    path("", include("django_prometheus.urls")),  # /metrics endpoint
]
```

**Custom metrics for search**:
```python
# apps/search/metrics.py (new file)
from prometheus_client import Histogram, Counter

SEARCH_LATENCY = Histogram(
    'gwr_search_latency_seconds',
    'Search request latency',
    ['endpoint', 'status']
)

SEARCH_REQUESTS = Counter(
    'gwr_search_requests_total',
    'Total search requests',
    ['endpoint', 'status']
)

MEILISEARCH_ERRORS = Counter(
    'gwr_meilisearch_errors_total',
    'Meilisearch connection errors',
    ['error_type']
)
```

**Estimated effort**: 3 hours

---

### 3.2 Meilisearch Connection Pooling

**Problem**: Client created per-request, no connection reuse.

**Solution**: Use singleton pattern for Meilisearch client.

**Files to modify**:
- `apps/search/client.py` (new file) - Singleton client

**Implementation**:
```python
# apps/search/client.py (new file)
"""Meilisearch client singleton."""

import threading
import meilisearch
from django.conf import settings


class MeilisearchClient:
    """Thread-safe singleton Meilisearch client."""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._client = meilisearch.Client(
                        settings.MEILISEARCH_URL,
                        settings.MEILISEARCH_KEY,
                    )
        return cls._instance

    @property
    def client(self) -> meilisearch.Client:
        return self._client


def get_meilisearch_client() -> meilisearch.Client:
    """Get the singleton Meilisearch client."""
    return MeilisearchClient().client
```

**Update services.py**:
```python
# apps/search/services.py
from apps.search.client import get_meilisearch_client

class SearchService:
    def __init__(self, config: BuildingIndexConfig | None = None):
        self.config = config or BuildingIndexConfig()
        self.filter_builder = FilterBuilder()

    @property
    def client(self) -> meilisearch.Client:
        return get_meilisearch_client()
```

**Estimated effort**: 1 hour

---

## Summary

| Priority | Item | Effort | Impact |
|----------|------|--------|--------|
| P1 | Rate limiting | 30 min | High - Security |
| P1 | Stats caching | 30 min | High - Performance |
| P1 | OpenAPI docs | 15 min | Medium - DX |
| P2 | Zero-downtime reindex | 2 hrs | High - Reliability |
| P2 | Filter consolidation | 1 hr | Medium - Maintainability |
| P3 | Prometheus metrics | 3 hrs | Medium - Observability |
| P3 | Connection pooling | 1 hr | Medium - Performance |

**Total estimated effort**: ~8.5 hours

---

## Testing Checklist

After implementation:

- [ ] Rate limiting: Verify 429 responses after exceeding limits
- [ ] Stats caching: Verify cache hit/miss behavior
- [ ] OpenAPI: Access `/api/v1/docs` and verify all endpoints documented
- [ ] Zero-downtime reindex: Run during search, verify no interruption
- [ ] Filter consolidation: Run existing search tests
- [ ] Metrics: Verify `/metrics` endpoint returns Prometheus format
- [ ] Connection pooling: Verify client reuse across requests
