# src/db/models/infrastructure.py
"""
Infrastructure models: cache entries, Celery tasks, Kafka events.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class CacheEntry(Base):
    """Persistent record of Redis cache entries."""
    __tablename__ = "cache_entries"
    __table_args__ = (
        CheckConstraint(
            "namespace IN ('pricing', 'sabr', 'bermudan', 'xva', 'explorer')",
            name="chk_cache_namespace"
        ),
        CheckConstraint("ttl_seconds > 0", name="chk_cache_ttl"),
        CheckConstraint("size_bytes >= 0", name="chk_cache_size"),
        Index("idx_cache_namespace", "namespace"),
        Index("idx_cache_function", "function_name"),
        Index("idx_cache_expires", "expires_at"),
        {"comment": "Persistent cache entry records"},
    )

    cache_key: Mapped[str] = mapped_column(String(100), primary_key=True)
    namespace: Mapped[str] = mapped_column(String(30), nullable=False)
    function_name: Mapped[str] = mapped_column(String(100), nullable=False)
    result_value: Mapped[dict] = mapped_column(JSONB, nullable=False)
    ttl_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    hit_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class CacheMetric(Base):
    """Time-series of cache hit/miss metrics (partitioned by month)."""
    __tablename__ = "cache_metrics"
    __table_args__ = (
        CheckConstraint(
            "status IN ('HIT', 'MISS')",
            name="chk_cache_metric_status"
        ),
        CheckConstraint("latency_ms >= 0", name="chk_cache_metric_latency"),
        Index("idx_cache_metrics_ts", "timestamp"),
        Index("idx_cache_metrics_fn", "function_name"),
        Index("idx_cache_metrics_status", "status"),
        # Note: Partitioning managed via raw SQL / Alembic
        {"comment": "Cache hit/miss time-series (partitioned)"},
    )

    metric_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True, nullable=False
    )
    function_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False)


class CeleryTask(Base):
    """Async task tracking for Celery workers."""
    __tablename__ = "celery_tasks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'STARTED', 'PROGRESS', 'SUCCESS', 'FAILURE', 'RETRY', 'REVOKED')",
            name="chk_celery_status"
        ),
        CheckConstraint(
            "progress_percent BETWEEN 0 AND 100",
            name="chk_celery_progress"
        ),
        CheckConstraint("retry_count >= 0", name="chk_celery_retry"),
        Index("idx_celery_status", "status"),
        Index("idx_celery_type", "task_type"),
        Index("idx_celery_queued", "queued_at"),
        Index("idx_celery_worker", "worker_id"),
        {"comment": "Celery async task tracking"},
    )

    task_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    task_type: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="PENDING"
    )
    progress_percent: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    result_payload: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    queued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    worker_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    metadata_: Mapped[Optional[dict]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict, server_default="{}"
    )


class KafkaEvent(Base):
    """Kafka event audit log (partitioned by day)."""
    __tablename__ = "kafka_events"
    __table_args__ = (
        CheckConstraint("partition_num >= 0", name="chk_kafka_partition"),
        Index("idx_kafka_topic", "topic"),
        Index("idx_kafka_produced", "produced_at"),
        Index("idx_kafka_payload", "payload", postgresql_using="gin"),
        # Note: Partitioning managed via raw SQL / Alembic
        {"comment": "Kafka event audit log (partitioned)"},
    )

    event_uuid: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    offset_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    topic: Mapped[str] = mapped_column(String(100), nullable=False)
    partition_num: Mapped[int] = mapped_column(Integer, nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    produced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True, nullable=False
    )
    producer_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    consumer_group: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    consumed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )