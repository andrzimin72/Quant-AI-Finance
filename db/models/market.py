# src/db/models/market.py
"""
Market data models: snapshots, OIS rates, swap rates, yield curves.
"""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, CreatedAtMixin


class MarketSnapshot(CreatedAtMixin, Base):
    """Point-in-time snapshot of market data from external sources."""
    __tablename__ = "market_snapshots"
    __table_args__ = (
        CheckConstraint(
            "currency IN ('USD', 'EUR', 'GBP', 'JPY', 'CHF')",
            name="chk_market_snapshot_currency"
        ),
        CheckConstraint(
            "source IN ('FRED', 'ECB', 'Bloomberg', 'Refinitiv', 'Manual')",
            name="chk_market_snapshot_source"
        ),
        CheckConstraint(
            "status IN ('VALID', 'STALE', 'ERROR', 'PENDING')",
            name="chk_market_snapshot_status"
        ),
        Index("idx_market_snapshots_timestamp", "timestamp"),
        Index("idx_market_snapshots_currency", "currency"),
        Index("idx_market_snapshots_source", "source"),
        {"comment": "Point-in-time snapshot of market data"},
    )

    snapshot_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="VALID"
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    ois_rates: Mapped[List["OISRate"]] = relationship(
        back_populates="snapshot", cascade="all, delete-orphan"
    )
    swap_rates: Mapped[List["SwapRate"]] = relationship(
        back_populates="snapshot", cascade="all, delete-orphan"
    )
    yield_curves: Mapped[List["YieldCurve"]] = relationship(
        back_populates="snapshot", cascade="all, delete-orphan"
    )
    model_configs: Mapped[List["ModelConfig"]] = relationship(back_populates="snapshot")


class OISRate(CreatedAtMixin, Base):
    """Overnight Indexed Swap rates (SOFR, €STR, SONIA)."""
    __tablename__ = "ois_rates"
    __table_args__ = (
        CheckConstraint("maturity > 0", name="chk_ois_maturity_positive"),
        CheckConstraint(
            "curve_type IN ('SOFR', 'ESTR', 'SONIA', 'TONA')",
            name="chk_ois_curve_type"
        ),
        UniqueConstraint("snapshot_id", "maturity", "curve_type", name="uq_ois_rate"),
        Index("idx_ois_rates_snapshot", "snapshot_id"),
        Index("idx_ois_rates_maturity", "maturity"),
        {"comment": "Overnight Indexed Swap rates for discount curve"},
    )

    rate_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    snapshot_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("market_snapshots.snapshot_id", ondelete="CASCADE"),
        nullable=False,
    )
    maturity: Mapped[float] = mapped_column(Float, nullable=False)
    rate: Mapped[float] = mapped_column(Float, nullable=False)
    curve_type: Mapped[str] = mapped_column(String(20), nullable=False)
    day_count: Mapped[str] = mapped_column(
        String(20), nullable=False, default="Act/360"
    )

    # Relationships
    snapshot: Mapped["MarketSnapshot"] = relationship(back_populates="ois_rates")


class SwapRate(CreatedAtMixin, Base):
    """Interest Rate Swap rates for forward curve projection."""
    __tablename__ = "swap_rates"
    __table_args__ = (
        CheckConstraint("maturity > 0", name="chk_swap_maturity_positive"),
        CheckConstraint(
            "frequency IN (1, 2, 4, 12)",
            name="chk_swap_frequency"
        ),
        CheckConstraint(
            "tenor IN ('1M', '3M', '6M', '12M')",
            name="chk_swap_tenor"
        ),
        UniqueConstraint("snapshot_id", "maturity", "tenor", name="uq_swap_rate"),
        Index("idx_swap_rates_snapshot", "snapshot_id"),
        Index("idx_swap_rates_maturity", "maturity"),
        {"comment": "Interest Rate Swap rates for forward curve"},
    )

    rate_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    snapshot_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("market_snapshots.snapshot_id", ondelete="CASCADE"),
        nullable=False,
    )
    maturity: Mapped[float] = mapped_column(Float, nullable=False)
    rate: Mapped[float] = mapped_column(Float, nullable=False)
    frequency: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    day_count: Mapped[str] = mapped_column(
        String(20), nullable=False, default="Act/360"
    )
    tenor: Mapped[str] = mapped_column(
        String(10), nullable=False, default="3M"
    )

    # Relationships
    snapshot: Mapped["MarketSnapshot"] = relationship(back_populates="swap_rates")


class YieldCurve(CreatedAtMixin, Base):
    """Computed yield curves at specific maturities."""
    __tablename__ = "yield_curves"
    __table_args__ = (
        CheckConstraint("model IN ('Market', 'Vasicek', 'HullWhite', 'CIR', 'NelsonSiegel')",
                        name="chk_yield_curve_model"),
        CheckConstraint("maturity >= 0", name="chk_yield_curve_maturity"),
        CheckConstraint("zcb_price > 0 AND zcb_price <= 1", name="chk_yield_curve_zcb"),
        UniqueConstraint("snapshot_id", "model", "maturity", name="uq_yield_curve"),
        Index("idx_yield_curves_snapshot", "snapshot_id"),
        Index("idx_yield_curves_model", "model"),
        {"comment": "Computed yield curves"},
    )

    curve_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    snapshot_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("market_snapshots.snapshot_id", ondelete="CASCADE"),
        nullable=False,
    )
    model: Mapped[str] = mapped_column(String(30), nullable=False)
    maturity: Mapped[float] = mapped_column(Float, nullable=False)
    zcb_price: Mapped[float] = mapped_column(Float, nullable=False)
    spot_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    forward_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Relationships
    snapshot: Mapped["MarketSnapshot"] = relationship(back_populates="yield_curves")