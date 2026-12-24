# src/tasks/celery_app.py
"""
Celery application configuration with Redis broker and result backend.
"""

import os
from celery import Celery
from celery.signals import worker_ready

# Redis URLs (can be overridden via environment variables)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
REDIS_RESULT_URL = os.getenv("REDIS_RESULT_URL", "redis://localhost:6379/1")

# ==========================================
# CELERY APPLICATION
# ==========================================
celery_app = Celery(
    'quantai_tasks',
    broker=REDIS_URL,
    backend=REDIS_RESULT_URL,
    include=['src.tasks.xva_tasks']
)

# ==========================================
# CELERY CONFIGURATION
# ==========================================
celery_app.conf.update(
    # Serialization
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    
    # Timezone
    timezone='UTC',
    enable_utc=True,
    
    # Task execution
    task_track_started=True,
    task_time_limit=600,          # 10 minute max per task
    task_soft_time_limit=540,     # Soft limit at 9 minutes
    worker_prefetch_multiplier=1, # Important for long tasks
    worker_max_tasks_per_child=50, # Restart worker after 50 tasks (memory management)
    
    # Result backend
    result_expires=3600,          # Results expire after 1 hour
    result_extended=True,         # Extended result metadata
    
    # Task routes (organize tasks into queues)
    task_routes={
        'src.tasks.xva_tasks.*': {'queue': 'risk'},
    },
    
    # Beat schedule (periodic tasks - optional)
    beat_schedule={
        # Example: cleanup old results every hour
        # 'cleanup-old-results': {
        #     'task': 'src.tasks.maintenance.cleanup_old_results',
        #     'schedule': 3600.0,
        # },
    },
)


# ==========================================
# WORKER SIGNALS
# ==========================================
@worker_ready.connect
def on_worker_ready(**kwargs):
    """Called when a Celery worker is ready."""
    print("✅ Celery worker ready and connected to Redis")