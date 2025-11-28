"""
GWR Microservice Django configuration.
"""

# Import celery app for Django to discover tasks
from .celery import app as celery_app

__all__ = ("celery_app",)
