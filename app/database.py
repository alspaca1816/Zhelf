"""SQLite setup and request-scoped sessions."""
import json
import os
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA = ROOT / "data"


class Base(DeclarativeBase):
    pass


def make_engine(url: str):
    engine = create_engine(
        url,
        connect_args={"check_same_thread": False, "timeout": 15} if url.startswith("sqlite") else {},
        json_serializer=lambda value: json.dumps(value, ensure_ascii=False),
    )
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def configure_sqlite(connection, _):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=15000")
            cursor.close()
    return engine


def default_url() -> str:
    configured = os.environ.get("RESEARCHSHELF_DATABASE_URL")
    if configured:
        return configured
    DEFAULT_DATA.mkdir(exist_ok=True)
    return f"sqlite:///{(DEFAULT_DATA / 'researchshelf.db').as_posix()}"

