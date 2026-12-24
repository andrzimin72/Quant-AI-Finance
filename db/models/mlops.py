# src/db/models/mlops.py
"""
MLOps models: MLflow runs, drift checks, system metrics.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class MLflowRun(Base):
    """MLflow experiment tracking for AI model governance."""
    __tablename__ = "mlflow_runs"
    __table_args__ = (
        CheckConstraint(
            "run_type IN ('training', 'inference', 'calibration', 'evaluation')",
            name="chk_mlflow_run_type"
        ),
        CheckConstraint(
            "status IN ('RUNNING', 'FINISHED', 'FAILED', 'KILLED')",
            name="chk_mlflow_status"
        ),
        Index("idx_mlflow_experiment", "experiment_name"),
        Index("idx_mlflow_type", "run_type"),
        Index("idx_mlflow_status", "status"),
        Index("idx_mlflow_started", "started_at"),
        Index("idx_mlflow_params", "parameters", postgresql_using="gin"),
        Index("idx_mlflow_metrics", "metrics", postgresql_using="gin"),
        {"comment": "MLflow experiment tracking"},
    )

    run_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    experiment_name: Mapped[str] = mapped_column(String(200), nullable=False)
    run_type: Mapped[str] = mapped_column(String(30), nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    ended_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="RUNNING"
    )
    parameters: Mapped[Optional[dict]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    metrics: Mapped[Optional[dict]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    model_artifact: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tags: Mapped[Optional[dict]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )


class DriftCheck(Base):
    """Concept drift detection results for AI model safety."""
    __tablename__ = "drift_checks"
    __table_args__ = (
        CheckConstraint("mahalanobis_distance >= 0", name="chk_drift_distance"),
        CheckConstraint("threshold > 0", name="chk_drift_threshold"),
        CheckConstraint(
            "action_taken IN ('AI_MODEL', 'CLASSICAL_FALLBACK', 'ALERT', 'NONE')",
            name="chk_drift_action"
        ),
        Index("idx_drift_timestamp", "timestamp"),
        Index("idx_drift_is_drift", "is_drift",
              postgresql_where=Text("is_drift = TRUE")),
        Index("idx_drift_action", "action_taken"),
        Index("idx_drift_model", "model_id"),
        {"comment": "Concept drift detection results"},
    )

    check_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    mahalanobis_distance: Mapped[float] = mapped_column(Float, nullable=False)
    threshold: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    is_drift: Mapped[bool] = mapped_column(Boolean, nullable=False)
    regime_detected: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    action_taken: Mapped[str] = mapped_column(String(30), nullable=False)
    pca_scores: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    model_id: Mapped[Optional[UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("model_configs.model_id", ondelete="SET NULL"),
        nullable=True,
    )
    metadata_: Mapped[Optional[dict]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict, server_default="{}"
    )


class SystemMetric(Base):
    """Prometheus-compatible system metrics (partitioned by month)."""
    __tablename__ = "system_metrics"
    __table_args__ = (
        CheckConstraint(
            "unit IN ('percent', 'bytes', 'seconds', 'count', 'ratio')",
            name="chk_system_metric_unit"
        ),
        CheckConstraint(
            "source IN ('fastapi', 'celery_worker', 'redis', 'kafka', 'host')",
            name="chk_system_metric_source"
        ),
        Index("idx_system_metrics_name", "metric_name"),
        Index("idx_system_metrics_ts", "timestamp"),
        Index("idx_system_metrics_source", "source"),
        # Note: Partitioning managed via raw SQL / Alembic
        {"comment": "System metrics (partitioned)"},
    )

    metric_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True, nullable=False
    )
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    source: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    labels: Mapped[Optional[dict]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )