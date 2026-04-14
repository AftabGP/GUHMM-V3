"""Dependency injection for GUHMM API — Sprint 30.

Provides database connection and SRM storage access.
"""

import logging
import os
from pathlib import Path
from typing import Any, Generator

import psycopg2

logger = logging.getLogger(__name__)

# SRM file storage directory
SRM_DIRECTORY = Path(os.environ.get("GUHMM_SRM_DIR", "data/srm"))


def get_db_connection() -> Any:
    """Get PostgreSQL connection from environment.

    Returns None if GUHMM_DB_URL is not set (graceful degradation).
    """
    db_url = os.environ.get("GUHMM_DB_URL")
    if db_url is None:
        return None
    try:
        return psycopg2.connect(db_url)
    except Exception as e:
        logger.warning("Database connection failed: %s", e)
        return None


def get_srm_directory() -> Path:
    """Get SRM file storage directory."""
    SRM_DIRECTORY.mkdir(parents=True, exist_ok=True)
    return SRM_DIRECTORY
