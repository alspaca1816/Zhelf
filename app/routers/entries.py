from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session

from ..models import Entry
from ..schemas import EntryCreate, EntryOut, EntryPage, EntryPatch, ReadingStatus, SourceType
from ..services import create_entry, get_entry, update_entry

router = APIRouter(prefix="/api/entries", tags=["Research entries"])


def database(request: Request):
    with request.app.state.session_factory() as session:
        yield session


DB = Annotated[Session, Depends(database)]
SortField = Literal["title", "publication_year", "priority", "created_at", "updated_at", "reading_status", "source_type"]


@router.get("", response_model=EntryPage, summary="Search, intersect filters, sort and paginate entries")
def list_entries(
    db: DB,
    q: Annotated[str | None, Query(max_length=300)] = None,
    area_id: Annotated[int | None, Query(gt=0)] = None,
    reading_status: ReadingStatus | None = None,
    source_type: SourceType | None = None,
    year_from: Annotated[int | None, Query(ge=1600, le=2100)] = None,
    year_to: Annotated[int | None, Query(ge=1600, le=2100)] = None,
    sort: SortField = "updated_at",
    order: Literal["asc", "desc"] = "desc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 12,
):
    if year_from is not None and year_to is not None and year_from > year_to:
        raise HTTPException(422, "year_from must not exceed year_to")
    statement = select(Entry)
    if q and q.strip():
        escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        statement = statement.where(or_(*[column.ilike(pattern, escape="\\") for column in (Entry.title, cast(Entry.authors, String), Entry.abstract, Entry.notes)]))
    if area_id is not None:
        statement = statement.where(Entry.areas.any(id=area_id))
    if reading_status is not None:
        statement = statement.where(Entry.reading_status == reading_status)
    if source_type is not None:
        statement = statement.where(Entry.source_type == source_type)
    if year_from is not None:
        statement = statement.where(Entry.publication_year >= year_from)
    if year_to is not None:
        statement = statement.where(Entry.publication_year <= year_to)
    total = db.scalar(select(func.count()).select_from(statement.subquery()))
    column = getattr(Entry, sort)  # sort is validated against the explicit Literal allowlist
    if sort == "title":
        column = func.lower(column)
    ordering = column.asc().nulls_last() if order == "asc" else column.desc().nulls_last()
    items = db.scalars(statement.order_by(ordering, Entry.id.asc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": items, "total": total, "page": page, "page_size": page_size, "pages": (total + page_size - 1) // page_size}


@router.get("/{entry_id}", response_model=EntryOut)
def read_entry(entry_id: UUID, db: DB):
    return get_entry(db, str(entry_id))


@router.post("", status_code=201, response_model=EntryOut)
def add_entry(data: EntryCreate, db: DB, response: Response):
    entry = create_entry(db, data)
    db.commit()
    response.headers["Location"] = f"/api/entries/{entry.id}"
    return entry


@router.put("/{entry_id}", response_model=EntryOut, summary="Replace all editable entry fields")
def replace_entry(entry_id: UUID, data: EntryCreate, db: DB):
    entry = update_entry(db, get_entry(db, str(entry_id)), data, partial=False)
    db.commit()
    return entry


@router.patch("/{entry_id}", response_model=EntryOut, summary="Update only supplied fields")
def patch_entry(entry_id: UUID, data: EntryPatch, db: DB):
    entry = update_entry(db, get_entry(db, str(entry_id)), data, partial=True)
    db.commit()
    return entry


@router.delete("/{entry_id}", status_code=204)
def delete_entry(entry_id: UUID, db: DB):
    db.delete(get_entry(db, str(entry_id)))
    db.commit()
    return Response(status_code=204)
