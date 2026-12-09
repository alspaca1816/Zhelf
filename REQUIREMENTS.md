# REQUIREMENTS.md — ResearchShelf Stable Requirements Inventory

This document specifies ResearchShelf's durable behavioral invariants, API contracts, and governance requirements using stable IDs (`RS-xxx`). Verifiable task-level checks live in individual Task Cards.

## 1. Core Application Invariants (Verified Baseline)

| ID | Requirement | Specification | Source |
| :--- | :--- | :--- | :--- |
| **RS-001** | **Local-First Offline Operation** | Run locally against SQLite (`data/researchshelf.db` or `RESEARCHSHELF_DATABASE_URL`) with zero outbound network requests or external asset dependencies across UI, API, and `/docs`. | `README.md`, `app/database.py`, `app/static/` |
| **RS-002** | **Database-Enforced Integrity** | Enforce `PRAGMA foreign_keys = ON`, `15000` ms `busy_timeout`, `CHECK` constraints (`length(trim(title)) BETWEEN 1 AND 300`, `year BETWEEN 1600 AND 2100`, `priority BETWEEN 1 AND 5`, controlled `status`/`source`), cascade FKs, and `UNIQUE` canonical `doi`/`url` indexes. | `app/database.py`, `app/models.py` |
| **RS-003** | **Deterministic Pure Canonicalization** | Normalize DOI and URL inputs purely in `app/normalization.py` without network calls; coerce blank optional identifiers to `None`. | `app/normalization.py`, `app/schemas.py` |
| **RS-004** | **Canonical Duplicate Protection** | Reject duplicate canonical `doi` or `url` on `POST /api/entries` and `PATCH /api/entries/{id}` (excluding self on update) with HTTP `409` and conflict details (`id`, `title`, `matched_fields`); skip duplicates with per-record reasons on import. | `app/services.py`, `app/routers/entries.py` |
| **RS-005** | **Atomic Pre-Write Import** | Validate `schema_version == 1` and all area/entry payloads in `POST /api/library/import` before writing any row; resolve areas by case-folded `name_key`; commit once on success or roll back completely on error. | `app/schemas.py`, `app/routers/library.py` |
| **RS-006** | **Bounded Query Execution** | Execute `GET /api/entries` search, intersecting filters, allowlisted sorting, and pagination in at most 3 SQL queries per page (`COUNT`, page fetch, `selectin` area load). | `app/routers/entries.py` |
| **RS-007** | **XSS-Safe UI & Security Headers** | Render dynamic content exclusively via `textContent` DOM APIs; emit `Content-Security-Policy` (`default-src 'self'`, `frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, and `Referrer-Policy` on HTTP responses. | `app/main.py`, `app/static/app.js` |
| **RS-008** | **Uniform JSON Error Envelope** | Return `{"error": {"code": str, "message": str, "details": Any}}` for all `4xx` and `5xx` API errors without leaking plain-text tracebacks (`500` handler scheduled in Phase 1). | `app/main.py` |

## 2. Reproducibility & Governance Requirements (Phase 0)

| ID | Requirement | Specification | Task Mapping |
| :--- | :--- | :--- | :--- |
| **RS-009** | **Repository-Root Cross-Platform Setup** | Document setup, test, server startup, and JS check commands in `README.md` and `BENCHMARK_REPORT.md` relative to the cloned repository root, leading with cross-platform commands and placing Windows PowerShell syntax in a secondary note. | `TC-0-1` |
| **RS-010** | **Automated CI Verification Gate** | Run a GitHub Actions workflow on `push` to `main` and `pull_request` that installs `requirements-lock.txt` and executes `pip check`, `pytest -q`, `node --check app/static/app.js`, and `node --check app/static/docs.js`. | `TC-0-2` |
| **RS-011** | **MIT License & Package Metadata** | Include a root `LICENSE` file (`MIT`, `Copyright (c) 2026 Santiago Sánchez Pereira`) and declare `license = "MIT"`, `license-files = ["LICENSE"]` (PEP 639), and `"License :: OSI Approved :: MIT License"` in `pyproject.toml`. | `TC-0-3` |
| **RS-012** | **Reproducible Benchmark Evidence** | Keep `artifacts/` and `data/` gitignored, regenerate verification logs via CI artifacts, and maintain a committed, sanitized verification summary in `BENCHMARK_REPORT.md` with zero broken local paths. | `TC-0-4` |

## 3. Hardening & Core Workflow Requirements (Phases 1–2)

| ID | Requirement | Specification | Phase Mapping |
| :--- | :--- | :--- | :--- |
| **RS-013** | **Automated Frontend Regression Suite** | Cover core UI workflows (entry creation, duplicate conflict feedback, search/filter, delete confirmation, JSON import/export, `/docs` render) via repeatable browser tests in `tests/`. | Phase 1 |
| **RS-014** | **Bounded Import Resource Policy** | Enforce a documented payload/entry bound or two-pass streaming validation that prevents unbounded memory/CPU consumption while preserving `RS-005` atomic validation. | Phase 1 |
| **RS-015** | **Standalone CLI Backup & Snapshot** | Provide `python -m app.backup` to write timestamped JSON backups and consistent SQLite snapshots without a running server, verified to round-trip through `POST /api/library/import`. | Phase 2 |
| **RS-016** | **Controlled Area Lifecycle Management** | Support adding, renaming, and merging areas (preserving case-folded `name_key` uniqueness) and allow area deletion only when zero entries reference the area. | Phase 2 |