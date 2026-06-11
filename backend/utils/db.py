import os
import socket
from urllib.parse import urlparse
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from backend.utils.logger import logger

DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    "postgresql+asyncpg://postgres:postgres@localhost:5432/review_agent"
)

# Dynamic fallback validation check
def check_db_connectivity(url: str) -> str:
    if "postgresql" in url or "postgres" in url:
        try:
            # Parse database url to check host:port availability
            # Remove protocol prefix for parsing if it contains +asyncpg
            clean_url = url.replace("postgresql+asyncpg://", "http://").replace("postgres+asyncpg://", "http://")
            parsed = urlparse(clean_url)
            host = parsed.hostname or "localhost"
            port = parsed.port or 5432
            
            with socket.create_connection((host, port), timeout=1.5):
                return url
        except Exception:
            if os.getenv("ENV_MODE", "development").lower() == "production":
                logger.critical(f"PRODUCTION DATABASE ERROR: PostgreSQL database target at {host}:{port} is unreachable!")
                raise RuntimeError("PostgreSQL database is unreachable in production mode. Refusing SQLite fallback.")
            fallback_sqlite = "sqlite+aiosqlite:///./review_agent.db"
            logger.warning(
                f"PostgreSQL database target at {host}:{port} is unreachable. "
                f"Falling back to local SQLite database: {fallback_sqlite}"
            )
            return fallback_sqlite
    return url

DATABASE_URL = check_db_connectivity(DATABASE_URL)

# Create asynchronous engine
if "sqlite" in DATABASE_URL:
    engine = create_async_engine(
        DATABASE_URL, 
        echo=False
    )
else:
    engine = create_async_engine(
        DATABASE_URL, 
        echo=False,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20
    )

# Async session maker
AsyncSessionLocal = async_sessionmaker(
    bind=engine, 
    class_=AsyncSession, 
    expire_on_commit=False
)

# Event listeners to monitor and log slow database queries (>100ms)
import time
from sqlalchemy import event

@event.listens_for(engine.sync_engine, "before_cursor_execute")
def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    context._query_start_time = time.perf_counter()

@event.listens_for(engine.sync_engine, "after_cursor_execute")
def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    total_time = time.perf_counter() - getattr(context, "_query_start_time", time.perf_counter())
    if total_time > 0.1:  # 100ms
        logger.warning(f"SLOW DATABASE QUERY: {total_time:.4f}s - Statement: {statement}")

# Base class for declarative models
class Base(DeclarativeBase):
    pass

# Dependency injection for route handlers
async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def run_db_migrations(engine):
    """
    Checks and adds authentication audit columns to the users table dynamically on startup.
    This maintains compatibility with existing SQLite and PostgreSQL database states.
    """
    async with engine.begin() as conn:
        def do_sync_migrations(sync_conn):
            dialect = sync_conn.dialect.name
            if dialect == "sqlite":
                # Get existing columns in the users table
                cursor = sync_conn.exec_driver_sql("PRAGMA table_info(users)")
                columns = [row[1] for row in cursor.fetchall()]
                
                # Check and add columns
                if "token_version" not in columns:
                    sync_conn.exec_driver_sql("ALTER TABLE users ADD COLUMN token_version INTEGER DEFAULT 1 NOT NULL")
                    logger.info("Migrated SQLite: Added token_version column to users table.")
                if "failed_login_attempts" not in columns:
                    sync_conn.exec_driver_sql("ALTER TABLE users ADD COLUMN failed_login_attempts INTEGER DEFAULT 0 NOT NULL")
                    logger.info("Migrated SQLite: Added failed_login_attempts column to users table.")
                if "verification_token_created_at" not in columns:
                    sync_conn.exec_driver_sql("ALTER TABLE users ADD COLUMN verification_token_created_at DATETIME NULL")
                    logger.info("Migrated SQLite: Added verification_token_created_at column to users table.")
                if "reset_token_created_at" not in columns:
                    sync_conn.exec_driver_sql("ALTER TABLE users ADD COLUMN reset_token_created_at DATETIME NULL")
                    logger.info("Migrated SQLite: Added reset_token_created_at column to users table.")
            else:
                # PostgreSQL ALTER TABLE ADD COLUMN IF NOT EXISTS statements
                sync_conn.exec_driver_sql("ALTER TABLE users ADD COLUMN IF NOT EXISTS token_version INTEGER DEFAULT 1 NOT NULL")
                sync_conn.exec_driver_sql("ALTER TABLE users ADD COLUMN IF NOT EXISTS failed_login_attempts INTEGER DEFAULT 0 NOT NULL")
                sync_conn.exec_driver_sql("ALTER TABLE users ADD COLUMN IF NOT EXISTS verification_token_created_at TIMESTAMP WITHOUT TIME ZONE NULL")
                sync_conn.exec_driver_sql("ALTER TABLE users ADD COLUMN IF NOT EXISTS reset_token_created_at TIMESTAMP WITHOUT TIME ZONE NULL")
                logger.info("Migrated PostgreSQL: Ensured auth audit columns exist in users table.")
                
        await conn.run_sync(do_sync_migrations)
