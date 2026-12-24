# src/db/connection.py
"""
Database connection management for QuantAI-Finance-Engine.
Supports both sync and async engines.
"""

import os
from contextlib import contextmanager
from typing import Generator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    create_async_engine,
)
from sqlalchemy.orm import Session, sessionmaker

from .base import Base

# =============================================================================
# CONFIGURATION
# =============================================================================

DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    "postgresql://quantai:quantai_dev_password@localhost:5432/quantai_db"
)
DATABASE_URL_ASYNC: str = os.getenv(
    "DATABASE_URL_ASYNC",
    "postgresql+asyncpg://quantai:quantai_dev_password@localhost:5432/quantai_db"
)

# =============================================================================
# SYNC ENGINE (for scripts, CLI, background workers)
# =============================================================================

sync_engine: Engine = create_engine(
    DATABASE_URL,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=os.getenv("DB_ECHO", "false").lower() == "true",
)

SyncSessionLocal = sessionmaker(
    bind=sync_engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)

# =============================================================================
# ASYNC ENGINE (for FastAPI)
# =============================================================================

async_engine: AsyncEngine = create_async_engine(
    DATABASE_URL_ASYNC,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=os.getenv("DB_ECHO", "false").lower() == "true",
)

AsyncSessionLocal = sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)

# =============================================================================
# DEPENDENCY INJECTION (for FastAPI)
# =============================================================================

async def get_async_session() -> Generator[AsyncSession, None, None]:
    """FastAPI dependency for async database sessions."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


@contextmanager
def get_sync_session() -> Generator[Session, None, None]:
    """Context manager for sync database sessions."""
    session = SyncSessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# =============================================================================
# SCHEMA MANAGEMENT
# =============================================================================

async def create_all_tables() -> None:
    """Create all tables (for development/testing only)."""
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def drop_all_tables() -> None:
    """Drop all tables (for development/testing only)."""
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


# =============================================================================
# CONNECTION POOL MONITORING (optional)
# =============================================================================

@event.listens_for(sync_engine, "checkout")
def _on_checkout(dbapi_conn, connection_record, connection_proxy):
    """Monitor connection pool checkouts."""
    pass  # Add Prometheus metrics here if needed