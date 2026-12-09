# AGENTS.md — ResearchShelf Agent Operating Rules

## 1. Mission & Non-Negotiable Invariants
ResearchShelf is a local-first research-reference manager built with Python, FastAPI, SQLAlchemy, SQLite, Pydantic, and vanilla HTML/CSS/JavaScript. Every change must preserve six invariants:

1. **Offline-First Execution**: Zero external network calls, external CDNs, fonts, or telemetry across backend routes, static assets, and `/docs`.
2. **Database-Enforced Integrity**: Preserve SQLite `PRAGMA foreign_keys = ON`, `15000` ms busy timeout, `CHECK` constraints (`title` trimmed length `1..300`, `year` `1600..2100`, `priority` `1..5`, controlled `status` and `source`), cascading association foreign keys, and `UNIQUE` indexes on canonical `doi` and `url`.
3. **Pure Canonicalization**: `app/normalization.py` must remain deterministic and side-effect-free (no I/O, database sessions, or network resolution).
4. **Atomic Whole-File Import**: Backup imports (`POST /api/library/import`) must validate `schema_version` and every record completely before any database write, execute inside a single transaction, and roll back cleanly on failure.
5. **XSS-Safe DOM Rendering**: Construct dynamic DOM nodes in `app/static/app.js` and `app/static/docs.js` via `textContent` and safe DOM APIs only. Never pass untrusted data to `innerHTML`.
6. **Uniform JSON Error Envelope**: All API errors must return `{"error": {"code": str, "message": str, "details": Any}}`.

## 2. Module Responsibilities & Structural Boundaries
Keep existing layer responsibilities intact:

- `app/database.py`: SQLAlchemy engine creation, SQLite connection pragmas, and `RESEARCHSHELF_DATABASE_URL` resolution (default: `data/researchshelf.db`).
- `app/models.py`: ORM models (`Entry`, `Area`, `entry_areas`), `CHECK` constraints, and indexes.
- `app/schemas.py`: Pydantic request/response contracts, UTC timestamp restoration, and pre-write backup validation.
- `app/normalization.py`: Pure DOI and URL canonicalization.
- `app/services.py`: Shared business rules (canonical duplicate detection, case-folded `name_key` area resolution, entry create/update logic) reused by CRUD and import paths.
- `app/routers/entries.py`: Entry CRUD, intersecting database filters, allowlisted sorting, and 3-query bounded pagination.
- `app/routers/library.py`: Area listing, aggregate statistics, JSON export, and atomic import.
- `app/main.py`: FastAPI app factory, lifespan startup/idempotent 8-area seeding, exception handlers, security headers (`CSP`, `X-Content-Type-Options`, `Referrer-Policy`), and static asset mounting.
- `app/static/`: Server-served HTML (`index.html`, `docs.html`), minified CSS (`styles.css`), and vanilla JS (`app.js`, `docs.js`).

Structural guardrails:
- Add `app/backup.py` **only** when executing the approved Phase 2 backup CLI Task Card.
- Place Phase 2 area-management endpoints in `app/routers/library.py` and keep area resolution/merge logic in `app/services.py`.
- Keep `app/static/app.js` as a single file until it approaches ~500 lines (currently 173 lines).
- Keep filter construction inside `app/routers/entries.py` until the filtering surface genuinely expands.
- Never introduce frontend frameworks, JS bundlers, Docker, authentication, multi-user hosting, cloud sync, or background network services.

## 3. Escalation Gates (Owner Approval Required)
Stop and obtain explicit owner authorization before:
1. Adding, upgrading, or removing packages in `requirements-lock.txt` or `pyproject.toml`.
2. Altering SQLite tables, columns, `CHECK` constraints, indexes, or backup `schema_version`.
3. Adding any network-capable functionality.
4. Executing work outside an owner-approved Task Card (`CP-Auth`).

## 4. Required Verification Commands
Run all verification commands from the **repository root** using the locked environment:

```bash
pip check
pytest -q
node --check app/static/app.js
node --check app/static/docs.js