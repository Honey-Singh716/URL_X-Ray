"""Async SQLAlchemy engine, declarative base, and session factory."""

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for ORM models."""


def create_engine_and_sessionmaker(
    database_url: str,
) -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    """Build an async SQLAlchemy engine and session factory for the given URL."""
    engine = create_async_engine(database_url, echo=False, future=True)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    return engine, session_factory


_settings = get_settings()
engine, AsyncSessionLocal = create_engine_and_sessionmaker(_settings.database_url)


async def init_db(target_engine: AsyncEngine | None = None) -> None:
    """Create database tables if they do not yet exist."""
    import app.models.investigation  # noqa: F401  Ensure ORM metadata is registered

    active_engine = target_engine or engine
    async with active_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async SQLAlchemy session for FastAPI dependency injection."""
    async with AsyncSessionLocal() as session:
        yield session
