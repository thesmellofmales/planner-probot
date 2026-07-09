"""Database session management."""
import os
import logging
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy import create_engine, text

from db.models import Base

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://planner:planner@localhost:5432/planner")

_engine = None
_SessionLocal = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=5)
    return _engine


def get_session():
    global _SessionLocal, _engine
    if _engine is None:
        try:
            _engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=5)
        except Exception as e:
            logger.warning(f"DB engine creation failed: {e}")
            return None
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=_engine)
    try:
        s = _SessionLocal()
        s.execute(text("SELECT 1"))
        return s
    except Exception as e:
        logger.warning(f"DB connection failed: {e}")
        try:
            s.close()
        except Exception:
            pass
        return None


def init_db():
    engine = get_engine()
    Base.metadata.create_all(engine)
    logger.info("Database tables created/verified")


def close_db():
    global _engine
    if _engine:
        _engine.dispose()
        _engine = None
