"""Shared entry business rules used by both CRUD and backup import."""
from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .models import Area, Entry, utcnow
from .schemas import EntryCreate, EntryPatch


class DuplicateEntry(HTTPException):
    def __init__(self, conflicts):
        super().__init__(409, {"code": "duplicate_entry", "message": "DOI or URL already belongs to an existing entry.", "conflicts": conflicts})


def get_entry(db: Session, entry_id: str) -> Entry:
    entry = db.get(Entry, entry_id)
    if entry is None:
        raise HTTPException(404, "Research entry not found")
    return entry


def check_duplicates(db: Session, doi: str | None, url: str | None, exclude: str | None = None):
    conditions = []
    if doi:
        conditions.append(Entry.doi == doi)
    if url:
        conditions.append(Entry.url == url)
    if not conditions:
        return
    statement = select(Entry).where(or_(*conditions))
    if exclude:
        statement = statement.where(Entry.id != exclude)
    matches = db.scalars(statement.order_by(Entry.id)).all()
    if matches:
        raise DuplicateEntry([
            {"id": entry.id, "title": entry.title, "matched_fields": [field for field, value in (("doi", doi), ("url", url)) if value and getattr(entry, field) == value]}
            for entry in matches
        ])


def resolve_areas(db: Session, ids: list[int]) -> list[Area]:
    if not ids:
        return []
    areas = db.scalars(select(Area).where(Area.id.in_(ids)).order_by(Area.name)).all()
    missing = sorted(set(ids) - {area.id for area in areas})
    if missing:
        raise HTTPException(422, {"code": "invalid_areas", "message": "Unknown research area IDs", "ids": missing})
    return list(areas)


def create_entry(db: Session, data: EntryCreate, *, entry_id=None, created_at=None, updated_at=None) -> Entry:
    values = data.model_dump(exclude={"areas"})
    check_duplicates(db, values["doi"], values["url"])
    areas = resolve_areas(db, data.areas)
    if entry_id and db.get(Entry, entry_id):
        existing = db.get(Entry, entry_id)
        raise DuplicateEntry([{"id": existing.id, "title": existing.title, "matched_fields": ["id"]}])
    entry = Entry(**values, areas=areas)
    if entry_id:
        entry.id = entry_id
    if created_at:
        entry.created_at = created_at
    if updated_at:
        entry.updated_at = updated_at
    db.add(entry)
    db.flush()
    return entry


def update_entry(db: Session, entry: Entry, data: EntryCreate | EntryPatch, *, partial: bool) -> Entry:
    values = data.model_dump(exclude_unset=partial)
    check_duplicates(db, values.get("doi", entry.doi), values.get("url", entry.url), exclude=entry.id)
    if "areas" in values:
        entry.areas = resolve_areas(db, values.pop("areas"))
    for field, value in values.items():
        setattr(entry, field, value)
    entry.updated_at = utcnow()
    db.flush()
    return entry
