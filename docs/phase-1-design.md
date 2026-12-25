# Zhelf Phase 1 Design — Application Hardening

**Status: PHASE 1 IMPLEMENTED AND MERGED (2026-12-20); DEPENDENCY ADDITIONS
RETROSPECTIVELY RATIFIED; DOCUMENTATION CLOSEOUT ACCEPTED BY OWNER
(2026-12-22).** The design and ADRs ADR-P1-1…ADR-P1-5 are owner-approved (Gate
A complete, 2026-12-19) and Task Cards TC-1-1…TC-1-3 are owner-approved (Gate
B complete, 2026-12-19); Gate C implementation authorization was granted
separately on 2026-12-20. All three Task Cards are implemented and merged into
`main`; the implementation reviews reported **ACCEPT** (owner-supplied
handoffs received 2026-12-20; raw reports are not archived in the repository).
The Playwright and greenlet lockfile additions were explicitly approved and
retrospectively ratified by the owner on 2026-12-20 (§13, §14); that
ratification does not establish prior authorization. The initial independent
documentation closeout review returned **ACCEPT WITH NOTES**, and all previous
review notes were resolved in the remediation. The final independent re-review
returned **ACCEPT** with **zero blocker, major, or minor findings**, and on
**2026-12-22** the owner formally accepted the Phase 1 documentation closeout;
the closeout is complete and is no longer pending. The final review outcome and
owner acceptance are conversation-sourced records; no reviewer identity or
repository review artifact is invented or claimed. The approved decisions and
technical requirements are unchanged; this document was reconciled to the
completed Phase 1 state in the Track B Phase 1 governance closeout, recording
the reconciliation in §2, §4, §9.1, and §13–§14.

Design-pass baseline: `918234d4bf5f534da0a8b7b351de44e109d47022` (`origin/main`,
PR #2 merge). Branch for this approved design:
`design/phase-1-application-hardening`. At authoring time the design files were
left uncommitted for owner inspection; the design pass changed no application
code, tests, dependencies, CI, or governance files.

Author: Muse Ember 1.1 (Kilo free; `meta/muse-ember-1.1:free`), a different
author from the previous Hydrogen 4/Gemini architecture and remediation cycle.

## 1. Purpose and Phase 1 scope

Phase 1 (Track B governance track; not Track A's historical "Phase 1" in
`PROGRESS.md`) hardens three existing gaps without changing application
features, schema, or transaction semantics:

1. **Uniform API errors (RS-008, OD-01):** every API error, including unhandled
   exceptions, returns the JSON envelope
   `{"error": {"code": str, "message": str, "details": Any}}` with the
   security headers RS-007 requires.
2. **Bounded import (RS-014, OD-02):** `POST /api/import` rejects request
   bodies larger than 25 MiB (26,214,400 bytes, inclusive) before import runs,
   while preserving the existing atomic, validate-before-write import (RS-005).
3. **Browser regression suite (RS-013, OD-03):** automated Chromium tests for
   the six core UI workflows, using Playwright core with custom pytest fixtures.

Out of scope: new features, database schema changes, auth, frontend frameworks,
Docker, CLI backup (RS-015, Phase 2), and area lifecycle (RS-016, Phase 2).

## 2. Owner decision register

These decisions were made by the owner and are recorded exactly; this design
does not reopen or substitute them.

| ID | Decision (as made) |
|---|---|
| **OD-01** | **RS-008 is included in Phase 1.** Phase 1 must address the generic HTTP 500 JSON error response and the security-header behavior required to satisfy the existing error-envelope and security requirements. |
| **OD-02** | **The maximum import request body is 25 MiB** — `25 * 1024 * 1024 = 26,214,400` bytes. The boundary is inclusive: exactly 26,214,400 bytes is allowed; larger is rejected. The limit applies to the complete request body including JSON overhead. This preserves the existing frontend's 25 MiB file-size boundary and offers substantially more compatibility headroom than the previously proposed 10 MiB limit. It does **not** guarantee every theoretically schema-valid backup is importable (see §7). |
| **OD-03** | **Use the `playwright` Python package directly with custom pytest fixtures. Do not add `pytest-playwright`.** One coherent manual Playwright lifecycle; no plugin fixtures or plugin CLI options. This selects an architecture; it does not authorize modifying `requirements-lock.txt`. |
| **OD-04** | **Phase 1 implementation is not authorized.** Design approval, Task Card approval, and implementation authorization are three distinct gates (§14). Task Card approval must not be combined with implementation authorization. |

Everything not in OD-01…OD-04 is an implementation detail specified in this
approved design (ADRs in §10 are `APPROVED — OWNER APPROVED`, 2026-12-19).

**Record note (Phase 1 governance closeout, 2026-12-20):** the OD-04 text above
is preserved verbatim as an owner-recorded decision. Its implementation hold
stood on 2026-12-19; the owner granted Gate C on 2026-12-20, lifting that hold
(§14). This note is the only addition to §2; the decision text above is
unchanged.

## 3. Current repository baseline and verified technical context

Verified at the baseline by the independent verification report and re-checked
by source inspection for this design:

| Item | Verified value | Source |
|---|---|---|
| FastAPI / Starlette / Pydantic | 0.165.2 / 1.10.0 / 2.14.4 | `requirements-lock.txt`; report §B |
| HTTPX / pytest / Uvicorn | 0.29.0 / 9.2.0 / 0.55.0 | `requirements-lock.txt` |
| Python | `>=3.11` (`pyproject.toml`); CI 3.12 | `pyproject.toml`, `.github/workflows/ci.yml` |
| Router prefix | `APIRouter(prefix="/api")` | `app/routers/library.py:10` |
| Import endpoint | `@router.post("/import")` → **POST /api/import** | `app/routers/library.py:49` |
| Import function | `import_library(backup: Backup, db: DB)` | `app/routers/library.py:50` |
| Request model | `Backup` (no `BackupPayload` exists) | `app/schemas.py:136` |
| App factory | `create_app(database_url=...)` | `app/main.py:18`; `tests/conftest.py:9` |
| Existing handlers | `HTTPException`, `RequestValidationError`, `IntegrityError`; **no generic `Exception` handler** | `app/main.py:38-52` |
| Security headers | User HTTP middleware sets `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and one CSP string incl. `default-src 'self'` and `frame-ancestors 'none'` | `app/main.py:54-60` |
| Frontend import guard | Rejects `file.size > 25 * 1024 * 1024`; message says "smaller than 25 MB" | `app/static/app.js:144` |
| Frontend import call | `api('/api/import', …)` with `Content-Type: application/json` | `app/static/app.js:148` |
| `Backup` limits | areas ≤ 10,000; entries ≤ 100,000 | `app/schemas.py:139-140` |
| CI | ubuntu-latest, Python 3.12, Node 24; `pip check`, `pytest -q`, `node --check` ×2; no browser binaries | `.github/workflows/ci.yml` |

Key experimentally established facts (independent verification report, §D–§F,
re-probed for this design in §15):

- FastAPI 0.165.2 supports `max_body_size` at application, `APIRouter`, and
  path-operation level; Starlette 1.10.0 `RequestBodyLimitMiddleware`
  (`starlette/middleware/body_limit.py`) enforces it, counts actual bytes
  received, and uses a strict `>` comparison (exactly-at-limit passes).
- With an explicit over-limit `Content-Length`, Starlette's responder replaces
  the application response with plain-text 413 at send time
  (`send_with_limit`, body_limit.py:115-122); no exception handler can
  transform that final replacement response.
- For a chunked body with no `Content-Length`, the native limiter raises its
  private `HTTPException(413, "Content Too Large")` subclass, which FastAPI
  routing re-raises to the application's `HTTPException` handler
  (`fastapi/routing.py:506-508`); the handler's JSON response then traverses
  user middleware normally.
- `ServerErrorMiddleware` is outside user HTTP middleware
  (`build_middleware_stack`); a response from a generic `Exception` handler
  does **not** traverse the `security_headers` middleware (report §E,
  VT-02-F01 — the previous proposal's contrary claim was refuted).
- Applying route-level `max_body_size` leaves the generated OpenAPI document
  byte-identical (report §F). The baseline document's `/api/import` POST uses
  `requestBody` schema `#/components/schemas/Backup`; 23 `$ref`s, 0 unresolved.

## 4. Architecture and module responsibility boundaries

No new modules. Responsibilities remain as in `AGENTS.md` §2; Phase 1 touches
only the files below (implementation-time changes, specified here):

| File | Phase 1 responsibility |
|---|---|
| `app/main.py` | Generic 500 handler (direct headers); 413 special-case in the existing `HTTPException` handler; shared security-header helper; early `Content-Length` pre-check inside the existing `security_headers` middleware (TC-1-1, TC-1-2) |
| `app/routers/library.py` | Define the sole constant `MAX_IMPORT_BODY_BYTES = 26_214_400` in this module and use it in the existing `@router.post("/import", max_body_size=MAX_IMPORT_BODY_BYTES)` decorator (TC-1-2). `app/main.py` references the constant through its already-existing `library` module import (no new module, no duplicated literal), and the TC-1-2 boundary tests import it from `app.routers.library`. The import function and body are otherwise unchanged. |
| `app/schemas.py` | **Unchanged.** `Backup` limits and validators preserved |
| `README.md` | **Implementation-time documentation correction only (TC-1-2, future work — not edited by this design pass).** Replace the baseline statement that the API has no aggregate HTTP body-size limit with the accurate 25 MiB / 26,214,400-byte inclusive serialized-body bound; distinguish the browser file-size check from the API limit; state that over-limit requests receive 413 (possibly before Pydantic validation completes); do not claim every theoretically valid `Backup` is importable (see §7 and TC-1-2) |
| `app/services.py`, `app/models.py`, `app/database.py`, `app/normalization.py` | **Unchanged** |
| `app/static/app.js` | Wording-only clarification of the existing 25 MiB message ("25 MiB", "no larger than"), threshold unchanged (TC-1-2) |
| `tests/` | New tests for TC-1-1/TC-1-2; new browser suite for TC-1-3 |
| `requirements-lock.txt`, `.github/workflows/ci.yml` | Changed **only** under TC-1-3 after Gate C. The required `AGENTS.md` §3.1 dependency authorization was not recorded before implementation; the owner explicitly approved and retrospectively ratified the pins on 2026-12-20 (§13, §14) |

## 5. Error handling and 500-response design (TC-1-1)

### 5.1 Contracts

Every API error returns `{"error": {"code", "message", "details"}}`:

| Condition | Status | `code` | `message` | `details` |
|---|---|---|---|---|
| Unhandled exception (generic handler) | 500 | `internal_error` | `An internal error occurred.` | `null` |
| Oversized import body (either 413 path, §6) | 413 | `payload_too_large` | `Request body exceeds the 25 MiB limit.` | `null` |
| Existing `HTTPException` (non-413) | as raised | existing logic | existing logic | existing logic (unchanged) |
| `RequestValidationError` | 422 | `validation_error` | existing | existing list (unchanged) |
| `IntegrityError` | 409 | `integrity_conflict` | existing | `null` (unchanged) |

No response body may contain a traceback, exception text, file paths, or other
internal detail. The 500 message is stable, neutral, and non-sensitive: it
makes **no assertion about database state**. Existing write routes commit
before response-model serialization completes, so an exception can occur after
a successful commit — "no changes were saved" would be unguaranteeable and
must not be claimed.

### 5.2 Generic 500 handler

Register `@application.exception_handler(Exception)` in `create_app`:

1. `logger.exception(...)` server-side (module logger, e.g.
   `logging.getLogger(__name__)` in `app/main.py`).
2. Return `JSONResponse(envelope above, status_code=500)` with all three
   security headers attached **directly** to that response (§5.3), because the
   response never traverses user middleware (report §E).

Starlette's `ServerErrorMiddleware` re-raises after sending the 500 response,
so Uvicorn may also log the exception. That is expected pinned-stack behavior,
not a duplicate-application bug, and tests must not assert single-logging.

**Debug mode remains disabled (preserved, not a new setting).** The baseline
factory (`app/main.py:33-36`) passes no `debug` argument, so FastAPI/Starlette
`debug=False` applies by default. Phase 1 must preserve `debug=False`
explicitly: the generic handler's JSON-envelope contract depends on it,
because Starlette debug mode can instead produce an HTML traceback response.
No configurable debug setting is introduced. TC-1-1 carries this as a
technical constraint plus an objectively testable assertion that the created
application remains in non-debug mode (`application.debug is False`).

Tests use `TestClient(app, raise_server_exceptions=False)` so the re-raised
exception does not fail the test client (report §E, VT-02-F04).

### 5.3 Shared security-header helper

Extract the three header assignments from the existing middleware into one
helper in `app/main.py` (constant CSP string preserved verbatim from
`app/main.py:59`), used by exactly three callers:

- the `security_headers` middleware's normal post-`call_next` path (unchanged
  behavior for ordinary responses);
- the early 413 return (§6.2), which bypasses post-`call_next` assignment;
- the generic 500 handler (§5.2), which sits outside user middleware.

Headers: `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`,
`Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'`.

### 5.4 Representative boundary tests without requirement invention

TC-1-1 tests the envelope on representative existing constraints (e.g.
`GET /api/entries?q=` with 301 chars → 422 `validation_error`, since
`q` is `Query(max_length=300)`, `app/routers/entries.py:27`; a 404 and a
duplicate-create 409). These exercise pre-existing schema/Query constraints;
they do not introduce or change those constraints, and they are **not** mapped
to RS-002 (database-enforced integrity). No dedicated RS id covers them; they
are supporting tests for RS-008's envelope.

## 6. Request-body enforcement and the two-path 413 design (TC-1-2)

### 6.1 Native enforcement (mandatory)

```python
@router.post("/import", max_body_size=MAX_IMPORT_BODY_BYTES)
def import_library(backup: Backup, db: DB): ...
```

in `app/routers/library.py` (router prefix `/api` → registered path remains
`POST /api/import`). The typed `Backup` body, FastAPI/Pydantic validation, and
the existing atomic import body are unchanged. Not authorized: `Request`
replacement, manual buffering/`json.loads()`/`Backup.model_validate()`,
manual `RequestValidationError`, `openapi_extra` (see §8). The sole body-size
constant is defined in `app/routers/library.py` as
`MAX_IMPORT_BODY_BYTES = 26_214_400`; the decorator uses it, the §6.2
middleware in `app/main.py` references it through the already-imported
`library` module, and the boundary tests import it — the literal is not
duplicated in multiple implementation locations. This placement preserves the
existing dependency direction (`main` already imports the `library` router)
and needs no new module.

### 6.2 Early Content-Length pre-check (mandatory, middleware)

Inside the existing `security_headers` HTTP middleware in `app/main.py`,
**before** `call_next(request)`, and only for `POST /api/import`:

1. Read `content-length`; if absent or unparseable as an integer, fall through
   to `call_next` (native limiter still counts actual bytes; §6.3).
2. If parsed length `> 26_214_400`, return the §5.1 413 envelope immediately,
   with all three security headers attached via the §5.3 helper. Returning
   before `call_next` bypasses the middleware's normal post-response header
   assignment, so direct attachment is required — an early return inside this
   middleware does **not** acquire headers automatically.
3. If length `<= 26_214_400` (including exactly at the limit), fall through.

Placement rationale: user HTTP middleware wraps routing, so this check runs
before the route-level body-limit middleware can fast-reject an explicit-
Content-Length request and replace the response with plain text (report §E).
Placing the check in `import_library()` or a dependency would be too late: the
body-limit responder can reject before the endpoint executes.

### 6.3 Chunked path (no Content-Length)

The native limiter counts received bytes and raises its 413
`HTTPException` subclass mid-stream. FastAPI routing re-raises it; the app's
`HTTPException` handler (§6.4) shapes it; the response then traverses the
`security_headers` middleware, which adds the three headers. The endpoint
never executes for an over-limit chunked body (verified by probe, §15).

### 6.4 One 413 contract for both paths

- Early path: middleware returns the §5.1 envelope directly.
- Native path: in the existing `HTTPException` handler, special-case
  `exc.status_code == 413` **scoped to this route only** —
  `request.method == "POST"` and `request.url.path == "/api/import"` —
  before the generic dict/string handling, and return the identical §5.1
  envelope (`payload_too_large`, fixed message, `details: null`). 413s from
  any other route retain the handler's existing generic behavior. Without
  this branch the string detail `"Content Too Large"` would fall through to
  `code: "request_error"` (report §E observed exactly that); the design
  explicitly forbids that divergence for the import route.
- `details` is `null` on both paths — no nested/duplicated `details` (the
  existing handler embeds a dict `detail` directly as `error.details`; the 413
  branch must not construct a dict detail that would nest).

### 6.5 Required case table

| Case | Path taken | Expected result |
|---|---|---|
| Explicit CL below cap | fall-through → native → endpoint/validation | normal 200/422 as today |
| Explicit CL exactly 26,214,400 | fall-through (strict `>`) | not size-rejected; reaches validation/endpoint |
| Explicit CL above cap | early middleware return | enveloped 413 + 3 headers; endpoint not executed |
| Chunked below cap | native counting | normal path |
| Chunked exactly at cap | native counting (strict `>`) | not size-rejected |
| Chunked above cap | native raise → handler §6.4 | same enveloped 413 + 3 headers; endpoint not executed |

An overstated CL (declared > cap, fewer bytes sent) is rejected by the early
check on the declared value — the same outcome native fast-reject would give,
now enveloped. An understated CL cannot bypass: the server honors CL and
native counting still applies to bytes received (report §D raw-socket cases).
A body limit is a transport bound only; it is not a substitute for Pydantic
validation or the import transaction.

## 7. Import validation, atomicity, and compatibility boundaries (TC-1-2)

Preserved unchanged (`app/schemas.py`, `app/routers/library.py:50-77`):
`Backup` limits — areas ≤ 10,000, entries ≤ 100,000, authors ≤ 200/entry,
areas ≤ 200/entry, title ≤ 300, DOI ≤ 2,048, URL ≤ 8,192, abstract/notes ≤
100,000 chars; rejection of duplicate area IDs, case-insensitive duplicate
area names, duplicate entry IDs, undefined area references, and timezone-naive
timestamps; case-folded `name_key` area resolution; duplicate entries skipped
with per-record conflicts (never overwritten); one `db.commit()` on success;
complete `db.rollback()` on exception. No 1,000-area cap is introduced.

Compatibility, stated exactly:

- A payload can satisfy every Pydantic count/field constraint yet exceed
  25 MiB (report §G measured count-valid backups above smaller bounds; worst
  cases are far larger). The transport limit then returns 413 **before**
  Pydantic validation completes, so a 413 may preempt a 422 that count/schema
  validation would otherwise have produced. 413-preempts-422 is accepted,
  documented behavior for over-limit bodies.
- OD-02 selects a 25 MiB maximum, **not** universal importability of every
  theoretically valid `Backup`. This design does not claim otherwise.
- The frontend already rejects files `> 25 * 1024 * 1024` bytes
  (`app/static/app.js:144`, inclusive boundary matching `file.size > …`).
  TC-1-2 only clarifies its message wording to "25 MiB"/"no larger than",
  threshold unchanged. Note the browser parses then re-serializes
  (`JSON.stringify(backup)`), so the API bound applies to the serialized body,
  which is normally ≤ the file size (whitespace removed); the acceptance tests
  assert the API boundary itself, not an equivalence proof for every file.
- Baseline `README.md` line 131 states the API has "field/count limits but no
  aggregate HTTP body-size limit"; that statement becomes false once TC-1-2
  lands. TC-1-2 therefore includes a **future implementation-time** README
  correction (specified in TC-1-2; `README.md` is not edited by this design
  pass): document the 25 MiB / 26,214,400-byte inclusive limit on the complete
  serialized HTTP request body, distinguish it from the browser's file-size
  check, state that over-limit requests receive 413 and may be rejected before
  ordinary Pydantic validation completes, and avoid claiming every
  theoretically valid `Backup` can be imported.
- The previous proposal's 10 MiB bound and its unsupported per-entry size
  estimates are not reused.
- TC-1-2's boundary tests must *demonstrate* the count-valid/schema-valid
  over-limit case, not merely assert lengths: construct a valid `Backup` JSON
  body and pad it with legal JSON whitespace to exactly 26,214,400 bytes
  (at-cap) and 26,214,401 bytes (cap+1); before sending either, show the
  payload passes `Backup` validation locally (e.g.
  `Backup.model_validate_json(...)` in the test) and remains within the
  existing area/entry count limits. The +1 body stays valid JSON and valid
  under `Backup`, yet the API must reject it with the unified 413 before
  import and leave the database unchanged — directly demonstrating that a
  count-valid, schema-valid backup may be transport-rejected under OD-02.

## 8. OpenAPI preservation

Baseline: `POST /api/import` requestBody is
`{"$ref": "#/components/schemas/Backup"}` with nested refs intact (report §F).
Route-level `max_body_size` does not alter the generated document
(byte-identical, report §F). Therefore: retain the typed `Backup` body; no
`openapi_extra`; no embedded `Backup.model_json_schema()`/`$defs`; no
`BackupPayload` reference anywhere. TC-1-2 carries an explicit acceptance
criterion that `/openapi.json` still documents `POST /api/import` with the
`Backup` `$ref`, and that `/docs` renders from existing local assets
(`app/main.py:70-72` serves `app/static/docs.html`; no CDN, RS-001).

Schema/contract preservation has **no dedicated current RS identifier**: it is
a supporting API-contract condition, stated as such rather than mapped to
RS-001 (which covers local-first offline operation) alone.

## 9. Browser test architecture and CI strategy (TC-1-3)

### 9.1 Dependency proposal (gated, not authorized by this design)

Propose pinning **`playwright==1.66.0`** in `requirements-lock.txt` at
implementation time, subject to Gate C **and** the `AGENTS.md` §3.1 escalation
gate. Evidence gathered for this proposal (2026-12-14, PyPI metadata):
`playwright 1.66.0` declares `requires_python >=3.10` with classifiers for
Python 3.11, 3.12, 3.13, and 3.14 — covering the project's `>=3.11` and CI's
3.12 — and depends only on `greenlet>=3.1.1,<4.0.0`. A wheel download
(`playwright-1.66.0-py3-none-win_amd64.whl`, no install) succeeded against the
local 3.14 interpreter. As Playwright core (no pytest plugin), it has no
pytest-version coupling: custom fixtures are ordinary pytest fixtures using
`playwright.sync_api`. **Unresolved until implementation:** re-confirm the pin
is available/installable in the locked environment at execution time; if not,
stop and escalate rather than substituting a version silently.

**Implementation record (2026-12-20):** the pins shipped exactly as proposed —
`4e12271` added `playwright==1.66.0` and `greenlet==3.5.6`, with no
substitution — and CI run 11 (§14), installing from `requirements-lock.txt`,
succeeded on that commit. The `AGENTS.md` §3.1 dependency authorization was not
separately recorded before the lockfile change; on 2026-12-20 the owner
explicitly approved and retrospectively ratified both pins (§13, §14).

### 9.2 Fixture lifecycle (custom, coherent, plugin-free)

- Session-scoped: start `sync_playwright()`, launch headless Chromium; close
  browser and driver at session end.
- Function-scoped per test: fresh browser context + page, closed in teardown.
  Trace lifecycle is fixed and unambiguous: (1) create the browser context;
  (2) start context tracing (`context.tracing.start(screenshots=True,
  sources=True)`) **before creating the page or any browser interaction**;
  (3) yield page/context to the test; (4) record the outcome via a
  `pytest_runtest_makereport` hook (`rep_call`); (5) on failure save
  `page.screenshot(...)` and `tracing.stop(path=…)`; on success stop tracing
  without retaining a trace artifact. No plugin flags (`--screenshot`,
  `--tracing`, `--browser`) exist anywhere.
- **Function-scoped live server and database per test** (fresh browser
  contexts alone do not isolate server-side SQLite state): each UI test gets
  `create_app(database_url=…)` over a new temporary SQLite file (never
  `RESEARCHSHELF_DATABASE_URL`); bind a socket to `127.0.0.1:0`, pass the
  already-bound socket to Uvicorn (`uvicorn.Server.serve([sock])` — verified
  against Uvicorn 0.55.0, whose `Config` accepts no `sockets=` kwarg), serve
  in a thread, poll readiness, then shut down without closing-and-rebinding
  any port. At the start of every UI test the fixture verifies fresh-install
  state through the API: zero entries and exactly the expected initial
  research areas, with no state from a prior test. (TC-1-2's chunked-413 test
  reuses this same live-server pattern in its own test module.)
- Six RS-013 workflows, using existing DOM ids (e.g. `#entry-form`,
  `#entry-list`, `#filters`, `#import-file`, `#import-button`,
  `#import-result`, `#export-button` in `app/static/app.js`): entry creation;
  duplicate-conflict feedback; search/filter; delete confirmation;
  JSON import/export round-trip; local `/docs` rendering with no external
  requests. No application changes are proposed for testability.

### 9.3 Fail-closed semantics (exactly one switch)

Variable: **`RESEARCHSHELF_REQUIRE_UI=1`** (no CLI flag, no second switch).

- The required-check runs **before** any skip mechanism: if the variable is
  `1` and the `playwright` import fails, the Chromium binary is missing, or
  launch fails, the suite **fails** (hard failure at fixture/setup), never
  skips. Unconditional `pytest.importorskip()` is forbidden.
- If unset and Playwright/Chromium is unavailable locally, UI tests skip with
  an explicit reason; non-UI tests still run.
- **Machine-enforced gate (not logging):** `-rs` output, JUnit XML, and
  artifact upload cannot fail a job, and `pytest -q` exits zero with skips —
  so enforcement lives in a pytest hook in the root test configuration
  (`tests/conftest.py`). The six required UI tests are named by stable node
  IDs (`tests/test_ui.py::test_entry_creation`,
  `::test_duplicate_conflict_feedback`, `::test_search_and_filter`,
  `::test_delete_confirmation`, `::test_import_export_round_trip`,
  `::test_docs_page_renders_locally`). In required mode the hook records
  collected node IDs (`pytest_collection_modifyitems`/collection reports) and
  every runtest report (`pytest_runtest_logreport`), and in
  `pytest_sessionfinish` it may only force a non-zero `session.exitstatus`;
  it **never resets an already non-zero pytest exit status to success**.
  Required mode succeeds only when **all** of the following hold for the six
  node IDs: (1) every required node ID was collected; (2) every required
  node ID has an actual call-phase report; (3) that call-phase report has
  outcome `passed`; (4) no required test has a skipped report at setup,
  call, or teardown (any such skip invalidates that test); (5) missing
  call-phase reports, setup failures, test failures, skips, and empty
  collections all yield a non-zero session result. The successful
  call-phase condition is exactly `report.when == "call"` **and**
  `report.outcome == "passed"` — a successful teardown report is never
  accepted as proof that a skipped test passed. This makes each of these a
  non-zero result in required mode: missing `tests/test_ui.py` (and any
  missing required UI module), empty UI collection, a module-level skip
  preventing collection, any required node ID uncollected, any required
  test individually skipped, and missing Playwright/Chromium. Successful
  backend tests cannot mask them — the gate checks the six UI node IDs
  specifically, not overall counts. JUnit/`-rs` output remains diagnostic
  evidence only. No pytest plugin and no second required-suite switch are
  added.
- CI sets `RESEARCHSHELF_REQUIRE_UI=1` and installs Chromium for the pinned
  Playwright version (§9.4); the hook above is what fails the job if the UI
  suite does not fully execute and pass.

### 9.4 CI strategy

Add to `.github/workflows/ci.yml` (TC-1-3 scope, Gate C implementation only):
two **separate** steps. (1) Install Chromium's operating-system libraries
**unconditionally on every run** via `python -m playwright install-deps
chromium` — browser-binary caching never restores apt-installed system
libraries, so this must not be conditioned on cache state. (2) Cache
`~/.cache/ms-playwright` with a key containing the Playwright version and OS
(e.g. `playwright-1.66.0-${{ runner.os }}-${{ hashFiles('requirements-lock.txt') }}`);
only on a browser-cache miss run `python -m playwright install chromium` to
download the binaries. Run the suite with `RESEARCHSHELF_REQUIRE_UI=1` (hook
gate, §9.3). This **extends** the existing workflow without replacing or
removing any current trigger or check (RS-010 preserved/extended, §11): the
workflow still runs on `push` to `main` and on `pull_request`, still installs
dependencies from `requirements-lock.txt` via the existing
`pip install -r requirements-lock.txt` step, and still executes `pip check`,
`pytest -q`, `node --check app/static/app.js`, and
`node --check app/static/docs.js`. No Docker, remote browser service, CDN,
font, or network runtime feature is introduced; the application remains
fully offline (RS-001).

## 10. ADRs (material decisions)

All ADRs below are **APPROVED — OWNER APPROVED (2026-12-19)**. Owner-confirmed
decisions (OD-01…OD-04, §2) are inputs, not ADR outcomes.

### ADR-P1-1: Native route-level body limit — APPROVED — OWNER APPROVED
Use `@router.post("/import", max_body_size=MAX_IMPORT_BODY_BYTES)` (FastAPI 0.165.2 /
Starlette 1.10.0 `RequestBodyLimitMiddleware`) instead of any custom
streaming/buffering. Evidence: report §D (runtime-enforced, inclusive,
chunked counted, endpoint not executed). Rejected: raw-`Request` rewrite,
manual `json.loads()`/`model_validate()`.

### ADR-P1-2: Two-path 413 with middleware Content-Length pre-check — APPROVED — OWNER APPROVED
Early CL check in the `security_headers` middleware (§6.2) + native limiter
(§6.3) + one §5.1 envelope via the §6.4 handler branch, scoped to
`POST /api/import` (other routes' 413s keep generic behavior); sole constant
`MAX_IMPORT_BODY_BYTES` in `app/routers/library.py`. Evidence: report §E
(explicit-CL plain-text replacement) and this design's probe (§15). Rejected:
endpoint/dependency checks (too late); divergent `request_error` for chunked.

### ADR-P1-3: Generic 500 handler attaches security headers directly — APPROVED — OWNER APPROVED
`@application.exception_handler(Exception)` returns the §5.1 envelope — stable
neutral message `An internal error occurred.` making no database-state claim
(write routes may have committed before serialization raised) — with the three
headers set on the response itself via the shared helper; `logger.exception`
server-side; no internals in body. Evidence: report §E (handler responses do
not traverse user middleware). Rejected: assuming middleware traversal.

### ADR-P1-4: Retain typed `Backup` body and generated OpenAPI — APPROVED — OWNER APPROVED
No `openapi_extra`, no manual schema. Evidence: report §F (byte-identical
OpenAPI with route-level limit; `$defs` form differs). Rejected: `BackupPayload`
references (class does not exist).

### ADR-P1-5: Playwright core only, custom fixtures, fail-closed CI — APPROVED — OWNER APPROVED
`playwright==1.66.0` (proposed pin, §9.1), sync API, manual lifecycle,
`RESEARCHSHELF_REQUIRE_UI=1` guard evaluated before any skip. Evidence: report
§H recommendation (b). Rejected: `pytest-playwright` (OD-03), env-var global DB,
close-then-rebind ports, unconditional `importorskip`.

## 11. Requirement-to-Task-Card traceability

| Requirement | TC-1-1 | TC-1-2 | TC-1-3 |
|---|---|---|---|
| RS-008 uniform error envelope | **primary** (500 + representative 4xx/5xx) | 413 envelope both paths | — |
| RS-007 security headers | headers on 500 (direct) + preserved elsewhere | headers on early/native 413 | — |
| RS-014 bounded import | — | **primary** (25 MiB transport bound) | — |
| RS-005 atomic import | — | **preserved** (unchanged validation/commit/rollback) | import workflow exercised in browser |
| RS-013 browser regression suite | — | — | **primary** (six workflows) |
| RS-010 Automated CI Verification Gate | — | — | **preserved/extended** (existing `push`/`pull_request` triggers and `pip check` / `pytest -q` / both `node --check` steps retained unchanged; browser suite added) |
| RS-001 local-first offline | — | — | `/docs` locally-rendered criterion only |
| (no RS id) OpenAPI contract preservation | — | supporting criterion (§8) | `/docs` render supports it indirectly |
| (no RS id) existing Query/schema boundary coverage | supporting tests (§5.4) | — | — |

No criterion is mapped to RS-002 for query/URL-length checks, and OpenAPI
preservation is not mapped to RS-001 alone. `REQUIREMENTS.md` is not edited.

## 12. Task dependencies and execution sequence

Recommended sequence (after Gates A+B+C, §14): **TC-1-1 → TC-1-2 → TC-1-3**.

- **TC-1-1 → TC-1-2 is recommended sequencing, not a hard dependency.**
  Both cards touch `app/main.py` (shared header helper; the `HTTPException`
  handler that gains the 413 branch), so TC-1-1 first is cleanest. But TC-1-2
  is self-sufficient: if it runs first it introduces the §5.3 helper itself
  and TC-1-1 later reuses it. The §5.3/§6.4 shapes are fixed by this design,
  so no design decision is left to implementation either way.
- **TC-1-3 is functionally independent** of TC-1-1/TC-1-2 (it tests UI
  workflows on the baseline app) but is sequenced last so its import/export
  workflow runs against the final 413 behavior. Its live-server pattern is
  reused by TC-1-2's chunked test, so if TC-1-3 ran first, TC-1-2 could import
  the pattern — sequencing TC-1-2 first means TC-1-2 carries its own minimal
  socket fixture.
- Approving any card (Gate B) does not start any card. Execution starts only
  at Gate C. There is no approval-to-implementation DAG edge.

## 13. Risks, limitations, and unresolved questions

**Pre-existing governance-document issues — RESOLVED in the Track B Phase 1
governance closeout (2026-12-20), under explicit owner authorization
(provenance in §14):**

1. `REQUIREMENTS.md` (RS-005, RS-015) and `AGENTS.md` §1.4 previously named
   `POST /api/library/import`, an **incorrect former reference**; the actual
   endpoint is `POST /api/import` (README.md was already correct and is
   unchanged). All three references now name `POST /api/import`. This design
   has only ever used the actual path.
2. `AGENTS.md` previously ended inside a truncated/unclosed code fence (§4).
   The fence is now closed and the file's code fences are balanced.

**Other risks/limitations:**

- 413 preempts 422 for over-limit bodies (§7) — accepted per OD-02, but
  clients/user docs must not promise count-validation errors for oversized
  payloads.
- Frontend guard measures file size; API measures the re-serialized body
  (§7). Boundary equality is asserted at the API; exotic re-serialization
  expansion (e.g. heavy `\uXXXX` escaping) could still trip a 413 in-browser —
  acceptable, fails safe with a readable envelope (§6) rather than a crash.
- Malformed `Content-Length`: early check falls through; h11/Uvicorn may
  reject before the app. Native counting still bounds any body that is read.
  Not separately acceptance-tested (transport-level behavior, report §D).
- Generic-500 logging will appear twice (app `logger.exception` + Uvicorn
  re-raise). Expected; do not "fix" by suppressing.
- Python version drift: CI is 3.12, `pyproject.toml` allows `>=3.11`, local
  verification used 3.14.5. All Phase 1 mechanisms are version-agnostic across
  these; TC-1-3's pin must be re-confirmed at implementation (§9.1).

**Former unresolved questions — reconciled against the completed work and the
owner authorization records (including conversation-sourced records, §14) in
the Phase 1 governance closeout (2026-12-20):**

1. *Playwright/greenlet pin for `requirements-lock.txt`.* The proposed pin is
   the pin that shipped: `4e12271` (TC-1-3, PR #6, merged as `dfad3b9`) added
   `playwright==1.66.0` and its single transitive dependency
   `greenlet==3.5.6` — no substitution — and CI run 11 (§14), which installs
   from `requirements-lock.txt`, succeeded on that commit. Adding these
   packages required explicit owner authorization under `AGENTS.md` §3; no
   such authorization was recorded before implementation, and approval is not
   inferred from the merged PR. On 2026-12-20 the owner explicitly approved and
   retrospectively ratified both pins. That ratification is a retrospective
   record only: it does not establish that the dependency gate was satisfied
   before implementation, and no earlier authorization or date is claimed.
   Source: explicit owner instruction in the project-control conversation
   dated 2026-12-20. This is a conversation-sourced owner authorization
   record, not a GitHub PR review, issue, or commit approval.
2. *Corrections to the two pre-existing governance-document defects.* No longer
   open: the owner authorized the corrections in the Phase 1 governance closeout
   and they are complete (see the resolved items above).

No OD-01…OD-04 decision is reopened. OD-04 recorded the implementation hold as
it stood on 2026-12-19; Gate C (2026-12-20, §14) has since lifted that hold.

## 14. Owner approval and implementation gates

Gate A and Gate B are recorded in repository approval history. Gate C, the
separate dependency authorization, and the documentation closeout authorization
are recorded from the project-control conversation (provenance with each item
below).

**Gate A — Design approval: COMPLETE (2026-12-19).** Owner approved this
design and ADRs ADR-P1-1…ADR-P1-5.

**Gate B — Task Card approval: COMPLETE (2026-12-19).** Owner approved Task
Cards TC-1-1, TC-1-2, and TC-1-3, including their acceptance criteria. Gate B
approval does **not** authorize implementation of any card.

**Gate A/B timestamp note:** approval commit
`50d06bd02528cfa4c1ba67c0168bf75edb8427c2` is timestamped
`2026-12-19 23:35:45 -05:00` (America/Bogota), which is
`2026-12-20 04:35:45 UTC`. The owner approval date remains 2026-12-19.

**Gate C — Implementation authorization: COMPLETE (2026-12-20).** The owner
separately and explicitly authorized Phase 1 execution on 2026-12-20; only
after Gate C were the cards implemented, in the §12 sequence. Gate C lifted the
implementation hold recorded in OD-04 (§2) and preserved the governance
distinction: Task Card approval alone never authorized implementation.
Provenance: explicit owner instruction in the project-control conversation
dated 2026-12-20. This is a conversation-sourced owner authorization record,
not a GitHub PR review, issue, or commit approval.

Dependency additions are independently governed by `AGENTS.md` §3.1: adding
Playwright to `requirements-lock.txt` required owner authorization at/after
Gate C regardless of Gates A–B. That addition was made in `4e12271`
(`playwright==1.66.0`, `greenlet==3.5.6`) without a separately recorded
authorization before implementation; approval is **not** inferred from the
merged PR. On 2026-12-20 the owner explicitly approved and retrospectively
ratified both pins. The ratification is retrospective only and does not
establish that the dependency gate was satisfied before implementation.
Provenance: explicit owner instruction in the project-control conversation
dated 2026-12-20. This is a conversation-sourced owner authorization record,
not a GitHub PR review, issue, or commit approval. See §13.

**Implementation record — COMPLETE (2026-12-20).** Each card was implemented
after Gate C, its implementation review reported **ACCEPT** (zero blocker,
major, or minor findings; owner-supplied handoffs received 2026-12-20), and it
was merged into `main`. The raw review reports are not archived in the
repository, and the PRs contain no review records; these outcomes are
conversation-sourced and not repository-verified. Reviewer identities and
execution times are not recorded:

| Task | Implementation commit | PR | Merge commit | Merged at (UTC) |
|---|---|---|---|---|
| TC-1-1 | `43e1609574ad1a7082845e8cac60e41c5e60080c` | [#4](https://github.com/alspaca1816/Zhelf/pull/4) | `c9c2efb35d90274946da57936deb452ce8824baa` | 2026-12-20 17:05:01 |
| TC-1-2 | `4e6dfcbbc82065aad239aaa0e989d0fb7e1ad301` | [#5](https://github.com/alspaca1816/Zhelf/pull/5) | `3f3b6fe41e330f1c58533689067e476b8ada9df4` | 2026-12-20 19:51:16 |
| TC-1-3 | `4e122710eb8ea848545ce51572640939fe5c702f` | [#6](https://github.com/alspaca1816/Zhelf/pull/6) | `dfad3b94e17a0c3ebbc1aa6719da588b26508c39` | 2026-12-20 20:45:18 |

Review notes (as reported in the owner-supplied handoffs): for TC-1-2, runtime
probes verified the import boundary behavior and atomicity-related acceptance
criteria; for TC-1-3, the review recorded four INFO observations only. TC-1-3
CI evidence: workflow `CI`, run 11, run ID `50675296778`, tested commit
`4e122710eb8ea848545ce51572640939fe5c702f`, conclusion `success`, verification
artifact `verification-evidence`.

**Governance note — `PROGRESS.md` scope-record reconciliation: DONE.**
`PROGRESS.md` previously recorded Phase 1's approved high-level scope as RS-013
and RS-014 only. OD-01 (§2) is an intentional, owner-authorized scope extension
that also includes RS-008; OD-01 is not reopened. In the Phase 1 governance
closeout (2026-12-20), under explicit owner authorization, `PROGRESS.md` was
reconciled to list RS-008 alongside RS-013 and RS-014 and to record Phase 1
implementation as complete; its Track B Phase 1 record now also states that the
documentation closeout was formally accepted by the owner on 2026-12-22.

**Documentation closeout authorization, review, and owner acceptance — COMPLETE
(2026-12-22).** The closeout reconciliation was authorized by explicit owner
instruction in the project-control conversation dated 2026-12-20. This is a
conversation-sourced owner authorization record, not a GitHub PR review, issue,
or commit approval. The initial independent documentation closeout review
returned **ACCEPT WITH NOTES**; all previous review notes were resolved in the
remediation. The final independent re-review returned **ACCEPT** with **zero
blocker, major, or minor findings**. On **2026-12-22**, the owner formally
accepted the Phase 1 documentation closeout. The documentation closeout is
complete and is no longer pending. The final review outcome and owner
acceptance are conversation-sourced records; no reviewer identity or repository
review artifact is invented or claimed.

## 15. Verification strategy and acceptance evidence

### 15.1 Evidence gathered for this design (temporary probe, outside repo)

A throwaway harness replicating the design (route-level
`max_body_size`, middleware early CL check with direct headers, 413 handler
branch, generic 500 handler with direct headers, security-header middleware)
ran **outside the repository** against the repository's locked venv
(FastAPI 0.165.2, Starlette 1.10.0, Pydantic 2.14.4, HTTPX 0.29.0, Uvicorn
0.55.0, Python 3.14.5) over a real Uvicorn server bound to a pre-bound
ephemeral socket. Harness limit was **64 bytes** (test value only; design
value is 26,214,400). Command: `python probe.py` (harness retained outside the
repo at authoring time; results recorded here).

| Case (limit 64 B) | Status | Envelope | 3 headers | Endpoint executed |
|---|---|---|---|---|
| Explicit CL below (20 B valid) | 200 | n/a (success) | yes | yes |
| Explicit CL exactly 64 B | 200 | n/a | yes | yes |
| Explicit CL above (65 B, 200 B) | 413 | `payload_too_large` / `Request body exceeds the 25 MiB limit.` / `details: null` | yes (direct) | **no** |
| Chunked below (20 B) | 200 | n/a | yes | yes |
| Chunked exactly 64 B | 200 | n/a | yes | yes |
| Chunked above (65 B, 200 B) | 413 | identical `payload_too_large` envelope | yes | **no** |
| Below cap, invalid schema | 422 | normal validation path reached | yes | no (validation) |
| `GET /boom` raises `RuntimeError` | 500 | `internal_error` envelope, no exception text in body | yes (direct) | n/a |
| `GET /openapi.json` | 200 | `/api/import` POST `requestBody` = `$ref: #/components/schemas/Backup` | yes | n/a |

Limitations: the probe is a design-replica harness, not the application (it
does not prove the real import endpoint, DB, or frontend). Its 422 body came
from the harness's default handler, not the app's `validation_error` envelope
— only "validation path reached" is claimed from the probe. The real-app
behavior for 422/409/404 envelopes rests on baseline source (unchanged code)
and is re-verified by TC-1-1/TC-1-2 acceptance tests at implementation. The
probe's 500 message literal predated the ZDR-03 neutral-message correction
(§5.1); the probe verifies the mechanism (envelope + direct headers + no
internals), and TC-1-1's acceptance criteria pin the corrected neutral
literal.

This probe verifies the **combined** arrangement (early check + native limit +
handler branch + direct headers) end-to-end, which the independent report had
verified only in separate parts. Native-limit-alone behavior, generic-500
header absence without direct attachment, OpenAPI byte-identity, and boundary
measurements are from the independent verification report (§D–§G) and pinned
package source (`starlette/middleware/body_limit.py`, `fastapi/_body_limit.py`,
`fastapi/routing.py`), re-inspected for this design.

### 15.2 Expected implementation evidence (performed only after Gate C)

- TC-1-1: `pytest` cases for 500/404/409/422 envelopes + 500 headers
  (`raise_server_exceptions=False`) and the non-debug-mode assertion
  (`application.debug is False`, §5.2); `pip check`; both `node --check`s.
- TC-1-2: at-cap / cap+1 explicit-CL tests (26,214,400 / 26,214,401-byte valid
  `Backup` bodies, padding computed programmatically), chunked over-cap test
  against a real socket-bound Uvicorn server, endpoint-not-executed /
  DB-unchanged assertions, OpenAPI + `/docs` criteria, frontend wording check.
- TC-1-3: six browser tests passing in CI with `RESEARCHSHELF_REQUIRE_UI=1`
  under the §9.3 sessionfinish hook gate; negative runs proving non-zero exit
  for missing module, module-level skip, individually skipped test, and empty
  UI collection in required mode; screenshot/trace artifact on a forced
  failure; per-test fresh-database-state assertions.

Exact commands live in each Task Card. No total-test-count criterion is used.
