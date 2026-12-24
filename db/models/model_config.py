# src/db/models/model_config.py
"""
Model configuration and parameter tables for all short-rate and volatility models.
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
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, TimestampMixin


class ModelConfig(TimestampMixin, Base):
    """Master record for calibrated models."""
    __tablename__ = "model_configs"
    __table_args__ = (
        CheckConstraint(
            "model_type IN ('Vasicek', 'CIR', 'HullWhite', 'SABR', 'JumpDiffusion')",
            name="chk_model_config_type"
        ),
        CheckConstraint(
            "calibration_method IN ('L-BFGS-B', 'AI_NN', 'Bootstrap', 'MLE', 'Bayesian')",
            name="chk_model_config_method"
        ),
        CheckConstraint("fit_error >= 0", name="chk_model_config_fit_error"),
        Index("idx_model_configs_type", "model_type"),
        Index("idx_model_configs_active", "is_active",
              postgresql_where=Text("is_active = TRUE")),
        Index("idx_model_configs_calibrated", "calibrated_at"),
        {"comment": "Master record for calibrated models"},
    )

    model_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    model_type: Mapped[str] = mapped_column(String(30), nullable=False)
    calibrated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    calibration_method: Mapped[str] = mapped_column(String(30), nullable=False)
    fit_error: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    snapshot_id: Mapped[Optional[UUID]] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("market_snapshots.snapshot_id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    snapshot: Mapped[Optional["MarketSnapshot"]] = relationship(
        back_populates="model_configs"
    )
    vasicek_params: Mapped[Optional["VasicekParams"]] = relationship(
        back_populates="model_config", cascade="all, delete-orphan"
    )
    cir_params: Mapped[Optional["CIRParams"]] = relationship(
        back_populates="model_config", cascade="all, delete-orphan"
    )
    hull_white_params: Mapped[Optional["HullWhiteParams"]] = relationship(
        back_populates="model_config", cascade="all, delete-orphan"
    )
    sabr_params: Mapped[Optional["SABRParams"]] = relationship(
        back_populates="model_config", cascade="all, delete-orphan"
    )
    jump_diffusion_params: Mapped[Optional["JumpDiffusionParams"]] = relationship(
        back_populates="model_config", cascade="all, delete-orphan"
    )
    pricing_results: Mapped[List["PricingResult"]] = relationship(back_populates="model_config")


class VasicekParams(Base):
    """Vasicek model parameters: dr = κ(θ - r)dt + σdW"""
    __tablename__ = "vasicek_params"
    __table_args__ = (
        CheckConstraint("kappa > 0", name="chk_vasicek_kappa"),
        CheckConstraint("sigma > 0", name="chk_vasicek_sigma"),
        UniqueConstraint("model_id", name="uq_vasicek_model"),
        {"comment": "Vasicek model parameters"},
    )

    param_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    model_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("model_configs.model_id", ondelete="CASCADE"),
        nullable=False,
    )
    r0: Mapped[float] = mapped_column(Float, nullable=False)
    kappa: Mapped[float] = mapped_column(Float, nullable=False)
    theta: Mapped[float] = mapped_column(Float, nullable=False)
    sigma: Mapped[float] = mapped_column(Float, nullable=False)
    r0_std: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    kappa_std: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    theta_std: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sigma_std: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Relationships
    model_config: Mapped["ModelConfig"] = relationship(back_populates="vasicek_params")


class CIRParams(Base):
    """CIR model parameters with Feller condition."""
    __tablename__ = "cir_params"
    __table_args__ = (
        CheckConstraint("kappa > 0", name="chk_cir_kappa"),
        CheckConstraint("theta >= 0", name="chk_cir_theta"),
        CheckConstraint("sigma > 0", name="chk_cir_sigma"),
        UniqueConstraint("model_id", name="uq_cir_model"),
        {"comment": "CIR model parameters"},
    )

    param_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    model_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("model_configs.model_id", ondelete="CASCADE"),
        nullable=False,
    )
    r0: Mapped[float] = mapped_column(Float, nullable=False)
    kappa: Mapped[float] = mapped_column(Float, nullable=False)
    theta: Mapped[float] = mapped_column(Float, nullable=False)
    sigma: Mapped[float] = mapped_column(Float, nullable=False)

    # Relationships
    model_config: Mapped["ModelConfig"] = relationship(back_populates="cir_params")


class HullWhiteParams(Base):
    """Hull-White one-factor model parameters."""
    __tablename__ = "hull_white_params"
    __table_args__ = (
        CheckConstraint("kappa > 0", name="chk_hw_kappa"),
        CheckConstraint("sigma > 0", name="chk_hw_sigma"),
        UniqueConstraint("model_id", name="uq_hw_model"),
        {"comment": "Hull-White model parameters"},
    )

    param_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    model_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("model_configs.model_id", ondelete="CASCADE"),
        nullable=False,
    )
    r0: Mapped[float] = mapped_column(Float, nullable=False)
    kappa: Mapped[float] = mapped_column(Float, nullable=False)
    sigma: Mapped[float] = mapped_column(Float, nullable=False)
    convexity_adj: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Relationships
    model_config: Mapped["ModelConfig"] = relationship(back_populates="hull_white_params")


class SABRParams(Base):
    """SABR stochastic volatility model parameters."""
    __tablename__ = "sabr_params"
    __table_args__ = (
        CheckConstraint("forward_rate > 0", name="chk_sabr_forward"),
        CheckConstraint("expiry > 0", name="chk_sabr_expiry"),
        CheckConstraint("alpha > 0", name="chk_sabr_alpha"),
        CheckConstraint("beta BETWEEN 0 AND 1", name="chk_sabr_beta"),
        CheckConstraint("rho BETWEEN -1 AND 1", name="chk_sabr_rho"),
        CheckConstraint("nu > 0", name="chk_sabr_nu"),
        CheckConstraint("calibration_loss >= 0", name="chk_sabr_loss"),
        UniqueConstraint("model_id", name="uq_sabr_model"),
        {"comment": "SABR stochastic volatility parameters"},
    )

    param_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    model_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("model_configs.model_id", ondelete="CASCADE"),
        nullable=False,
    )
    forward_rate: Mapped[float] = mapped_column(Float, nullable=False)
    expiry: Mapped[float] = mapped_column(Float, nullable=False)
    alpha: Mapped[float] = mapped_column(Float, nullable=False)
    beta: Mapped[float] = mapped_column(Float, nullable=False)
    rho: Mapped[float] = mapped_column(Float, nullable=False)
    nu: Mapped[float] = mapped_column(Float, nullable=False)
    calibration_loss: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Relationships
    model_config: Mapped["ModelConfig"] = relationship(back_populates="sabr_params")


class JumpDiffusionParams(Base):
    """Vasicek + Compound Poisson Jump parameters."""
    __tablename__ = "jump_diffusion_params"
    __table_args__ = (
        CheckConstraint("kappa > 0", name="chk_jd_kappa"),
        CheckConstraint("sigma > 0", name="chk_jd_sigma"),
        CheckConstraint("lambda_j >= 0", name="chk_jd_lambda"),
        CheckConstraint("sigma_j > 0", name="chk_jd_sigma_j"),
        UniqueConstraint("model_id", name="uq_jd_model"),
        {"comment": "Jump-diffusion model parameters"},
    )

    param_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    model_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("model_configs.model_id", ondelete="CASCADE"),
        nullable=False,
    )
    r0: Mapped[float] = mapped_column(Float, nullable=False)
    kappa: Mapped[float] = mapped_column(Float, nullable=False)
    theta: Mapped[float] = mapped_column(Float, nullable=False)
    sigma: Mapped[float] = mapped_column(Float, nullable=False)
    lambda_j: Mapped[float] = mapped_column(Float, nullable=False)
    mu_j: Mapped[float] = mapped_column(Float, nullable=False)
    sigma_j: Mapped[float] = mapped_column(Float, nullable=False)

    # Relationships
    model_config: Mapped["ModelConfig"] = relationship(
        back_populates="jump_diffusion_params"
    )