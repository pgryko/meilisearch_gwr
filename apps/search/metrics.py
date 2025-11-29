"""Custom Prometheus metrics for GWR search functionality.

This module defines application-specific metrics for monitoring
search performance and Meilisearch health.
"""

from prometheus_client import Counter, Histogram

# Search latency histogram - tracks how long search requests take
SEARCH_LATENCY = Histogram(
    "gwr_search_latency_seconds",
    "Search request latency in seconds",
    ["endpoint", "status"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

# Search request counter - tracks total search requests
SEARCH_REQUESTS = Counter(
    "gwr_search_requests_total",
    "Total number of search requests",
    ["endpoint", "status"],
)

# Meilisearch error counter - tracks connection and query errors
MEILISEARCH_ERRORS = Counter(
    "gwr_meilisearch_errors_total",
    "Total Meilisearch errors",
    ["error_type"],
)

# Index operation metrics
INDEX_OPERATIONS = Counter(
    "gwr_index_operations_total",
    "Total index operations (add, delete, reindex)",
    ["operation", "status"],
)

INDEX_DOCUMENTS = Counter(
    "gwr_indexed_documents_total",
    "Total documents indexed",
)


def record_search_request(endpoint: str, status: str, duration: float) -> None:
    """Record a search request with its latency.

    Args:
        endpoint: The search endpoint name (e.g., "search", "autocomplete", "geo").
        status: Request status ("success" or "error").
        duration: Request duration in seconds.
    """
    SEARCH_LATENCY.labels(endpoint=endpoint, status=status).observe(duration)
    SEARCH_REQUESTS.labels(endpoint=endpoint, status=status).inc()


def record_meilisearch_error(error_type: str) -> None:
    """Record a Meilisearch error.

    Args:
        error_type: Type of error (e.g., "connection", "timeout", "query").
    """
    MEILISEARCH_ERRORS.labels(error_type=error_type).inc()


def record_index_operation(operation: str, status: str, doc_count: int = 0) -> None:
    """Record an index operation.

    Args:
        operation: Operation type ("add", "delete", "reindex", "swap").
        status: Operation status ("success" or "error").
        doc_count: Number of documents affected (for add/reindex).
    """
    INDEX_OPERATIONS.labels(operation=operation, status=status).inc()
    if doc_count > 0 and status == "success":
        INDEX_DOCUMENTS.inc(doc_count)
