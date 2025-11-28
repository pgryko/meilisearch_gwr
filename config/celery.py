"""
Celery configuration for GWR microservice.
"""

import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.base")

app = Celery("gwr")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

# Beat schedule for periodic tasks
app.conf.beat_schedule = {
    "daily-gwr-sync": {
        "task": "apps.importer.tasks.full_gwr_sync",
        "schedule": crontab(hour=3, minute=0),  # 3:00 AM daily
        "options": {"queue": "default"},
    },
}


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    print(f"Request: {self.request!r}")
