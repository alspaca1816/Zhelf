# ResearchShelf

An offline-first personal research library with a complete local interface: organize literature across disciplines, track reading, keep notes, search combined filters, and export/import versioned backups. No account, API keys, external research service, Docker, hosted assets, or frontend build.

## Install and run

Requires **Python 3.11+** and Node.js (for the JavaScript syntax checks). Clone the repository and run every command below from the cloned repository root (`Zhelf`).

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-lock.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. Stop with Ctrl+C. Skip virtual-environment creation if `.venv` already exists. `requirements-lock.txt` pins the exact evaluated dependency versions; install it for reproducible environments. Initial installation requires internet access; running the application does not.

> **Windows PowerShell note:** venv activation instead uses `.venv\Scripts\Activate.ps1`, or invoke tools without activation, e.g. `.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.

## Test

```bash
pip check
pytest -q
node --check app/static/app.js
node --check app/static/docs.js
```

Node is optional, only for syntax verification, not needed to run the app. Tests use independent temporary SQLite databases; they never touch development data. Includes failed-import rollback, restart persistence, and a 1,000-entry pagination test checking exactly three SQL statements for one bounded page.

## Architecture and storage

```text
app/main.py             Application factory, lifecycle, error handling, security headers
app/database.py         Engine setup, SQLite foreign keys, base metadata
app/models.py           Entry, Area, many-to-many association, constraints and indexes
app/schemas.py          Pydantic API contracts and complete-backup validation
app/normalization.py    Shared pure DOI and URL normalization
app/services.py         Shared creation, updates, conflicts and area resolution
app/routers/entries.py  CRUD, intersecting database filters, sorting, pagination
app/routers/library.py  Areas, aggregate statistics, atomic backup operations
app/static/             Local HTML/CSS/vanilla JavaScript and offline API reference
tests/                  Isolated Pytest/FastAPI tests
```

Synchronous SQLAlchemy matches SQLite's single-user workload, keeps transactions explicit, and avoids unnecessary async infrastructure. Select-in eager loading prevents N+1 area queries. Httpx is a test-only dependency used by FastAPI TestClient; other direct dependencies implement the specified stack.

Database initialization occurs on startup, not module import. Default file: **`data/researchshelf.db`**. Restarting preserves data and seeds the eight requested areas idempotently. Optional process-local override: `$env:RESEARCHSHELF_DATABASE_URL = 'sqlite:///data/alternate.db'` (parent must exist). No override is needed normally.

### Data model

- **Entry:** UUID; trimmed required title 1–300 chars; JSON author list; optional year 1600–2100; independently unique canonical DOI and URL; controlled source type; abstract; notes; controlled reading status; priority 1–5; UTC creation/update timestamps.
- **Area:** integer ID, display name and unique case-folded name key. New areas can be added through imports without changing code; existing names merge case-insensitively.
- **entry_areas:** composite primary key, enforced foreign keys and cascading association deletion. Deleting entries never deletes areas.
- Database checks enforce title/year/priority/status/source invariants. Indexes cover DOI, URL, title, year, status, source, priority, timestamps and reverse associations.

## Interface

Add research, list authors one per line, choose multiple areas, set priority (5 highest) and status, and edit notes. Click a title for full details and safe external links. Editing sends all editable fields through PUT. Delete uses a separate confirmation with the safe choice focused initially.

Search submits on Enter/Search. Other filters update immediately, preserving each other; they use intersection semantics. Clear all filters resets search, filters, sorting and page size. Area-distribution buttons apply the area while retaining other filters. Overview statistics represent the entire library, not the filtered page.

Export downloads JSON. Import a selected backup through Backup & restore; summaries identify skipped duplicate records and show validation errors. Invalid backups do not partly change the library.

## API documentation

- **http://127.0.0.1:8000/docs** — entirely local reference generated from the live FastAPI OpenAPI schema, including parameters, responses and full contracts. No CDN. This is a reference, not a Swagger request playground.
- **http://127.0.0.1:8000/openapi.json** — generated OpenAPI for use in compatible clients.

| Methods | Endpoint | Purpose |
|---|---|---|
| GET, POST | `/api/entries` | List/create (201) |
| GET, PUT, PATCH, DELETE | `/api/entries/{uuid}` | Read/replace/partial update/delete (204) |
| GET | `/api/areas` | Available areas |
| GET | `/api/stats` | Whole-library statistics |
| GET | `/api/export` | Download full JSON backup |
| POST | `/api/import` | Atomic import with duplicate skipping |

### Listing and update contracts

Parameters: `q` (max 300 chars); `area_id` (>0); `reading_status`; `source_type`; `year_from` / `year_to` (1600–2100 inclusive, lower ≤ upper); `sort`; `order` (`asc`/`desc`); `page` (≥1); `page_size` (1–100, default 12).

Sort allowlist: `title`, `publication_year`, `priority`, `created_at`, `updated_at` (default), `reading_status`, `source_type`. Default descending. Titles sort case-insensitively, null years sort last, UUID ascending breaks ties. Filters intersect; text matches title, author names, abstract or notes, with `%`/`_` treated literally. Response: `{items,total,page,page_size,pages}`. Empty database has `pages: 0`; out-of-range pages have empty items.

PUT requires a title and resets omitted editable fields to defaults. PATCH preserves omitted fields; null clears optional DOI/URL/year/abstract/notes, but is rejected for title/authors/source/areas/status/priority. Missing entry: 404; invalid input: 422; duplicate identifier: 409.

Errors: `{"error":{"code":"…","message":"…","details":…}}`. Validation details contain locations and messages. `duplicate_entry` details contain `conflicts`, each with the existing record's `id`, `title` and `matched_fields`. Creation and updates share checks; updates exclude themselves; DOI and URL matching two different records returns both. Database uniqueness is a final concurrency guard; a racing constraint violation returns 409 `integrity_conflict`, asking the caller to reload rather than overwriting.

Statistics: total entries; every status/source count including zeroes; each area's count; average priority rounded to two decimals (null when empty); `without_doi_or_url` counts entries with **both** identifiers missing. Area totals may exceed entry total because membership overlaps.

## Normalization

### DOI

Trim whitespace; remove case-insensitive `doi:` or HTTP(S) `(dx.)doi.org/` prefix; lowercase the entire DOI. Require `10.` plus **4–9 digits**, `/`, nonempty suffix, and no whitespace/control characters. Preserve suffix punctuation (parentheses, semicolons, periods and slashes); do not strip meaningful characters, percent-decode or resolve over the network. Empty optional values become null. Syntax validation is not proof of DOI registration.

### URL

Require absolute HTTP(S); lowercase scheme/hostname; IDNA-encode international hostnames; remove HTTP port 80 / HTTPS port 443; retain other ports and IPv6 brackets; discard fragments; strip trailing path slashes (including root). **Preserve path case and percent escapes.** HTTP and HTTPS remain distinct.

Remove case-insensitive `utm_*`, `fbclid`, `gclid`, `dclid`, `msclkid`, `mc_cid`, `mc_eid`. Parse and consistently encode remaining query parameters, preserving order, repeated keys and blank values. Query order is not sorted because it may carry meaning. Reject credentials, whitespace, controls, backslashes, invalid hosts/ports and other schemes. No backend URL fetching occurs (no SSRF).

## Version 1 JSON backup

```json
{
  "schema_version": 1,
  "exported_at": "2026-12-06T12:00:00Z",
  "areas": [{"id": 1, "name": "Computer Science"}],
  "entries": [{
    "id": "fe1c55c6-7d8a-48f0-b4d3-7eab019e89e0", "title": "Example paper",
    "authors": ["A. Researcher"], "publication_year": 2025,
    "doi": "10.1234/example", "url": null, "source_type": "preprint",
    "areas": [1], "abstract": null, "notes": "A useful connection",
    "reading_status": "unread", "priority": 3,
    "created_at": "2026-12-06T11:00:00Z", "updated_at": "2026-12-06T11:00:00Z"
  }]
}
```

Normal API reads embed area objects; backups use IDs referencing the top-level area table. Import remaps by case-folded area names, not local IDs, and preserves entry UUIDs/timestamps. All records, references and structural constraints are validated **before writing**. Invalid records, duplicate backup UUIDs/area IDs/names, undefined references, unknown fields/version, or offset-free timestamps reject the **whole file with 422**.

Valid records reuse normal creation and normalization logic. Existing canonical DOI, URL or UUID causes a **skip**, including duplicates earlier in the same backup. First non-conflicting record wins; no merging or overwriting. All area/entry changes commit once; unexpected failure rolls everything back. Valid areas may be created even if their entries are all skipped. Summary: `{imported,skipped,rejected:0,imported_entries,skipped_entries,rejected_entries:[]}`. Whole-file rejection returns validation errors rather than partial success. Import cannot restore edits onto an existing UUID: edit/delete explicitly first.

## Security and limitations

- Intended for one trusted local user. No authentication, TLS or remote multi-user hosting. Bind **127.0.0.1**, never expose to an untrusted network.
- Local UI assets, safe DOM/text rendering, CSP, semantic forms, native dialogs and visible focus. External DOI/URL links naturally need connectivity.
- Offline-first means the local server works without internet, not a service-worker/PWA when Python is stopped.
- No attachment handling, metadata lookup, area rename/delete UI, migration tooling, collaborative sync, or full-text linguistic index. SQLite case-insensitive matching is ASCII-oriented, not full Unicode linguistic search.
- Backup validation uses memory; max 100,000 entries / 10,000 areas. The browser rejects files over 25 MiB before parsing. The import API independently accepts at most 25 MiB / 26,214,400 bytes, inclusive, measured on the complete serialized HTTP request body; a larger request receives HTTP 413 and can be rejected before ordinary Pydantic validation completes, so the limit does not guarantee that every theoretically schema-valid backup is importable. Avoid untrusted huge files.
- SQLite stores naive timestamps internally; API restores UTC. No automatic cross-device conflict merging.
- Current Starlette emits a deprecation warning for httpx-based TestClient in favor of httpx2; tests still execute. Kept the required testing client rather than adding a redundant HTTP library.

Actual verification and remaining coverage gaps are recorded in `PROGRESS.md` and `BENCHMARK_REPORT.md`.

## License

MIT License — see [LICENSE](LICENSE).
