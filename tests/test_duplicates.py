import pytest

from .conftest import create


@pytest.mark.parametrize(('field', 'initial', 'duplicate'), [('doi', '10.1234/a', 'https://doi.org/10.1234/A'), ('url', 'https://EXAMPLE.com:443/Path/', 'https://example.com/Path?utm_source=x#top')])
def test_duplicate_creation(client, field, initial, duplicate):
    first = create(client, title='Existing record', **{field: initial})
    response = client.post('/api/entries', json={'title': 'Duplicate', field: duplicate})
    assert response.status_code == 409
    body = response.json()['error']
    assert body['code'] == 'duplicate_entry'
    assert body['details']['conflicts'] == [{'id': first['id'], 'title': 'Existing record', 'matched_fields': [field]}]
    assert client.get('/api/stats').json()['total_entries'] == 1


@pytest.mark.parametrize('method', ['put', 'patch'])
def test_update_duplicate_and_self(client, method):
    first = create(client, title='One', doi='10.1234/a', url='https://example.com/a')
    second = create(client, title='Two', doi='10.1234/b', url='https://example.com/b')
    path = f"/api/entries/{second['id']}"
    assert getattr(client, method)(path, json={'title': 'Two', 'doi': 'DOI:10.1234/A'}).status_code == 409
    assert getattr(client, method)(path, json={'title': 'Two', 'url': 'https://example.com/a/'}).status_code == 409
    response = getattr(client, method)(path, json={'title': 'Two revised', 'doi': second['doi'], 'url': second['url']})
    assert response.status_code == 200
    assert response.json()['doi'] == second['doi']
    assert client.get(f"/api/entries/{first['id']}").json()['title'] == 'One'


def test_split_record_conflicts(client):
    first = create(client, title='DOI owner', doi='10.1234/owner')
    second = create(client, title='URL owner', url='https://example.com/owner')
    third = create(client, title='Update target')
    payload = {'title': 'Conflicting', 'doi': first['doi'], 'url': second['url']}
    for response in [client.post('/api/entries', json=payload), client.patch(f"/api/entries/{third['id']}", json=payload)]:
        assert response.status_code == 409
        conflicts = response.json()['error']['details']['conflicts']
        assert {item['id']: item['matched_fields'] for item in conflicts} == {first['id']: ['doi'], second['id']: ['url']}
    assert client.get(f"/api/entries/{third['id']}").json()['title'] == 'Update target'
