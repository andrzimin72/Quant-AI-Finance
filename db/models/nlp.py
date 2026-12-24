# src/db/models/nlp.py
"""
NLP pipeline models: events, sentiment analysis, quant mappings.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, CreatedAtMixin


class NLPEvent(CreatedAtMixin, Base):
    """Raw Central Bank communications for NLP processing."""
    __tablename__ = "nlp_events"
    __table_args__ = (
        CheckConstraint(
            "source IN ('FED', 'ECB', 'BOE', 'BOJ', 'SNB', 'Other')",
            name="chk_nlp_source"
        ),
        CheckConstraint(
            "event_type IN ('FOMC', 'PressConf', 'Speech', 'Minutes', 'Testimony')",
            name="chk_nlp_event_type"
        ),
        CheckConstraint(
            "language IN ('en', 'de', 'fr', 'it', 'es', 'ja')",
            name="chk_nlp_language"
        ),
        Index("idx_nlp_events_timestamp", "timestamp"),
        Index("idx_nlp_events_source", "source"),
        Index("idx_nlp_events_type", "event_type"),
        # Note: Full-text search index created via raw SQL or Alembic
        {"comment": "Raw Central Bank communications"},
    )

    event_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    speaker: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)
    language: Mapped[str] = mapped_column(String(5), nullable=False, default="en")
    url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    sentiment_result: Mapped[Optional["SentimentResult"]] = relationship(
        back_populates="event", uselist=False, cascade="all, delete-orphan"
    )


class SentimentResult(CreatedAtMixin, Base):
    """LLM-parsed sentiment scores and regime classifications."""
    __tablename__ = "sentiment_results"
    __table_args__ = (
        CheckConstraint(
            "sentiment_score BETWEEN -1 AND 1",
            name="chk_sentiment_score"
        ),
        CheckConstraint(
            "regime IN ('SoftLanding', 'Stagflation', 'Recession', 'Overheating', 'Unknown')",
            name="chk_sentiment_regime"
        ),
        CheckConstraint(
            "confidence BETWEEN 0 AND 1",
            name="chk_sentiment_confidence"
        ),
        CheckConstraint("inference_time_ms >= 0", name="chk_sentiment_time"),
        UniqueConstraint("event_id", "llm_model", name="uq_sentiment_model"),
        Index("idx_sentiment_event", "event_id"),
        Index("idx_sentiment_score", "sentiment_score"),
        Index("idx_sentiment_regime", "regime"),
        Index("idx_sentiment_created", "created_at"),
        {"comment": "LLM-parsed sentiment results"},
    )

    sentiment_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    event_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("nlp_events.event_id", ondelete="CASCADE"),
        nullable=False,
    )
    sentiment_score: Mapped[float] = mapped_column(Float, nullable=False)
    regime: Mapped[str] = mapped_column(String(30), nullable=False)
    llm_model: Mapped[str] = mapped_column(String(100), nullable=False)
    inference_time_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    raw_llm_output: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    # Relationships
    event: Mapped["NLPEvent"] = relationship(back_populates="sentiment_result")
    quant_mapping: Mapped[Optional["QuantMapping"]] = relationship(
        back_populates="sentiment_result", uselist=False, cascade="all, delete-orphan"
    )


class QuantMapping(CreatedAtMixin, Base):
    """Neural network mapping: sentiment → SDE parameters."""
    __tablename__ = "quant_mappings"
    __table_args__ = (
        CheckConstraint("predicted_lambda >= 0", name="chk_mapping_lambda"),
        Index("idx_mapping_sentiment", "sentiment_id"),
        Index("idx_mapping_lambda", "predicted_lambda"),
        Index("idx_mapping_created", "mapped_at"),
        {"comment": "Sentiment → SDE parameter mappings"},
    )

    mapping_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    sentiment_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("sentiment_results.sentiment_id", ondelete="CASCADE"),
        nullable=False,
    )
    predicted_lambda: Mapped[float] = mapped_column(Float, nullable=False)
    theta_shift: Mapped[float] = mapped_column(Float, nullable=False)
    bridge_model: Mapped[str] = mapped_column(String(100), nullable=False)
    mapped_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    metadata_: Mapped[Optional[dict]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict, server_default="{}"
    )

    # Relationships
    sentiment_result: Mapped["SentimentResult"] = relationship(
        back_populates="quant_mapping"
    )