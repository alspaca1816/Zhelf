"""Local-size fixture; assert bounded page responses and SQL query count."""
from time import perf_counter

from sqlalchemy import event

from app.models import Area, Entry


def test_thousand_entries_database_pagination(client):
    with client.app.state.session_factory.begin() as db:
        area = db.get(Area, 1)
        db.add_all([Entry(title=f'Research {index:04d}', authors=['Scale Author'], source_type='preprint', reading_status='reading' if index % 2 else 'unread', priority=index % 5 + 1, publication_year=2020 + index % 5, areas=[area]) for index in range(1000)])
    statements = []
    def track(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement)
    event.listen(client.app.state.engine, 'before_cursor_execute', track)
    start = perf_counter()
    response = client.get('/api/entries', params={'sort': 'title', 'order': 'asc', 'page': 40, 'page_size': 12})
    elapsed = perf_counter() - start
    event.remove(client.app.state.engine, 'before_cursor_execute', track)
    assert response.status_code == 200
    page = response.json()
    assert (page['total'], page['pages'], len(page['items'])) == (1000, 84, 12)
    assert page['items'][0]['title'] == 'Research 0468'
    assert page['items'][-1]['title'] == 'Research 0479'
    assert len(statements) == 3
    filtered = client.get('/api/entries', params={'q': 'Scale Author', 'reading_status': 'reading', 'year_from': 2022, 'year_to': 2022, 'area_id': 1}).json()
    assert filtered['total'] == 100
    assert len(filtered['items']) == 12
    stats = client.get('/api/stats').json()
    assert stats['total_entries'] == 1000
    assert stats['by_reading_status']['reading'] == 500
    assert stats['average_priority'] == 3.0
    print(f'1000 entries: page 40 returned 12 records with {len(statements)} SQL statements in {elapsed * 1000:.1f} ms')
