import os
import socket
import threading
import time

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from app.main import create_app
from app.models import INITIAL_AREAS

REQUIRED_UI_NODE_IDS = (
    "tests/test_ui.py::test_entry_creation",
    "tests/test_ui.py::test_duplicate_conflict_feedback",
    "tests/test_ui.py::test_search_and_filter",
    "tests/test_ui.py::test_delete_confirmation",
    "tests/test_ui.py::test_import_export_round_trip",
    "tests/test_ui.py::test_docs_page_renders_locally",
)

_GATE = {"collected": set(), "reports": {}, "collection_reports": []}


def _require_ui() -> bool:
    return os.environ.get("RESEARCHSHELF_REQUIRE_UI") == "1"


def _ui_unavailable(message: str, required: bool) -> None:
    if required:
        pytest.fail(message)
    pytest.skip(message)


def pytest_configure(config):
    _GATE["collected"] = set()
    _GATE["reports"] = {}
    _GATE["collection_reports"] = []


def pytest_collection_modifyitems(session, config, items):
    for item in items:
        if item.nodeid in REQUIRED_UI_NODE_IDS:
            _GATE["collected"].add(item.nodeid)


def pytest_collectreport(report):
    _GATE["collection_reports"].append((report.nodeid, report.outcome))


def pytest_runtest_logreport(report):
    if report.nodeid in REQUIRED_UI_NODE_IDS:
        _GATE["reports"].setdefault(report.nodeid, {})[report.when] = report.outcome


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed:
        item._rs_ui_call_failed = True


def _gate_problems() -> list[str]:
    problems = []
    for nodeid in REQUIRED_UI_NODE_IDS:
        if nodeid not in _GATE["collected"]:
            problems.append(f"required UI test was not collected: {nodeid}")
            continue
        reports = _GATE["reports"].get(nodeid, {})
        call = reports.get("call")
        if call is None:
            problems.append(f"required UI test has no call-phase report: {nodeid}")
        elif call != "passed":
            problems.append(f"required UI test call phase outcome was {call!r}: {nodeid}")
        for when in ("setup", "call", "teardown"):
            if reports.get(when) == "skipped":
                problems.append(f"required UI test was skipped during {when}: {nodeid}")
    return problems


def pytest_sessionfinish(session, exitstatus):
    if not _require_ui():
        return
    problems = _gate_problems()
    if not problems:
        return
    terminal = session.config.pluginmanager.getplugin("terminalreporter")
    if terminal is not None:
        terminal.write_line("")
        terminal.write_line("RESEARCHSHELF_REQUIRE_UI=1 fail-closed gate failed:")
        for problem in problems:
            terminal.write_line(f"  - {problem}")
    if session.exitstatus == 0:
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


@pytest.fixture
def client(tmp_path):
    application = create_app(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    with TestClient(application) as instance:
        yield instance


@pytest.fixture
def areas(client):
    return {area["name"]: area["id"] for area in client.get('/api/areas').json()}


def create(client, **overrides):
    payload = {"title": "A research entry", **overrides}
    response = client.post('/api/entries', json=payload)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture(scope="session")
def browser():
    required = _require_ui()
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:  # pragma: no cover - exercised by negative runs
        _ui_unavailable(f"Playwright is unavailable: {exc!r}", required)

    playwright = None
    launched = None
    try:
        playwright = sync_playwright().start()
        launched = playwright.chromium.launch(headless=True)
    except Exception as exc:  # pragma: no cover - exercised by negative runs
        if launched is not None:
            launched.close()
        if playwright is not None:
            playwright.stop()
        _ui_unavailable(f"Chromium is unavailable: {exc!r}", required)

    try:
        yield launched
    finally:
        launched.close()
        playwright.stop()


@pytest.fixture
def ui_server(tmp_path):
    database_path = tmp_path / "ui.db"
    application = create_app(database_url=f"sqlite:///{database_path.as_posix()}")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(128)
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(application, log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 15
        while not server.started:
            if not thread.is_alive():
                raise RuntimeError("Uvicorn server thread exited before startup")
            if time.monotonic() > deadline:
                raise RuntimeError("Timed out waiting for UI server startup")
            time.sleep(0.02)
        with httpx.Client(base_url=base_url, timeout=15.0) as client:
            areas_response = client.get("/api/areas")
            entries_response = client.get("/api/entries")
            assert areas_response.status_code == 200
            assert entries_response.status_code == 200
            assert sorted(area["name"] for area in areas_response.json()) == sorted(INITIAL_AREAS)
            assert entries_response.json()["total"] == 0
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=15)
        try:
            sock.close()
        except OSError:
            pass
        assert not thread.is_alive()


@pytest.fixture
def page(browser, ui_server, tmp_path, request):
    context = browser.new_context()
    context.tracing.start(screenshots=True, sources=True)
    page = context.new_page()
    try:
        yield page
    finally:
        if getattr(request.node, "_rs_ui_call_failed", False):
            artifact_dir = tmp_path / "ui-artifacts"
            artifact_dir.mkdir(parents=True, exist_ok=True)
            try:
                page.screenshot(path=str(artifact_dir / "failure.png"), full_page=True)
            except Exception as exc:  # pragma: no cover - diagnostic only
                print(f"UI failure screenshot could not be saved: {exc!r}")
            try:
                context.tracing.stop(path=str(artifact_dir / "trace.zip"))
            except Exception as exc:  # pragma: no cover - diagnostic only
                print(f"UI failure trace could not be saved: {exc!r}")
            print(f"UI failure artifacts: {artifact_dir}")
        else:
            context.tracing.stop()
        context.close()
