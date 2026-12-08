"""Public API contracts and complete pre-write backup validation."""
from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .normalization import normalize_doi, normalize_url

SourceType = Literal["journal_article", "conference_paper", "preprint", "book", "book_chapter", "thesis", "dataset", "technical_report", "webpage", "other"]
ReadingStatus = Literal["unread", "reading", "read", "archived"]
Year = Annotated[int, Field(strict=True, ge=1600, le=2100)]
Priority = Annotated[int, Field(strict=True, ge=1, le=5)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class EntryFields(StrictModel):
    title: str = Field(min_length=1, max_length=300)
    authors: list[str] = Field(default_factory=list, max_length=200)
    publication_year: Year | None = None
    doi: str | None = Field(default=None, max_length=2048)
    url: str | None = Field(default=None, max_length=8192)
    source_type: SourceType = "journal_article"
    areas: list[Annotated[int, Field(strict=True, gt=0)]] = Field(default_factory=list, max_length=200)
    abstract: str | None = Field(default=None, max_length=100000)
    notes: str | None = Field(default=None, max_length=100000)
    reading_status: ReadingStatus = "unread"
    priority: Priority = 3

    @field_validator("doi")
    @classmethod
    def canonical_doi(cls, value):
        return normalize_doi(value)

    @field_validator("url")
    @classmethod
    def canonical_url(cls, value):
        return normalize_url(value)

    @field_validator("authors")
    @classmethod
    def validate_authors(cls, value):
        cleaned = [author.strip() for author in value]
        if any(not author or len(author) > 300 for author in cleaned):
            raise ValueError("Each author must have 1–300 characters")
        return cleaned

    @field_validator("areas")
    @classmethod
    def unique_areas(cls, value):
        if len(set(value)) != len(value):
            raise ValueError("Research area IDs must be unique")
        return value


class EntryCreate(EntryFields):
    pass


class EntryPatch(EntryFields):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    authors: list[str] | None = Field(default=None, max_length=200)
    source_type: SourceType | None = None
    areas: list[Annotated[int, Field(strict=True, gt=0)]] | None = Field(default=None, max_length=200)
    reading_status: ReadingStatus | None = None
    priority: Priority | None = None

    @model_validator(mode="before")
    @classmethod
    def forbid_required_nulls(cls, value):
        if isinstance(value, dict):
            for key in ("title", "authors", "source_type", "areas", "reading_status", "priority"):
                if key in value and value[key] is None:
                    raise ValueError(f"{key} cannot be null")
        return value


class AreaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class EntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    authors: list[str]
    publication_year: int | None
    doi: str | None
    url: str | None
    source_type: SourceType
    areas: list[AreaOut]
    abstract: str | None
    notes: str | None
    reading_status: ReadingStatus
    priority: int
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at")
    @classmethod
    def utc_timestamps(cls, value):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class EntryPage(BaseModel):
    items: list[EntryOut]
    total: int
    page: int
    page_size: int
    pages: int


class BackupArea(StrictModel):
    id: Annotated[int, Field(strict=True, gt=0)]
    name: str = Field(min_length=1, max_length=120)


class BackupEntry(EntryFields):
    id: UUID
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at")
    @classmethod
    def aware_timestamps(cls, value):
        if value.tzinfo is None:
            raise ValueError("Backup timestamps must include a UTC offset")
        return value.astimezone(timezone.utc)


class Backup(StrictModel):
    schema_version: Literal[1]
    exported_at: datetime
    areas: list[BackupArea] = Field(max_length=10000)
    entries: list[BackupEntry] = Field(max_length=100000)

    @model_validator(mode="after")
    def check_references(self):
        ids = [area.id for area in self.areas]
        keys = [area.name.casefold() for area in self.areas]
        if len(set(ids)) != len(ids) or len(set(keys)) != len(keys):
            raise ValueError("Backup area IDs and case-insensitive names must be unique")
        entry_ids = [entry.id for entry in self.entries]
        if len(set(entry_ids)) != len(entry_ids):
            raise ValueError("Backup entry IDs must be unique")
        known = set(ids)
        for entry in self.entries:
            if not set(entry.areas).issubset(known):
                raise ValueError(f"Entry {entry.id} references an undefined research area")
        if self.exported_at.tzinfo is None:
            raise ValueError("Export timestamp must include a UTC offset")
        return self
