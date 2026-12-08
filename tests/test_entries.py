from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from .conftest import create


def test_create_and_read(client, areas):
    entry = create(client, title='  Quantum research  ', authors=[' Ada Lovelace ', '李明'], publication_year=2024, doi='DOI:10.1234/Test', url='HTTPS://EXAMPLE.COM:443/a/?utm_source=x', areas=[areas['Computer Science'], areas['Physics and Astronomy']])
    assert UUID(entry['id'])
    assert entry['title'] == 'Quantum research'
    assert entry['authors'] == ['Ada Lovelace', '李明']
    assert entry['doi'] == '10.1234/test'
    assert entry['url'] == 'https://example.com/a'
    assert {area['name'] for area in entry['areas']} == {'Computer Science', 'Physics and Astronomy'}
    assert entry['created_at'].endswith('Z')
    assert client.get(f"/api/entries/{entry['id']}").json() == entry
    assert client.get('/api/entries').json()['total'] == 1


@pytest.mark.parametrize('payload', [{}, {'title': ''}, {'title': '   '}, {'title': 'x' * 301}, {'title': 'x', 'publication_year': 1599}, {'title': 'x', 'publication_year': 2101}, {'title': 'x', 'priority': 0}, {'title': 'x', 'priority': 6}, {'title': 'x', 'priority': True}, {'title': 'x', 'source_type': 'invalid'}, {'title': 'x', 'reading_status': 'pending'}, {'title': 'x', 'areas': [999]}, {'title': 'x', 'areas': [1, 1]}, {'title': 'x', 'authors': ['']}, {'title': 'x', 'doi': 'bad'}, {'title': 'x', 'url': 'ftp://example.com'}])
def test_invalid_entry(client, payload):
    response = client.post('/api/entries', json=payload)
    assert response.status_code == 422
    assert 'message' in response.json()['error']
    assert client.get('/api/stats').json()['total_entries'] == 0


def test_patch_put_delete(client, areas):
    original = create(client, title='Original', notes='Preserve', areas=[areas['Computer Science']])
    path = f"/api/entries/{original['id']}"
    updated = client.patch(path, json={'title': 'Changed', 'reading_status': 'reading', 'priority': 5}).json()
    assert updated['notes'] == 'Preserve'
    assert updated['priority'] == 5
    assert updated['reading_status'] == 'reading'
    assert updated['updated_at'] >= original['updated_at']
    replaced = client.put(path, json={'title': 'Replacement'}).json()
    assert replaced['notes'] is None
    assert replaced['areas'] == []
    assert replaced['priority'] == 3
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.delete(path).status_code == 404


@pytest.mark.parametrize('field', ['title', 'authors', 'source_type', 'areas', 'reading_status', 'priority'])
def test_patch_rejects_required_null(client, field):
    entry = create(client)
    assert client.patch(f"/api/entries/{entry['id']}", json={field: None}).status_code == 422


def test_database_constraints(client):
    create(client, doi='10.1234/unique')
    with client.app.state.engine.connect() as connection:
        assert connection.execute(text('PRAGMA foreign_keys')).scalar() == 1
        with pytest.raises(IntegrityError):
            connection.execute(text("UPDATE entries SET priority=9"))
        connection.rollback()
        with pytest.raises(IntegrityError):
            connection.execute(text("INSERT INTO entry_areas(entry_id, area_id) VALUES ('missing', 1)"))
        connection.rollback()
        with pytest.raises(IntegrityError):
            connection.execute(text("INSERT INTO entries(id,title,authors,doi,source_type,reading_status,priority,created_at,updated_at) SELECT 'new-id','Duplicate','[]',doi,source_type,reading_status,priority,created_at,updated_at FROM entries"))
        connection.rollback()


def test_invalid_uuid_and_unknown_id(client):
    assert client.get('/api/entries/not-a-uuid').status_code == 422
    assert client.get('/api/entries/00000000-0000-0000-0000-000000000000').status_code == 404
