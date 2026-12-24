# src/db/models/pricing.py
"""
Pricing results, XVA calculations, and Greeks.
"""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, CreatedAtMixin


class PricingResult(CreatedAtMixin, Base):
    """Derivative pricing results."""
    __tablename__ = "pricing_results"
    __table_args__ = (
        CheckConstraint(
            "instrument IN ('Caplet', 'Cap', 'Swaption', 'Bermudan', 'Floor', 'Floorlet')",
            name="chk_pricing_instrument"
        ),
        CheckConstraint(
            "currency IN ('USD', 'EUR', 'GBP')",
            name="chk_pricing_currency"
        ),
        CheckConstraint("n_paths > 0", name="chk_pricing_n_paths"),
        CheckConstraint("compute_time_ms >= 0", name="chk_pricing_compute_time"),
        Index("idx_pricing_model", "model_id"),
        Index("idx_pricing_instrument", "instrument"),
        Index("idx_pricing_computed", "computed_at"),
        Index("idx_pricing_metadata", "metadata", postgresql_using="gin"),
        {"comment": "Derivative pricing results"},
    )

    price_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    model_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("model_configs.model_id", ondelete="RESTRICT"),
        nullable=False,
    )
    instrument: Mapped[str] = mapped_column(String(30), nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    n_paths: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    compute_time_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    from_cache: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cache_key: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    metadata_: Mapped[Optional[dict]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict, server_default="{}"
    )

    # Relationships
    model_config: Mapped["ModelConfig"] = relationship(back_populates="pricing_results")
    xva_result: Mapped[Optional["XVAResult"]] = relationship(
        back_populates="pricing_result", uselist=False, cascade="all, delete-orphan"
    )
    greeks_results: Mapped[List["GreeksResult"]] = relationship(
        back_populates="pricing_result", cascade="all, delete-orphan"
    )


class XVAResult(CreatedAtMixin, Base):
    """Counterparty credit risk adjustments (CVA/DVA/FVA)."""
    __tablename__ = "xva_results"
    __table_args__ = (
        CheckConstraint("cva_usd >= 0", name="chk_xva_cva"),
        CheckConstraint("dva_usd >= 0", name="chk_xva_dva"),
        CheckConstraint("fva_usd >= 0", name="chk_xva_fva"),
        CheckConstraint("hazard_rate >= 0", name="chk_xva_hazard"),
        CheckConstraint(
            "recovery_rate BETWEEN 0 AND 1",
            name="chk_xva_recovery"
        ),
        CheckConstraint("n_paths > 0", name="chk_xva_n_paths"),
        UniqueConstraint("pricing_id", name="uq_xva_pricing"),
        Index("idx_xva_pricing", "pricing_id"),
        Index("idx_xva_computed", "computed_at"),
        {"comment": "Counterparty credit risk adjustments"},
    )

    xva_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    pricing_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("pricing_results.price_id", ondelete="CASCADE"),
        nullable=False,
    )
    cva_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    dva_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    fva_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    hazard_rate: Mapped[float] = mapped_column(Float, nullable=False)
    recovery_rate: Mapped[float] = mapped_column(Float, nullable=False)
    n_paths: Mapped[int] = mapped_column(Integer, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    # Relationships
    pricing_result: Mapped["PricingResult"] = relationship(back_populates="xva_result")
    exposure_profiles: Mapped[List["ExposureProfile"]] = relationship(
        back_populates="xva_result", cascade="all, delete-orphan"
    )


class ExposureProfile(CreatedAtMixin, Base):
    """Expected Exposure and PFE at monitoring times."""
    __tablename__ = "exposure_profiles"
    __table_args__ = (
        CheckConstraint("monitoring_time >= 0", name="chk_exposure_time"),
        CheckConstraint("expected_exposure >= 0", name="chk_exposure_ee"),
        CheckConstraint("pfe_95 >= 0", name="chk_exposure_pfe95"),
        CheckConstraint("pfe_99 >= 0", name="chk_exposure_pfe99"),
        UniqueConstraint("xva_id", "monitoring_time", name="uq_exposure_time"),
        Index("idx_exposure_xva", "xva_id"),
        {"comment": "Expected Exposure profile points"},
    )

    exposure_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    xva_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("xva_results.xva_id", ondelete="CASCADE"),
        nullable=False,
    )
    monitoring_time: Mapped[float] = mapped_column(Float, nullable=False)
    expected_exposure: Mapped[float] = mapped_column(Float, nullable=False)
    pfe_95: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pfe_99: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Relationships
    xva_result: Mapped["XVAResult"] = relationship(back_populates="exposure_profiles")


class GreeksResult(CreatedAtMixin, Base):
    """Risk sensitivities (Greeks) computed via autodiff."""
    __tablename__ = "greeks_results"
    __table_args__ = (
        CheckConstraint(
            "method IN ('Autodiff', 'FiniteDiff', 'Pathwise', 'LikelihoodRatio')",
            name="chk_greeks_method"
        ),
        CheckConstraint("compute_time_ms >= 0", name="chk_greeks_compute_time"),
        UniqueConstraint("pricing_id", "method", name="uq_greeks_method"),
        Index("idx_greeks_pricing", "pricing_id"),
        {"comment": "Risk sensitivities (Greeks)"},
    )

    greeks_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    pricing_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("pricing_results.price_id", ondelete="CASCADE"),
        nullable=False,
    )
    delta: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    gamma: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    vega: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    theta_greek: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rho_greek: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    method: Mapped[str] = mapped_column(
        String(20), nullable=False, default="Autodiff"
    )
    compute_time_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Relationships
    pricing_result: Mapped["PricingResult"] = relationship(back_populates="greeks_results")