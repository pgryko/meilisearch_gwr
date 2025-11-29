"""Meilisearch client singleton for connection pooling.

This module provides a thread-safe singleton Meilisearch client
to avoid creating new connections on every request.
"""

import threading

import meilisearch
from django.conf import settings


class MeilisearchClient:
    """Thread-safe singleton Meilisearch client.

    Using a singleton pattern ensures we reuse the same client instance
    across all requests, benefiting from connection pooling in the
    underlying HTTP client.
    """

    _instance: "MeilisearchClient | None" = None
    _lock = threading.Lock()
    _client: meilisearch.Client | None = None

    def __new__(cls) -> "MeilisearchClient":
        if cls._instance is None:
            with cls._lock:
                # Double-check locking pattern
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._client = meilisearch.Client(
                        settings.MEILISEARCH_URL,
                        settings.MEILISEARCH_KEY,
                    )
        return cls._instance

    @property
    def client(self) -> meilisearch.Client:
        """Get the Meilisearch client instance."""
        if self._client is None:
            raise RuntimeError("MeilisearchClient not properly initialized")
        return self._client


def get_meilisearch_client() -> meilisearch.Client:
    """Get the singleton Meilisearch client.

    Returns:
        The shared Meilisearch client instance.

    Example:
        >>> client = get_meilisearch_client()
        >>> index = client.index("buildings")
        >>> results = index.search("Zürich")
    """
    return MeilisearchClient().client
