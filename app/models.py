"""Persistent entities and database-level integrity constraints."""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import JSON, CheckConstraint, Column, DateTime, ForeignKey, Integer, String, Table, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

SOURCE_TYPES = (
    "journal_article", "conference_paper", "preprint", "book", "book_chapter",
    "thesis", "dataset", "technical_report", "webpage", "other",
)
STATUSES = ("unread", "reading", "read", "archived")
INITIAL_AREAS = (
    "Computer Science", "Physics and Astronomy", "Mathematics and Statistics",
    "Medicine and Clinical Research", "Biology and Ecology", "Linguistics and Humanities",
    "Social Sciences", "Energy and Climate",
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


entry_areas = Table(
    "entry_areas", Base.metadata,
    Column("entry_id", ForeignKey("entries.id", ondelete="CASCADE"), primary_key=True),
    Column("area_id", ForeignKey("areas.id", ondelete="CASCADE"), primary_key=True, index=True),
)


class Area(Base):
    __tablename__ = "areas"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    name_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    entries: Mapped[list["Entry"]] = relationship(secondary=entry_areas, back_populates="areas")


class Entry(Base):
    __tablename__ = "entries"
    __table_args__ = (
        CheckConstraint("length(trim(title)) BETWEEN 1 AND 300", name="title_length"),
        CheckConstraint("publication_year IS NULL OR publication_year BETWEEN 1600 AND 2100", name="year_range"),
        CheckConstraint("priority BETWEEN 1 AND 5", name="priority_range"),
        CheckConstraint("reading_status IN ('unread','reading','read','archived')", name="valid_status"),
        CheckConstraint("source_type IN ('journal_article','conference_paper','preprint','book','book_chapter','thesis','dataset','technical_report','webpage','other')", name="valid_source"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    title: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    authors: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    publication_year: Mapped[int | None] = mapped_column(Integer, index=True)
    doi: Mapped[str | None] = mapped_column(Text, unique=True)
    url: Mapped[str | None] = mapped_column(Text, unique=True)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    abstract: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    reading_status: Mapped[str] = mapped_column(String(12), nullable=False, index=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    areas: Mapped[list[Area]] = relationship(secondary=entry_areas, back_populates="entries", lazy="selectin", order_by="Area.name")
