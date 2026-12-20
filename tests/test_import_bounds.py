import json
import socket
import threading
import time

import httpx
import pytest
import uvicorn
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.database import ROOT
from app.main import create_app
from app.routers.library import MAX_IMPORT_BODY_BYTES
from app.schemas import Backup

EXPECTED_413 = {
    "error": {
        "code": "payload_too_large",
        "message": "Request body exceeds the 25 MiB limit.",
        "details": None,
    }
}
EXPECTED_413_BYTES = json.dumps(EXPECTED_413, separators=(",", ":")).encode("utf-8")
CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
ENTRY_ID = "11111111-1111-4111-8111-111111111111"


def padded_backup_body(size: int, *, area_name: str, entry_title: str = "Boundary entry") -> bytes:
    backup = {
        "schema_version": 1,
        "exported_at": "2026-12-19T00:00:00Z",
        "areas": [{"id": 1001, "name": area_name}],
        "entries": [
            {
                "id": ENTRY_ID,
                "title": entry_title,
                "created_at": "2026-12-19T00:00:00Z",
                "updated_at": "2026-12-19T00:00:00Z",
                "areas": [1001],
            }
        ],
    }
    compact = json.dumps(backup, separators=(",", ":")).encode("utf-8")
    assert len(compact) <= size
    body = compact + b" " * (size - len(compact))
    assert len(body) == size
    return body


def assert_schema_valid_boundary(body: bytes, expected_size: int) -> Backup:
    assert len(body) == expected_size
    assert json.loads(body)
    parsed = Backup.model_validate_json(body)
    assert len(parsed.areas) <= 10_000
    assert len(parsed.entries) <= 100_000
    return parsed


def database_state(client) -> tuple[int, int]:
    areas = client.get("/api/areas").json()
    entries = client.get("/api/entries").json()
    return len(areas), entries["total"]


def assert_security_headers(response: httpx.Response) -> None:
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["content-security-policy"] == CSP


@pytest.fixture
def live_server(tmp_path):
    application = create_app(f"sqlite:///{(tmp_path / 'live-import.db').as_posix()}")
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
                raise RuntimeError("Timed out waiting for live server startup")
            time.sleep(0.02)
        with httpx.Client(base_url=base_url, timeout=30.0) as probe:
            assert probe.get("/api/areas").status_code == 200
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=15)
        try:
            sock.close()
        except OSError:
            pass
        assert not thread.is_alive()


def send_chunked(http: httpx.Client, body: bytes, chunk_size: int = 1 << 20) -> httpx.Response:
    def chunks():
        for offset in range(0, len(body), chunk_size):
            yield body[offset:offset + chunk_size]

    request = http.build_request(
        "POST",
        "/api/import",
        content=chunks(),
        headers={"Content-Type": "application/json"},
    )
    assert "content-length" not in request.headers
    assert request.headers["transfer-encoding"] == "chunked"
    return http.send(request)


def test_explicit_content_length_boundary_and_over_limit(client):
    at_cap = padded_backup_body(MAX_IMPORT_BODY_BYTES, area_name="Boundary Cap Area")
    over_cap = padded_backup_body(MAX_IMPORT_BODY_BYTES + 1, area_name="Boundary Over Area")
    assert_schema_valid_boundary(at_cap, MAX_IMPORT_BODY_BYTES)
    assert_schema_valid_boundary(over_cap, MAX_IMPORT_BODY_BYTES + 1)

    accepted = client.post(
        "/api/import",
        content=at_cap,
        headers={"Content-Type": "application/json", "Content-Length": str(len(at_cap))},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["imported"] == 1
    assert database_state(client) == (9, 1)

    rejected = client.post(
        "/api/import",
        content=over_cap,
        headers={"Content-Type": "application/json", "Content-Length": str(len(over_cap))},
    )
    assert rejected.status_code == 413
    assert rejected.headers["content-type"] == "application/json"
    assert rejected.content == EXPECTED_413_BYTES
    assert rejected.json() == EXPECTED_413
    assert_security_headers(rejected)
    assert database_state(client) == (9, 1)
    assert "Boundary Over Area" not in {area["name"] for area in client.get("/api/areas").json()}


def test_explicit_content_length_below_limit_imports(client):
    body = padded_backup_body(2048, area_name="Small Explicit Area")
    assert_schema_valid_boundary(body, 2048)
    response = client.post(
        "/api/import",
        content=body,
        headers={"Content-Type": "application/json", "Content-Length": str(len(body))},
    )
    assert response.status_code == 200, response.text
    assert response.json()["imported"] == 1
    assert database_state(client) == (9, 1)


def test_chunked_at_cap_live_server_accepts(live_server):
    body = padded_backup_body(MAX_IMPORT_BODY_BYTES, area_name="Chunked Cap Area")
    assert_schema_valid_boundary(body, MAX_IMPORT_BODY_BYTES)
    with httpx.Client(base_url=live_server, timeout=120.0) as http:
        response = send_chunked(http, body)
        assert response.status_code == 200, response.text
        assert response.json()["imported"] == 1
        assert database_state(http) == (9, 1)


def test_chunked_over_cap_live_server_rejects(live_server):
    body = padded_backup_body(MAX_IMPORT_BODY_BYTES + 1, area_name="Chunked Over Area")
    assert_schema_valid_boundary(body, MAX_IMPORT_BODY_BYTES + 1)
    with httpx.Client(base_url=live_server, timeout=120.0) as http:
        before = database_state(http)
        response = send_chunked(http, body)
        assert response.status_code == 413
        assert response.headers["content-type"] == "application/json"
        assert response.content == EXPECTED_413_BYTES
        assert response.json() == EXPECTED_413
        assert_security_headers(response)
        assert database_state(http) == before
        assert "Chunked Over Area" not in {area["name"] for area in http.get("/api/areas").json()}


def test_below_cap_invalid_backup_returns_validation_error(client):
    before = database_state(client)
    backup = {
        "schema_version": 1,
        "exported_at": "2026-12-19T00:00:00Z",
        "areas": [{"id": 1, "name": "Known area"}],
        "entries": [
            {
                "id": ENTRY_ID,
                "title": "Bad area reference",
                "created_at": "2026-12-19T00:00:00Z",
                "updated_at": "2026-12-19T00:00:00Z",
                "areas": [999],
            }
        ],
    }
    body = json.dumps(backup).encode("utf-8")
    response = client.post(
        "/api/import",
        content=body,
        headers={"Content-Type": "application/json", "Content-Length": str(len(body))},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert database_state(client) == before


def test_openapi_and_local_docs_preserved(client):
    schema = client.get("/openapi.json").json()
    assert schema["paths"]["/api/import"]["post"]["requestBody"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/Backup"
    }
    docs = client.get("/docs")
    assert docs.status_code == 200
    assert docs.headers["content-type"].startswith("text/html")
    assert "/static/docs.js" in docs.text
    assert "http://" not in docs.text and "https://" not in docs.text
    assert client.get("/static/docs.js").status_code == 200
    assert client.get("/static/styles.css").status_code == 200


def test_non_import_413_keeps_generic_handler_behavior(tmp_path):
    application = create_app(f"sqlite:///{(tmp_path / 'scoped-413.db').as_posix()}")

    @application.get("/api/import", include_in_schema=False)
    def import_get_413():
        raise HTTPException(413, "Content Too Large")

    @application.post("/api/test-other-413", include_in_schema=False)
    def other_post_413():
        raise HTTPException(413, "Content Too Large")

    with TestClient(application) as test_client:
        for method, path in [("GET", "/api/import"), ("POST", "/api/test-other-413")]:
            response = test_client.request(method, path)
            assert response.status_code == 413
            error = response.json()["error"]
            assert error["code"] == "request_error"
            assert error["message"] == "Content Too Large"
            assert error["details"] is None


def test_frontend_guard_expression_and_wording():
    source = (ROOT / "app" / "static" / "app.js").read_text(encoding="utf-8")
    assert "file.size > 25 * 1024 * 1024" in source
    assert "Choose a backup no larger than 25 MiB." in source
    assert "smaller than 25 MB" not in source


def test_readme_documents_import_body_limit():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "no aggregate HTTP body-size limit" not in readme
    assert "25 MiB / 26,214,400 bytes" in readme
    assert "inclusive" in readme
    assert "complete serialized HTTP request body" in readme
    assert "browser rejects files over 25 MiB before parsing" in readme
    assert "HTTP 413" in readme
    assert "before ordinary Pydantic validation completes" in readme
    assert "does not guarantee that every theoretically schema-valid backup is importable" in readme
