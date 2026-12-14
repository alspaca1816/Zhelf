# ResearchShelf progress

## Track A — Original application development

The sections below (Phases 1–6, plus the original rate-limit handling, checkpoints, and next actions) record the original application-development sequence. Their phase numbers refer exclusively to that sequence and are independent of the repository-governance sequence introduced in Track B at the end of this document. This history is preserved verbatim.

## Phase 1 — complete
- Inspected workspace; `gpt61-sol-evaluation/` did not exist. Existing workspace files left untouched.
- Available runtimes: Python 3.14.5 and Node 24.15.0.
- Chosen architecture: FastAPI, synchronous SQLAlchemy 2, SQLite, Pydantic, same-origin static vanilla JavaScript.
- Database uniqueness backs reusable normalization and duplicate checks. Research areas use a normalized many-to-many table.
- Backup validation precedes writes; import commits once and skips identifier duplicates without overwriting.

## Phase 2 — implemented
Modular database/models, schemas, normalization and shared entry service. CRUD, validated intersection filters, stable sorting/pagination, aggregate statistics, and atomic backups implemented.

## Phase 3 — implemented, browser verification pending
Local responsive interface: dashboard, disciplines, filters, sorting, pagination, entry dialogs, validation, confirmations and backup controls. Safe DOM rendering without user-data HTML interpolation.

## Phase 4 — in progress
- Project-local environment installed. Exact dependencies captured in requirements-lock.txt.
- Initial suite: 81 passed, 1 failed (14.97s). Research-area ordering differed in immediate creation responses and later exports.
- First correction batch failed atomically on a progress-file context mismatch; regression on unchanged files again produced 81 passed, 1 failed (15.89s). No project code was partially changed by that failed patch.
- Correction now orders shared area resolution by name. Added scale/query-count and direct uniqueness tests.
- JavaScript application syntax and pip dependency consistency checks passed. Documentation JS did not exist during the failed batch and its attempted syntax check correctly failed; now added.
- Local API reference replaces CDN-based Swagger assets so documentation also works offline.
- Development server started on 127.0.0.1:8765 before the latest code correction; it must be restarted for final browser verification.

## Rate-limit handling
No observed provider rate-limit error. Explicit 65-second PowerShell waits between tool batches; no subagents or delegated model requests. Harness-level retries/request timestamps are not visible from this project.

## Current checkpoint
- Corrected full suite: **83 passed, 1 upstream deprecation warning in 9.26s**.
- 1,000-entry check: page 40 returned the expected 12 records with exactly three SQL statements in 21.2 ms.
- Both JavaScript files passed Node syntax checks.
- Running server restarted on 127.0.0.1:8765 with corrected code. Browser workflows and independent review now in progress.

## Phase 4 — complete
Final suite **84 passed, 1 upstream deprecation warning in 10.09s**; JavaScript syntax and dependency checks pass. Final scale measurement 23.8 ms, exactly three page SQL queries. Evidence: artifacts/pytest-final.txt.

## Phase 5 — complete with explicit coverage gaps
- Reviewed DB constraints, normalization, XSS-safe rendering, import rollback, stable pagination and local-only security assumptions.
- Added DOI DEL rejection and regression test; replaced documentation CDN dependency.
- Live Chromium: 27 workflow assertions passed; local docs show 10 operations/10 contracts with no external assets or console errors.
- Native download save/picker, real mobile rendering and full manual accessibility review remain unverified. Mobile iframe harness was blocked by intended anti-framing CSP; no policy weakening or false pass claim.
- SQLite integrity check returned ok; foreign key check found no violations.

## Phase 6 — complete
README and BENCHMARK_REPORT contain architecture, all files, normalization/backup rules, exact execution commands, actual tests, debugging history, limitations and pacing disclosure.

- Saved the three browser sample records to `artifacts/browser-sample-backup.json`; removed only their explicitly checked UUID/DOI pairs through the API.
- Clean handoff database contains zero entries and all eight initialized research areas. No unrelated record was deleted.
- Restarted latest server code at **http://127.0.0.1:8765**; HTTP smoke passed after restart. SQLite integrity is ok with no foreign key violations.
- Exact dependency lock was normalized to UTF-8 and verified with `pip install --dry-run -r requirements-lock.txt` (all requirements satisfied).
- Handoff evidence: `artifacts/handoff-smoke.json`; sample data can be imported through the normal backup interface if desired.

## Next actions
No implementation action pending. For use, open the running evaluation server on port 8765, or follow README to start a separate instance on port 8000. For further verification, manually check a real mobile viewport, native download save/picker and screen-reader workflows; these are explicit coverage gaps, not known critical defects.

---

## Track B — Repository governance and reproducibility

This track is independent of the original application-development Phases 1–6 in Track A. Track B covers repository baselines, planning/readiness approvals, and the governance-driven Phase 0 / Phase 1 / Phase 2 sequence defined in `REQUIREMENTS.md`. The coincidental reuse of "Phase" numbering across the two tracks does not imply shared state: Track A Phases 1–6 are complete historical work; Track B Phase 0 is recorded complete below; Track B Phase 1 remains gated.

### CP-0 — Repository baseline history

| Baseline | SHA | Timestamp | Purpose |
|---|---|---|---|
| Original application release | `1ad09c14d81f2c2dff700926af7e1d28bcabf72f` | 2026-12-08 19:47:48 UTC | ResearchShelf v0.1 |
| Governance bundle | `55c7b132ab392300b4503d55eb61cf1e561b847b` | 2026-12-09 02:17:52 UTC | Governance and Task Cards |

- CP-0 baseline refresh (December 14, 2026): remote `origin/main` verified at `55c7b132ab392300b4503d55eb61cf1e561b847b`; 36 tracked files; governance bundle present (`AGENTS.md`, `REQUIREMENTS.md`, four Phase 0 Task Cards); zero tracked runtime database/log files.
- The previous application-release baseline (`1ad09c14…`) is retained above as historical information; it was superseded as the Phase 0 starting point by `55c7b132`, which became the Phase 0 implementation baseline.

### CP-1 and CP-2 — Planning and readiness approvals

- CP-1: architecture and planning approval granted.
- CP-2: Phase 0 implementation readiness approved by the Architect.
- MIT licensing decision and the benchmark evidence policy were owner-approved.
- Explicit owner authorization for Phase 0 execution was granted.

### Phase 0 — Reproducibility and repository hardening

**COMPLETE**

| Task | Result |
|---|---|
| TC-0-1 | Cross-platform documentation |
| TC-0-2 | GitHub Actions CI |
| TC-0-3 | MIT License and PEP 639 metadata |
| TC-0-4 | Sanitized benchmark evidence |

Independent audit (GLM-5.3, December 14, 2026): **PASS — READY FOR OWNER MERGE**; 14/14 acceptance criteria passed; 0 blockers; 0 major findings; 1 minor finding and 5 observations (non-blocking).

Merge record:

- PR #1: https://github.com/alspaca1816/Zhelf/pull/1 (merged)
- Implementation commit: `b02c7594d49d64f734295658209e1cadd044b330`
- Merge commit: `6c7a3b156ec959a0d247ba55e5051eb6f6a91e95`
- Merge date: December 14, 2026, 17:09:25 UTC
- Changed files: 9 (+146 / −44)

CI evidence:

- **Pull-request verification** — run `49335831426` (event `pull_request`, tested commit `b02c7594d49d64f734295658209e1cadd044b330`): conclusion `success`; artifact `verification-evidence`. https://github.com/alspaca1816/Zhelf/actions/runs/49335831426
- **Post-merge main verification** — run `49344049057` (event `push`, tested merge SHA `6c7a3b156ec959a0d247ba55e5051eb6f6a91e95`, branch `main`, job `verify`): conclusion `success`; artifact `verification-evidence` (841 bytes, created `2026-12-14T17:09:48Z`). https://github.com/alspaca1816/Zhelf/actions/runs/49344049057
- The successful workflow executed the dependency consistency check (`pip check`), the backend test suite (`pytest -q`), and both JavaScript syntax checks (`node --check` on `app/static/app.js` and `app/static/docs.js`). The artifact's existence, size, and upload were independently verified; its contents were not extracted during the audit, and no claim is made here about the exact `pytest` output inside the artifact.

### Phase 1 — Application hardening

**PENDING SEPARATE OWNER AUTHORIZATION**

This phase is unstarted. Approved high-level scope: RS-013 (automated frontend regression suite) and RS-014 (bounded import resource policy). Implementation requires a separate explicit owner authorization and approval of the relevant Task Cards; Phase 1 is not approved, active, or in progress.

### Phase 2 — Additional functionality

Planned, not implemented and not authorized here: RS-015 (standalone CLI backup and database snapshot) and RS-016 (controlled area lifecycle management).

### Inherited verification gaps (Track A follow-ups, independent of Phase 0)

The original application-development history above leaves these manual verification items open. They are inherited application follow-ups; they were not Phase 0 blockers and were not resolved by Phase 0 or by this checkpoint:

1. Actual mobile-device or representative mobile-viewport verification.
2. Native file-picker and OS download-save completion.
3. Full manual keyboard and screen-reader accessibility assessment.
