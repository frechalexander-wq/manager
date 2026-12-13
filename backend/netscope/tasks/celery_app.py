"""Celery worker & beat scheduler configuration."""
from celery import Celery
from celery.schedules import crontab
from ..config import get_settings

settings = get_settings()

app = Celery(
    "netscope",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["netscope.tasks.jobs"],
)

app.conf.update(
    timezone=settings.tz,
    enable_utc=True,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_routes={
        "discovery.*": {"queue": "scans"},
        "vuln.*": {"queue": "scans"},
        "metrics.*": {"queue": "metrics"},
    },
    beat_schedule={
        "metrics-poll-30s": {
            "task": "metrics.poll",
            "schedule": 30.0,
        },
        "discovery-every-hour": {
            "task": "discovery.full",
            "schedule": crontab(minute=0),
        },
        "vuln-scan-weekly": {
            "task": "vuln.scan",
            "schedule": crontab(hour=3, minute=0, day_of_week="sun"),
        },
    },
)
