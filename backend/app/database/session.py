import logging
import os
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base
from backend.app.config.settings import settings

logger = logging.getLogger(__name__)

# Ensure local directory exists for SQLite database files
if settings.DATABASE_URL.startswith("sqlite:///"):
    relative_path = settings.DATABASE_URL.replace("sqlite:///", "", 1)
    dir_name = os.path.dirname(relative_path)
    if dir_name:
        os.makedirs(dir_name, exist_ok=True)

async_db_url = settings.async_database_url
is_sqlite = async_db_url.startswith("sqlite")

engine_kwargs: dict = {
    "pool_pre_ping": not is_sqlite,
}
if is_sqlite:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs["pool_size"] = 5
    engine_kwargs["max_overflow"] = 10

engine = create_async_engine(async_db_url, **engine_kwargs)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

Base = declarative_base()

# Additive column migrations to upgrade existing SQLite/PostgreSQL tables without losing records.
EVALUATION_NEW_COLUMNS: list[tuple[str, str, str]] = [
    ("user_id", "VARCHAR(50)", ""),
    ("practice_mode", "VARCHAR(40)", "DEFAULT 'free_speech'"),
    ("prompt_category", "VARCHAR(60)", ""),
    ("prompt_text", "TEXT", ""),
    ("topic", "VARCHAR(255)", ""),
    ("target_duration_seconds", "INTEGER", ""),
    ("audio_retained", "BOOLEAN", "DEFAULT 1" if is_sqlite else "DEFAULT TRUE"),
    ("pause_count", "INTEGER", "DEFAULT 0"),
    ("delivery_score", "INTEGER", "DEFAULT 0"),
    ("grammar_score", "INTEGER", "DEFAULT 0"),
    ("pronunciation_score", "INTEGER", ""),
    ("content_score", "INTEGER", ""),
    ("metrics_json", "TEXT", "DEFAULT '{}'"),
    ("acoustic_json", "TEXT", "DEFAULT '{}'"),
    ("coaching_json", "TEXT", "DEFAULT '{}'"),
    ("content_feedback_json", "TEXT", "DEFAULT '{}'"),
    ("weaknesses_json", "TEXT", "DEFAULT '[]'"),
    ("ai_source", "VARCHAR(40)", "DEFAULT 'fallback'"),
]


def _run_additive_migrations(sync_conn) -> None:
    inspector = inspect(sync_conn)
    table_names = set(inspector.get_table_names())
    if "evaluations" in table_names:
        existing = {col["name"] for col in inspector.get_columns("evaluations")}
        for col_name, col_type, col_default in EVALUATION_NEW_COLUMNS:
            if col_name not in existing:
                default_sql = f" {col_default}" if col_default else ""
                stmt = f"ALTER TABLE evaluations ADD COLUMN {col_name} {col_type}{default_sql}"
                logger.info("Applying schema migration: %s", stmt)
                sync_conn.execute(text(stmt))

    # Safe owner column migrations for multi-user isolation (leaves legacy rows NULL/isolated)
    for tbl in ("user_settings", "practice_goals", "daily_completions"):
        if tbl in table_names:
            existing_cols = {col["name"] for col in inspector.get_columns(tbl)}
            if "user_id" not in existing_cols:
                stmt = f"ALTER TABLE {tbl} ADD COLUMN user_id VARCHAR(50)"
                logger.info("Applying schema migration: %s", stmt)
                sync_conn.execute(text(stmt))


async def get_db():
    from fastapi import HTTPException
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except HTTPException:
            await session.rollback()
            raise
        except Exception as exc:
            await session.rollback()
            logger.error("Database transaction rolled back due to error: %s", exc)
            raise
        finally:
            await session.close()


async def init_db() -> None:
    # Ensure all ORM models are registered on Base.metadata before create_all
    import backend.app.models.evaluation  # noqa: F401

    logger.info("Initializing database tables and additive migrations (%s)", "SQLite" if is_sqlite else "PostgreSQL")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_run_additive_migrations)
