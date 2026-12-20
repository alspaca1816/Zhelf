"""Browser regression coverage for the six RS-013 workflows.

Playwright is imported lazily through fixtures so that a machine without the
browser stack can still run the backend suite with explicit skips.  Required
mode (``RESEARCHSHELF_REQUIRE_UI=1``) turns those skips into hard failures in
``tests/conftest.py``.
"""
import json
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

import httpx
import pytest


@pytest.fixture
def expect(page):
    from playwright.sync_api import expect as playwright_expect

    return playwright_expect


def create_entry(base_url, **overrides):
    payload = {"title": "API setup entry", **overrides}
    with httpx.Client(base_url=base_url, timeout=15.0) as client:
        response = client.post("/api/entries", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def area_map(base_url):
    with httpx.Client(base_url=base_url, timeout=15.0) as client:
        response = client.get("/api/areas")
    assert response.status_code == 200, response.text
    return {area["name"]: area["id"] for area in response.json()}


def total_entries(base_url):
    with httpx.Client(base_url=base_url, timeout=15.0) as client:
        response = client.get("/api/entries")
    assert response.status_code == 200, response.text
    return response.json()["total"]


def test_entry_creation(page, ui_server, expect):
    page.goto(f"{ui_server}/")
    expect(page.locator("#entry-list")).to_contain_text("No entries on this shelf yet", timeout=15000)
    expect(page.locator("#form-areas input[name=area]")).to_have_count(8)

    page.locator("#new-entry").click()
    expect(page.locator("#entry-dialog")).to_be_visible()
    page.locator("#entry-form input[name=title]").fill("Browser Created Entry")
    page.locator("#entry-form textarea[name=authors]").fill("Ada Lovelace\nAlan Turing")
    page.locator("#entry-form input[name=publication_year]").fill("1843")
    page.locator("#entry-form input[name=doi]").fill("10.1000/browser-created")
    page.locator("#entry-form textarea[name=abstract]").fill("Created through the browser form.")
    page.locator("#form-areas label", has_text="Computer Science").locator("input[name=area]").check()
    page.locator("#save-entry").click()

    expect(page.locator("#entry-dialog")).to_be_hidden()
    expect(page.locator("#entry-list .entry-title", has_text="Browser Created Entry")).to_be_visible()
    expect(page.locator("#entry-list .entry-card .tag", has_text="Computer Science")).to_be_visible()
    expect(page.locator("#result-count")).to_have_text("1 entry")
    expect(page.locator("#notice")).to_contain_text("Research added to your shelf.")
    assert total_entries(ui_server) == 1


def test_duplicate_conflict_feedback(page, ui_server, expect):
    create_entry(ui_server, title="Existing Duplicate Target", doi="10.1000/duplicate-target")
    page.goto(f"{ui_server}/")
    expect(page.locator("#entry-list .entry-title", has_text="Existing Duplicate Target")).to_be_visible()

    page.locator("#new-entry").click()
    page.locator("#entry-form input[name=title]").fill("Second Duplicate Attempt")
    page.locator("#entry-form input[name=doi]").fill("10.1000/duplicate-target")
    page.locator("#save-entry").click()

    form_error = page.locator("#form-error")
    expect(form_error).to_be_visible()
    expect(form_error).to_contain_text("DOI or URL already belongs to an existing entry.")
    expect(form_error).to_contain_text("matches doi")
    expect(page.locator("#entry-dialog")).to_be_visible()
    expect(page.locator("#entry-list .entry-title")).to_have_count(1)
    expect(page.locator("#entry-list")).not_to_contain_text("Second Duplicate Attempt")
    assert total_entries(ui_server) == 1


def test_search_and_filter(page, ui_server, expect):
    areas = area_map(ui_server)
    create_entry(
        ui_server,
        title="Quantum Search Alpha",
        publication_year=2020,
        reading_status="read",
        areas=[areas["Computer Science"]],
    )
    create_entry(
        ui_server,
        title="Biology Field Notes",
        publication_year=2010,
        reading_status="unread",
        areas=[areas["Biology and Ecology"]],
    )
    create_entry(
        ui_server,
        title="Quantum Search Beta",
        publication_year=2021,
        reading_status="unread",
        areas=[areas["Computer Science"]],
    )

    page.goto(f"{ui_server}/")
    expect(page.locator("#entry-list .entry-title")).to_have_count(3, timeout=15000)

    page.locator("#search").fill("Quantum")
    page.locator("#filters button[type=submit]").click()
    expect(page.locator("#entry-list .entry-title")).to_have_count(2)
    expect(page.locator("#entry-list")).to_contain_text("Quantum Search Alpha")
    expect(page.locator("#entry-list")).to_contain_text("Quantum Search Beta")
    expect(page.locator("#entry-list")).not_to_contain_text("Biology Field Notes")

    page.locator("#clear-filters").click()
    expect(page.locator("#entry-list .entry-title")).to_have_count(3)

    page.locator("#filter-status").select_option("read")
    expect(page.locator("#entry-list .entry-title")).to_have_count(1)
    expect(page.locator("#entry-list")).to_contain_text("Quantum Search Alpha")

    page.locator("#filter-status").select_option("")
    expect(page.locator("#entry-list .entry-title")).to_have_count(3)

    page.locator("#filter-area").select_option(label="Biology and Ecology")
    expect(page.locator("#entry-list .entry-title")).to_have_count(1)
    expect(page.locator("#entry-list")).to_contain_text("Biology Field Notes")

    page.locator("#filter-area").select_option("")
    page.locator("#year-from").fill("2015")
    page.locator("#year-from").dispatch_event("change")
    expect(page.locator("#entry-list .entry-title")).to_have_count(2)
    expect(page.locator("#entry-list")).not_to_contain_text("Biology Field Notes")


def test_delete_confirmation(page, ui_server, expect):
    created = create_entry(ui_server, title="Delete Me Entry")
    page.goto(f"{ui_server}/")
    expect(page.locator("#entry-list .entry-title", has_text="Delete Me Entry")).to_be_visible()

    page.locator("#entry-list .entry-title", has_text="Delete Me Entry").click()
    expect(page.locator("#detail-dialog")).to_be_visible()
    expect(page.locator("#detail-content")).to_contain_text("Delete Me Entry")

    page.locator("#detail-delete").click()
    expect(page.locator("#confirm-dialog")).to_be_visible()
    expect(page.locator("#confirm-message")).to_contain_text("Delete Me Entry")
    page.locator("#cancel-delete").click()
    expect(page.locator("#confirm-dialog")).to_be_hidden()
    expect(page.locator("#detail-dialog")).to_be_visible()
    assert total_entries(ui_server) == 1

    page.locator("#detail-delete").click()
    expect(page.locator("#confirm-dialog")).to_be_visible()
    page.locator("#confirm-delete").click()
    expect(page.locator("#confirm-dialog")).to_be_hidden()
    expect(page.locator("#detail-dialog")).to_be_hidden()
    expect(page.locator("#entry-list")).to_contain_text("No entries on this shelf yet")
    expect(page.locator("#result-count")).to_have_text("0 entries")
    expect(page.locator("#notice")).to_contain_text("Research entry deleted.")
    assert total_entries(ui_server) == 0
    with httpx.Client(base_url=ui_server, timeout=15.0) as client:
        assert client.get(f"/api/entries/{created['id']}").status_code == 404


def test_import_export_round_trip(page, ui_server, expect):
    first_id = str(uuid4())
    second_id = str(uuid4())
    backup = {
        "schema_version": 1,
        "exported_at": "2026-12-20T00:00:00+00:00",
        "areas": [
            {"id": 501, "name": "Browser Import Area"},
            {"id": 502, "name": "Shared Import Area"},
        ],
        "entries": [
            {
                "id": first_id,
                "title": "Imported Round Trip One",
                "authors": ["Grace Hopper"],
                "publication_year": 1952,
                "doi": "10.1000/import-one",
                "url": None,
                "source_type": "journal_article",
                "areas": [501, 502],
                "abstract": "Imported abstract one",
                "notes": "Imported notes one",
                "reading_status": "read",
                "priority": 4,
                "created_at": "2026-12-20T00:00:00+00:00",
                "updated_at": "2026-12-20T00:00:00+00:00",
            },
            {
                "id": second_id,
                "title": "Imported Round Trip Two",
                "authors": ["Katherine Johnson"],
                "publication_year": 1960,
                "doi": None,
                "url": "https://example.org/import-two",
                "source_type": "technical_report",
                "areas": [502],
                "abstract": None,
                "notes": "Second imported notes",
                "reading_status": "unread",
                "priority": 2,
                "created_at": "2026-12-20T01:00:00+00:00",
                "updated_at": "2026-12-20T01:00:00+00:00",
            },
        ],
    }

    page.goto(f"{ui_server}/")
    expect(page.locator("#entry-list")).to_contain_text("No entries on this shelf yet", timeout=15000)
    page.locator("#import-file").set_input_files(
        {
            "name": "round-trip.json",
            "mimeType": "application/json",
            "buffer": json.dumps(backup).encode("utf-8"),
        }
    )
    page.locator("#import-button").click()
    expect(page.locator("#import-result")).to_contain_text("2 imported · 0 skipped · 0 rejected.", timeout=15000)
    expect(page.locator("#entry-list .entry-title")).to_have_count(2)
    expect(page.locator("#entry-list")).to_contain_text("Imported Round Trip One")
    expect(page.locator("#entry-list")).to_contain_text("Imported Round Trip Two")

    with page.expect_download() as download_info:
        page.locator("#export-button").click()
    download = download_info.value
    assert download.suggested_filename.startswith("researchshelf-")
    exported = json.loads(Path(download.path()).read_text(encoding="utf-8"))

    assert exported["schema_version"] == 1
    area_names = {area["id"]: area["name"] for area in exported["areas"]}
    assert {"Browser Import Area", "Shared Import Area"}.issubset(set(area_names.values()))
    by_title = {entry["title"]: entry for entry in exported["entries"]}
    assert set(by_title) == {"Imported Round Trip One", "Imported Round Trip Two"}

    first = by_title["Imported Round Trip One"]
    assert first["id"] == first_id
    assert first["authors"] == ["Grace Hopper"]
    assert first["publication_year"] == 1952
    assert first["doi"] == "10.1000/import-one"
    assert first["reading_status"] == "read"
    assert first["priority"] == 4
    assert first["abstract"] == "Imported abstract one"
    assert first["notes"] == "Imported notes one"
    assert {area_names[area_id] for area_id in first["areas"]} == {"Browser Import Area", "Shared Import Area"}

    second = by_title["Imported Round Trip Two"]
    assert second["id"] == second_id
    assert second["url"] == "https://example.org/import-two"
    assert second["source_type"] == "technical_report"
    assert {area_names[area_id] for area_id in second["areas"]} == {"Shared Import Area"}


def test_docs_page_renders_locally(page, ui_server, expect):
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    page.goto(f"{ui_server}/docs")
    expect(page.locator("h1")).to_have_text("ResearchShelf API")
    expect(page.locator("#api-reference section").first).to_be_visible(timeout=15000)
    expect(page.locator("#api-schemas details").first).to_be_visible()

    assert any(url.endswith("/openapi.json") for url in requests)
    origin = urlparse(ui_server).netloc
    external = [
        url
        for url in requests
        if urlparse(url).scheme in {"http", "https"} and urlparse(url).netloc != origin
    ]
    assert external == []
