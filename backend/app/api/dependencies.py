from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.models.database import get_db_session


def get_app_settings() -> Settings:
    """FastAPI dependency returning application settings."""
    return get_settings()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session."""
    async for session in get_db_session():
        yield session
