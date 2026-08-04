"""
Connexion base de données (async SQLAlchemy).
Fonctionne avec SQLite en local (dev) et PostgreSQL en production
(changer DATABASE_URL dans .env, ex: postgresql+asyncpg://user:pass@host/db).
"""
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

settings = get_settings()

engine = create_async_engine(settings.DATABASE_URL, echo=settings.DEBUG, future=True)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


class Base(DeclarativeBase):
    """Classe de base pour tous les modèles ORM."""
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency FastAPI : fournit une session DB par requête."""
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    """Crée les tables si elles n'existent pas (dev uniquement — utiliser Alembic en prod)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
