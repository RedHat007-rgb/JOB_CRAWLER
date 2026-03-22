from celery import Celery
from app.config import settings

# Initialize Celery
celery_app = Celery(
    "job_scraper",
    broker=settings.CELERY_BROKER,
    backend=settings.CELERY_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes hard limit
    task_soft_time_limit=25 * 60,  # 25 minutes soft limit
    worker_prefetch_multiplier=1,
    # Scrapy/Twisted reactors are not restartable inside the same worker child.
    # Recycling after every task keeps each crawl isolated and repeatable.
    worker_max_tasks_per_child=1,
)

# IMPORTANT: Import task modules so Celery can discover them
# This MUST happen after celery_app is created
try:
    from app.tasks import scrapy_tasks
except ImportError as e:
    print(f"Warning: Could not import scrapy_tasks: {e}")

# Auto-discover tasks from all modules
celery_app.autodiscover_tasks(['app.tasks'])


@celery_app.task(bind=True, name="app.celery_worker.test_task")
def test_task(self):
    """Test task to verify Celery is working"""
    return {"status": "Celery is working!", "task_id": self.request.id}
