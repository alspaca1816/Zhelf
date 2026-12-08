"""Application factory: tests never open or modify the development database."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from starlette.exceptions import HTTPException

from .database import Base, ROOT, default_url, make_engine
from .models import Area, INITIAL_AREAS
from .routers import entries, library


def create_app(database_url: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application):
        engine = make_engine(database_url or default_url())
        Base.metadata.create_all(engine)
        application.state.engine = engine
        application.state.session_factory = sessionmaker(engine, expire_on_commit=False)
        with application.state.session_factory.begin() as db:
            existing = set(db.scalars(select(Area.name_key)))
            for name in INITIAL_AREAS:
                if name.casefold() not in existing:
                    db.add(Area(name=name, name_key=name.casefold()))
        yield
        engine.dispose()

    application = FastAPI(
        title="ResearchShelf API", version="1.0.0", lifespan=lifespan, docs_url=None, redoc_url=None,
        description="Offline-first personal research library. Errors use an error object with code, message and details. PUT replaces all editable fields; PATCH changes only supplied fields. Backups are atomic and duplicate identifiers are skipped.",
    )

    @application.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        detail = exc.detail
        code = detail.get("code", "request_error") if isinstance(detail, dict) else "request_error"
        message = detail.get("message", "Request failed") if isinstance(detail, dict) else str(detail)
        return JSONResponse({"error": {"code": code, "message": message, "details": detail if isinstance(detail, dict) else None}}, status_code=exc.status_code, headers=exc.headers)

    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        details = [{"location": list(error["loc"]), "message": error["msg"], "type": error["type"]} for error in exc.errors()]
        return JSONResponse({"error": {"code": "validation_error", "message": "Please correct the invalid fields. No changes were saved.", "details": details}}, status_code=422)

    @application.exception_handler(IntegrityError)
    async def integrity_error(request: Request, exc: IntegrityError):
        return JSONResponse({"error": {"code": "integrity_conflict", "message": "A database constraint prevented this change; reload and check for conflicting identifiers.", "details": None}}, status_code=409)

    @application.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        return response

    application.include_router(entries.router)
    application.include_router(library.router)
    application.mount("/static", StaticFiles(directory=ROOT / "app" / "static"), name="static")

    @application.get("/", include_in_schema=False)
    def home():
        return FileResponse(ROOT / "app" / "static" / "index.html")

    @application.get("/docs", include_in_schema=False)
    def documentation():
        return FileResponse(ROOT / "app" / "static" / "docs.html")

    return application


app = create_app()
