"""Regression tests for failure modes found in review: bad request bodies, stale tokens, races,
N+1 queries, report dates and catalogue ordering."""
import datetime

import pytest
from sqlalchemy import event
from sqlalchemy.orm.attributes import set_committed_value

from backend.tests.test_api import add_book, login, member
from backend.run import app
from backend.models.models import Book, BorrowRecord, Hold, Users
from backend.utils.db import db


@pytest.fixture()
def client():
    app.config['TESTING'] = True
    with app.app_context():
        Hold.query.delete()
        BorrowRecord.query.delete()
        Book.query.delete()
        Users.query.filter(Users.role == 'user').delete()
        db.session.commit()
    yield app.test_client()
    with app.app_context():
        Hold.query.delete()
        db.session.commit()


@pytest.fixture()
def admin(client):
    return login(client, 'ADMIN@gmail.com', 'admin')


@pytest.mark.parametrize('body', ['null', '[1, 2]', '"text"'])
@pytest.mark.parametrize('path', ['/register', '/login', '/admin/issue'])
def test_non_object_json_body_is_a_400_not_a_500(client, admin, path, body):
    res = client.post(path, headers={**admin, 'Content-Type': 'application/json'}, data=body)
    assert res.status_code == 400, res.get_json()


def test_email_is_case_insensitive_for_signup_and_login(client):
    member(client, 'Reader@Example.com ')
    dup = client.post('/register', json={'full_name': 'R', 'email_id': 'reader@example.COM', 'password': 'x',
                                         'address': 'a', 'pincode': 1})
    assert dup.status_code == 409
    assert client.post('/login', json={'email_id': ' READER@example.com', 'password': 'pw'}).status_code == 200
    assert client.post('/login', json={'email_id': 'admin@gmail.com', 'password': 'admin'}).status_code == 200


def test_pincode_must_be_a_number(client):
    res = client.post('/register', json={'full_name': 'R', 'email_id': 'r@example.com', 'password': 'x',
                                         'address': 'a', 'pincode': 'abc'})
    assert res.status_code == 400


def test_token_for_a_deleted_account_is_a_401_not_a_500(client):
    reader = member(client, 'gone@example.com')
    with app.app_context():
        Users.query.filter_by(email_id='gone@example.com').delete()
        db.session.commit()
    for method, path in [('get', '/borrows'), ('get', '/holds'), ('delete', '/holds/1'), ('put', '/admin/return/1')]:
        res = getattr(client, method)(path, headers=reader)
        assert res.status_code in (401, 404), (path, res.status_code)


def test_last_copy_is_not_lent_twice_when_stock_was_read_stale(client, admin):
    from backend.app.resources.borrow import _lend
    book_id = add_book(client, admin, total_copies=1)
    member(client, 'b@example.com')
    with app.app_context():
        b = Users.query.filter_by(email_id='b@example.com').first().id
        book = db.session.get(Book, book_id)
        assert book.available_copies == 1  # this request read one copy on the shelf...
        with db.engine.begin() as conn:  # ...then a concurrent request lent it
            conn.exec_driver_sql('UPDATE BOOK SET available_copies = 0 WHERE id = ?', (book_id,))
        _, error = _lend(book, b)
        assert error is not None and error[1] == 409
        assert BorrowRecord.query.count() == 0
        assert db.session.get(Book, book_id).available_copies == 0


def test_a_loan_returned_twice_concurrently_restocks_once(client, admin, monkeypatch):
    book_id = add_book(client, admin, total_copies=1)
    reader = member(client, 'a@example.com')
    record = client.post('/borrow', headers=reader, json={'book_id': book_id}).get_json()['record_id']
    assert client.put(f'/admin/return/{record}', headers=admin).status_code == 200

    # The second request loaded the record while it was still open (without dirtying it).
    real_get = db.session.get

    def stale_get(model, ident, *args, **kwargs):
        obj = real_get(model, ident, *args, **kwargs)
        if model is BorrowRecord and obj is not None:
            set_committed_value(obj, 'status', 'issued')
        return obj
    monkeypatch.setattr(db.session, 'get', stale_get, raising=False)
    assert client.put(f'/admin/return/{record}', headers=admin).status_code == 409
    monkeypatch.undo()
    with app.app_context():
        assert db.session.get(Book, book_id).available_copies == 1


def test_admin_report_and_overdue_list_use_the_same_calendar_date(client, admin, monkeypatch):
    from backend.app.resources import borrow
    book_id = add_book(client, admin)
    reader = member(client, 'a@example.com')
    client.post('/borrow', headers=reader, json={'book_id': book_id})
    # Pretend it is the local morning after the due date while UTC is still on the due date.
    due = datetime.date.fromisoformat(client.get('/borrows', headers=admin).get_json()['all_records'][0]['due_date'])
    monkeypatch.setattr(borrow, 'today', lambda: due + datetime.timedelta(days=1))
    overdue = client.get('/admin/overdue', headers=admin).get_json()['overdue']
    report = client.get('/admin/reports', headers=admin).get_json()['overdue_list']
    assert [o['id'] for o in overdue] == [r['id'] for r in report] != []
    assert report[0]['days_late'] == overdue[0]['days_late'] == 1


def count_selects(client, headers, path):
    statements = []

    def record(conn, cursor, statement, *args):
        if statement.lstrip().upper().startswith('SELECT'):
            statements.append(statement)
    with app.app_context():
        engine = db.engine
    event.listen(engine, 'before_cursor_execute', record)
    try:
        assert client.get(path, headers=headers).status_code == 200
    finally:
        event.remove(engine, 'before_cursor_execute', record)
    return len(statements)


def test_loan_and_hold_lists_use_a_fixed_number_of_queries(client, admin):
    def grow(n):
        for i in range(n):
            book = add_book(client, admin, isbn=f'isbn-{n}-{i}', title=f'T{n}{i}', total_copies=1)
            reader = member(client, f'r{n}-{i}@example.com')
            waiter = member(client, f'w{n}-{i}@example.com')
            record = client.post('/borrow', headers=reader, json={'book_id': book}).get_json()['record_id']
            client.post('/holds', headers=waiter, json={'book_id': book})
            backdate_due(record)

    grow(1)
    small = {p: count_selects(client, admin, p) for p in ('/borrows', '/holds', '/admin/overdue')}
    grow(4)
    large = {p: count_selects(client, admin, p) for p in ('/borrows', '/holds', '/admin/overdue')}
    assert large == small


def backdate_due(record_id):
    with app.app_context():
        r = db.session.get(BorrowRecord, record_id)
        r.due_date = '2000-01-01'
        db.session.commit()


def test_catalogue_sort_ignores_case_and_pages_do_not_overlap(client, admin):
    for i, title in enumerate(['zebra', 'Apple', 'banana', 'Same', 'Same', 'Same', 'Same']):
        add_book(client, admin, isbn=f'sort-{i}', title=title)
    titles = [b['title'] for b in client.get('/books', headers=admin).get_json()['all_books']]
    assert titles[:3] == ['Apple', 'banana', 'Same']
    ids = []
    for page in (1, 2, 3, 4):
        res = client.get('/books', headers=admin, query_string={'page': page, 'per_page': 2}).get_json()
        ids += [b['id'] for b in res['all_books']]
    assert len(ids) == len(set(ids)) == 7
