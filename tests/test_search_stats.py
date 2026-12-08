import pytest

from .conftest import create


@pytest.fixture
def collection(client, areas):
    return [
        create(client, title='Alpha climate', authors=['Ada'], notes='tensor methods', publication_year=2020, areas=[areas['Computer Science'], areas['Energy and Climate']], reading_status='reading', source_type='preprint', priority=5),
        create(client, title='Beta', authors=['Climate Author'], publication_year=2022, areas=[areas['Computer Science']], reading_status='read', source_type='book', priority=1, url='https://example.com/b'),
        create(client, title='Gamma', abstract='CLIMATE modeling', publication_year=2018, areas=[areas['Physics and Astronomy']], reading_status='reading', source_type='preprint', priority=3),
        create(client, title='Delta', notes='Climate 100%_literal', reading_status='archived', priority=3),
    ]


def titles(client, **params):
    response = client.get('/api/entries', params=params)
    assert response.status_code == 200, response.text
    return [entry['title'] for entry in response.json()['items']]


def test_search_all_fields_and_literal_wildcards(client, collection):
    assert set(titles(client, q='climate')) == {'Alpha climate', 'Beta', 'Gamma', 'Delta'}
    assert titles(client, q='tensor') == ['Alpha climate']
    assert titles(client, q='100%_') == ['Delta']
    assert titles(client, q='no result') == []


def test_filters_intersect(client, areas, collection):
    assert set(titles(client, area_id=areas['Computer Science'])) == {'Alpha climate', 'Beta'}
    assert set(titles(client, reading_status='reading')) == {'Alpha climate', 'Gamma'}
    assert titles(client, source_type='book') == ['Beta']
    assert set(titles(client, year_from=2020, year_to=2022)) == {'Alpha climate', 'Beta'}
    assert titles(client, q='climate', area_id=areas['Computer Science'], reading_status='reading', source_type='preprint', year_from=2019, year_to=2021) == ['Alpha climate']
    assert titles(client, q='climate', area_id=areas['Computer Science'], reading_status='archived') == []


def test_sort_pagination(client, collection):
    assert titles(client, sort='title', order='asc') == ['Alpha climate', 'Beta', 'Delta', 'Gamma']
    assert titles(client, sort='title', order='desc') == ['Gamma', 'Delta', 'Beta', 'Alpha climate']
    assert titles(client, sort='publication_year', order='desc') == ['Beta', 'Alpha climate', 'Gamma', 'Delta']
    expected = sorted(collection, key=lambda entry: (entry['priority'], entry['id']))
    first = client.get('/api/entries', params={'sort': 'priority', 'order': 'asc', 'page_size': 2}).json()
    second = client.get('/api/entries', params={'sort': 'priority', 'order': 'asc', 'page_size': 2, 'page': 2}).json()
    assert [entry['id'] for entry in first['items'] + second['items']] == [entry['id'] for entry in expected]
    assert (first['total'], first['pages']) == (4, 2)
    assert titles(client, page=9) == []


@pytest.mark.parametrize('params', [{'sort': 'DROP TABLE entries'}, {'order': 'random'}, {'page': 0}, {'page_size': 101}, {'page_size': 0}, {'area_id': -1}, {'reading_status': 'wrong'}, {'source_type': 'wrong'}, {'year_from': 1500}, {'year_from': 2024, 'year_to': 2020}])
def test_invalid_queries(client, params):
    assert client.get('/api/entries', params=params).status_code == 422


def test_statistics_lifecycle(client, areas, collection):
    stats = client.get('/api/stats').json()
    assert stats['total_entries'] == 4
    assert stats['by_reading_status'] == {'unread': 0, 'reading': 2, 'read': 1, 'archived': 1}
    assert stats['by_source_type']['preprint'] == 2
    assert stats['by_source_type']['book'] == 1
    assert stats['average_priority'] == 3.0
    assert stats['without_doi_or_url'] == 3
    assert {area['name']: area['count'] for area in stats['by_area']}['Computer Science'] == 2
    path = f"/api/entries/{collection[0]['id']}"
    assert client.patch(path, json={'reading_status': 'read', 'priority': 1, 'areas': [], 'doi': '10.1234/stat'}).status_code == 200
    stats = client.get('/api/stats').json()
    assert stats['average_priority'] == 2.0
    assert stats['by_reading_status']['read'] == 2
    assert stats['without_doi_or_url'] == 2
    assert next(area['count'] for area in stats['by_area'] if area['name'] == 'Computer Science') == 1
    assert client.delete(path).status_code == 204
    stats = client.get('/api/stats').json()
    assert stats['total_entries'] == 3
    assert stats['average_priority'] == 2.33
    assert stats['by_reading_status']['reading'] == 1


def test_empty_statistics(client):
    stats = client.get('/api/stats').json()
    assert stats['total_entries'] == 0
    assert stats['average_priority'] is None
    assert stats['without_doi_or_url'] == 0
    assert len(stats['by_area']) == 8
    assert all(area['count'] == 0 for area in stats['by_area'])
