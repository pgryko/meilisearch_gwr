# Code Analysis Findings

## Security Findings

### No Rate Limiting
- **Severity**: Medium
- **Location**: All API endpoints under `/api/v1/`
- **Risk**: API abuse, DoS potential
- **Fix**: Add `django-ratelimit` or DRF throttling

### Raw SQL with Dynamic Values
- **Severity**: Low
- **Location**: `apps/buildings/services/importer.py:919`
- **Code**: `cursor.execute(f'DROP INDEX IF EXISTS "{idx["name"]}"')`
- **Risk**: Minimal (internal data source)
- **Fix**: Use parameterized query or validate index names

### Broad Exception Handling
- **Severity**: Low
- **Locations**: Multiple `except Exception` blocks
- **Risk**: Masks specific errors
- **Fix**: Catch specific exceptions

## Performance Findings

### Reindex Causes Downtime
- **Severity**: High
- **Location**: `apps/search/services.py:276-285`
- **Issue**: `delete_all()` then reindex leaves empty index
- **Fix**: Use Meilisearch index swapping pattern

### Uncached Count Queries
- **Severity**: Medium
- **Location**: `apps/frontend/views.py:238-246`
- **Issue**: `Model.objects.count()` on 3.3M+ records per request
- **Fix**: Cache with 5-minute TTL

### No Meilisearch Connection Pooling
- **Severity**: Medium
- **Location**: `apps/search/services.py:196-203`
- **Issue**: Client created per-request
- **Fix**: Use singleton or connection pool

## Code Quality Findings

### Duplicated Filter Parsing
- **Location**: `apps/frontend/views.py:66-87` duplicates API logic
- **Fix**: Extract to `apps/search/filters.py`

### Magic Numbers
- **Locations**: Status codes 1001-1005, 3001-3004 scattered
- **Fix**: Use constants from `gwr_filters.py`

### Missing Type Hints
- **Location**: View functions in `apps/frontend/views.py`
- **Fix**: Add return type annotations

## Architecture Findings

### Empty/Unused Apps
- `apps/importer/` - mostly empty, logic in `apps/buildings/services/`
- `accounts` - listed in INSTALLED_APPS but not implemented

### Missing API Features
- No OpenAPI docs (Django Ninja supports it)
- No authentication/API keys
- Inconsistent health endpoints per router

## Metrics

| Domain | Score | Notes |
|--------|-------|-------|
| Security | 7/10 | Good basics, needs rate limiting |
| Performance | 7/10 | Good ORM, needs caching |
| Code Quality | 8/10 | Well-organized |
| Architecture | 8/10 | Clean separation |
| Tests | 7/10 | 11 test files, good coverage |
| Documentation | 8/10 | ADRs present |
| **Overall** | **7.5/10** | Solid foundation |

## Implementation Plan Created

Detailed plan at `IMPLEMENTATION_PLAN.md`:

| Priority | Item | Effort | Status |
|----------|------|--------|--------|
| P1 | Rate limiting | 30 min | Planned |
| P1 | Stats caching | 30 min | Planned |
| P1 | OpenAPI docs | 15 min | Planned |
| P2 | Zero-downtime reindex | 2 hrs | Planned |
| P2 | Filter consolidation | 1 hr | Planned |
| P3 | Prometheus metrics | 3 hrs | Planned |
| P3 | Connection pooling | 1 hr | Planned |

**Total: ~8.5 hours**
