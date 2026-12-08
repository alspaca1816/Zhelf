from copy import deepcopy
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.schemas import Backup
from .conftest import create


def test_export_round_trip_and_duplicates(client, areas, tmp_path):
    original = create(client, title='Round trip', authors=['Author'], areas=[areas['Computer Science'], areas['Biology and Ecology']], notes='Notes', doi='10.1234/round', url='https://example.com/round', publication_year=2025, priority=4)
    response = client.get('/api/export')
    assert response.status_code == 200
    assert 'attachment' in response.headers['content-disposition']
    backup = response.json()
    assert backup['schema_version'] == 1
    assert backup['entries'][0]['areas'] == [area['id'] for area in original['areas']]
    assert len(Backup.model_validate(backup).entries) == 1
    with TestClient(create_app(f"sqlite:///{(tmp_path / 'restore.db').as_posix()}")) as restored:
        imported = restored.post('/api/import', json=backup)
        assert imported.status_code == 200, imported.text
        assert imported.json()['imported'] == 1
        assert imported.json()['skipped'] == 0
        assert restored.get(f"/api/entries/{original['id']}").json() == original
        duplicate = restored.post('/api/import', json=backup).json()
        assert (duplicate['imported'], duplicate['skipped'], duplicate['rejected']) == (0, 1, 0)
        assert duplicate['skipped_entries'][0]['conflicts'][0]['id'] == original['id']


def test_import_area_remapping_and_internal_duplicates(client):
    backup = client.get('/api/export').json()
    backup['areas'] = [{'id': 999, 'name': '  computer science  '}, {'id': 1000, 'name': 'New Discipline'}]
    now = backup['exported_at']
    base = {'title': 'Imported', 'id': str(uuid4()), 'created_at': now, 'updated_at': now, 'doi': 'DOI:10.1234/imported', 'areas': [999, 1000]}
    backup['entries'] = [base, dict(base, id=str(uuid4()), title='Repeated DOI')]
    result = client.post('/api/import', json=backup)
    assert result.status_code == 200, result.text
    assert (result.json()['imported'], result.json()['skipped']) == (1, 1)
    entry = client.get('/api/entries').json()['items'][0]
    assert {area['name'] for area in entry['areas']} == {'Computer Science', 'New Discipline'}
    assert len(client.get('/api/areas').json()) == 9


@pytest.mark.parametrize('mutation', ['version', 'missing', 'bad_entry', 'reference', 'duplicate_area', 'duplicate_id', 'timestamp'])
def test_invalid_import_no_partial_changes(client, mutation):
    entry = create(client, title='Existing')
    before = client.get('/api/export').json()
    backup = deepcopy(before)
    backup['areas'].append({'id': 999, 'name': 'Must not be created'})
    fresh = dict(backup['entries'][0], id=str(uuid4()), title='Must not be imported', areas=[999])
    backup['entries'] = [fresh, dict(fresh, id=str(uuid4()), title='Second')]
    if mutation == 'version': backup['schema_version'] = 99
    if mutation == 'missing': del backup['entries']
    if mutation == 'bad_entry': backup['entries'][1]['priority'] = 8
    if mutation == 'reference': backup['entries'][1]['areas'] = [123456]
    if mutation == 'duplicate_area': backup['areas'].append({'id': 998, 'name': 'computer science'})
    if mutation == 'duplicate_id': backup['entries'][1]['id'] = fresh['id']
    if mutation == 'timestamp': backup['entries'][1]['updated_at'] = '2025-01-01T00:00:00'
    response = client.post('/api/import', json=backup)
    assert response.status_code == 422, response.text
    after = client.get('/api/export').json()
    assert after['entries'] == before['entries']
    assert after['areas'] == before['areas']


def test_import_runtime_rollback(client, monkeypatch):
    from app.routers import library
    backup = client.get('/api/export').json()
    backup['areas'].append({'id': 999, 'name': 'Rollback area'})
    now = backup['exported_at']
    backup['entries'] = [{'id': str(uuid4()), 'title': title, 'created_at': now, 'updated_at': now, 'areas': [999]} for title in ['First', 'Second']]
    original = library.create_entry
    calls = 0
    def failure(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError('Simulated failure after first insert')
        return original(*args, **kwargs)
    monkeypatch.setattr(library, 'create_entry', failure)
    with pytest.raises(RuntimeError):
        client.post('/api/import', json=backup)
    assert client.get('/api/stats').json()['total_entries'] == 0
    assert len(client.get('/api/areas').json()) == 8


def test_malformed_json(client):
    response = client.post('/api/import', content='{bad', headers={'Content-Type': 'application/json'})
    assert response.status_code == 422
    assert response.json()['error']['code'] == 'validation_error'


def test_persistence_across_restarts(tmp_path):
    url = f"sqlite:///{(tmp_path / 'persistent.db').as_posix()}"
    with TestClient(create_app(url)) as first:
        entry = create(first, title='Persisted')
    with TestClient(create_app(url)) as second:
        assert second.get(f"/api/entries/{entry['id']}").json()['title'] == 'Persisted'
        assert len(second.get('/api/areas').json()) == 8


def test_static_and_openapi(client):
    assert 'The reading room' in client.get('/').text
    assert client.get('/static/app.js').status_code == 200
    assert 'Generated from the live OpenAPI schema' in client.get('/docs').text
    assert client.get('/static/docs.js').status_code == 200
    assert "default-src 'self'" in client.get('/').headers['content-security-policy']
    schema = client.get('/openapi.json').json()
    assert set(schema['paths']['/api/entries/{entry_id}']) == {'get', 'put', 'patch', 'delete'}
