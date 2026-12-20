import logging

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

from .conftest import create

CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
SECRET_MARKER = "SECRET-EXPLODING-MARKER-7f3a"


@pytest.fixture
def raising_app(tmp_path):
    application = create_app(f"sqlite:///{(tmp_path / 'raising.db').as_posix()}")

    @application.get("/test/boom", include_in_schema=False)
    def boom():
        raise RuntimeError(f"{SECRET_MARKER} /internal/secret_path.py")

    return application


def test_unhandled_exception_returns_uniform_500_envelope(raising_app, caplog):
    with caplog.at_level(logging.ERROR, logger="app.main"):
        with TestClient(raising_app, raise_server_exceptions=False) as client:
            response = client.get("/test/boom")
    assert response.status_code == 500
    assert response.headers["content-type"].startswith("application/json")
    assert response.json() == {
        "error": {
            "code": "internal_error",
            "message": "An internal error occurred.",
            "details": None,
        }
    }
    assert SECRET_MARKER not in response.text
    assert "RuntimeError" not in response.text
    assert "Traceback" not in response.text
    assert "secret_path.py" not in response.text
    assert any(
        record.levelno == logging.ERROR
        and record.exc_info
        and "Unhandled exception" in record.getMessage()
        for record in caplog.records
    )


def test_unhandled_exception_500_carries_security_headers_directly(raising_app):
    with TestClient(raising_app, raise_server_exceptions=False) as client:
        response = client.get("/test/boom")
    assert response.status_code == 500
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["content-security-policy"] == CSP


def test_unknown_route_returns_404_envelope(client):
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    error = response.json()["error"]
    assert isinstance(error["code"], str)
    assert isinstance(error["message"], str)
    assert "details" in error


def test_duplicate_doi_returns_exact_duplicate_entry_envelope(client):
    first = create(client, title="First DOI entry", doi="10.1234/dup-case")
    response = client.post(
        "/api/entries",
        json={"title": "Second DOI entry", "doi": "DOI:10.1234/DUP-CASE"},
    )
    assert response.status_code == 409
    message = "DOI or URL already belongs to an existing entry."
    error = response.json()["error"]
    assert error["code"] == "duplicate_entry"
    assert error["message"] == message
    assert error["details"]["code"] == "duplicate_entry"
    assert error["details"]["message"] == message
    assert error["details"]["conflicts"] == [
        {"id": first["id"], "title": "First DOI entry", "matched_fields": ["doi"]}
    ]


def test_oversized_q_returns_validation_error_envelope(client):
    response = client.get("/api/entries", params={"q": "x" * 301})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_application_keeps_debug_mode_disabled(tmp_path):
    application = create_app(f"sqlite:///{(tmp_path / 'debug.db').as_posix()}")
    assert application.debug is False
