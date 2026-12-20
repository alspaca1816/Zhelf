from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import func, select

from ..models import Area, Entry, SOURCE_TYPES, STATUSES, entry_areas, utcnow
from ..schemas import AreaOut, Backup, EntryCreate, EntryOut
from ..services import DuplicateEntry, create_entry
from .entries import DB

router = APIRouter(prefix="/api", tags=["Library and backup"])

MAX_IMPORT_BODY_BYTES = 26_214_400


@router.get("/areas", response_model=list[AreaOut])
def list_areas(db: DB):
    return db.scalars(select(Area).order_by(Area.name)).all()


@router.get("/stats", summary="Statistics from the entire library, independent of list filters")
def stats(db: DB):
    total, average, unidentified = db.execute(select(
        func.count(Entry.id), func.avg(Entry.priority),
        func.count(Entry.id).filter(Entry.doi.is_(None), Entry.url.is_(None)),
    )).one()
    statuses = dict(db.execute(select(Entry.reading_status, func.count()).group_by(Entry.reading_status)).all())
    sources = dict(db.execute(select(Entry.source_type, func.count()).group_by(Entry.source_type)).all())
    areas = db.execute(select(Area.id, Area.name, func.count(entry_areas.c.entry_id)).outerjoin(entry_areas).group_by(Area.id).order_by(Area.name)).all()
    return {
        "total_entries": total,
        "by_reading_status": {key: statuses.get(key, 0) for key in STATUSES},
        "by_source_type": {key: sources.get(key, 0) for key in SOURCE_TYPES},
        "by_area": [{"id": area_id, "name": name, "count": count} for area_id, name, count in areas],
        "average_priority": round(average, 2) if average is not None else None,
        "without_doi_or_url": unidentified,
    }


@router.get("/export", response_model=Backup, summary="Download a complete version 1 JSON backup")
def export_library(db: DB):
    entries = db.scalars(select(Entry).order_by(Entry.created_at, Entry.id)).all()
    payload = {
        "schema_version": 1,
        "exported_at": utcnow().isoformat(),
        "areas": [{"id": area.id, "name": area.name} for area in db.scalars(select(Area).order_by(Area.id))],
        "entries": [dict(EntryOut.model_validate(entry).model_dump(mode="json"), areas=[area.id for area in entry.areas]) for entry in entries],
    }
    return JSONResponse(payload, headers={"Content-Disposition": 'attachment; filename="researchshelf-backup.json"'})


@router.post("/import", max_body_size=MAX_IMPORT_BODY_BYTES, summary="Atomically import a validated backup; skip duplicates without overwriting")
def import_library(backup: Backup, db: DB):
    # FastAPI has validated every entry and association before this function runs.
    try:
        area_by_key = {area.name_key: area for area in db.scalars(select(Area))}
        area_map = {}
        for source in backup.areas:
            key = source.name.casefold()
            area = area_by_key.get(key)
            if area is None:
                area = Area(name=source.name, name_key=key)
                db.add(area)
                db.flush()
                area_by_key[key] = area
            area_map[source.id] = area.id
        imported, skipped = [], []
        for record in backup.entries:
            values = record.model_dump(exclude={"id", "created_at", "updated_at"})
            values["areas"] = [area_map[area_id] for area_id in record.areas]
            try:
                entry = create_entry(db, EntryCreate(**values), entry_id=str(record.id), created_at=record.created_at, updated_at=record.updated_at)
                imported.append({"id": entry.id, "title": entry.title})
            except DuplicateEntry as exc:
                skipped.append({"id": str(record.id), "title": record.title, "conflicts": exc.detail["conflicts"]})
        db.commit()
        return {"imported": len(imported), "skipped": len(skipped), "rejected": 0, "imported_entries": imported, "skipped_entries": skipped, "rejected_entries": []}
    except Exception:
        db.rollback()
        raise
