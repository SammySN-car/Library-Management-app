"""Tests for block/unblock, catalogue search, overdue fines, holds, health and schema upgrades."""
import datetime
import os
import sqlite3
import tempfile

import pytest
from sqlalchemy import create_engine, inspect

from backend.tests.test_api import add_book, login, member
from backend.run import app
from backend.models.models import Book, BorrowRecord, Hold, Users
from backend.utils.db import db
from backend.utils.schema import upgrade_schema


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
    with app.app_context():  # test_api's fixture does not know about holds
        Hold.query.delete()
        db.session.commit()


@pytest.fixture()
def admin(client):
    return login(client, 'ADMIN@gmail.com', 'admin')


def user_id(email):
    with app.app_context():
        return Users.query.filter_by(email_id=email).first().id


def backdate(record_id, days_ago_due):
    with app.app_context():
        r = db.session.get(BorrowRecord, record_id)
        r.due_date = (datetime.date.today() - datetime.timedelta(days=days_ago_due)).isoformat()
        db.session.commit()


def test_health(client):
    assert client.get('/health').get_json() == {'status': 'ok', 'database': 'ok'}


def test_blocked_member_cannot_log_in_or_borrow_but_can_return(client, admin):
    book = add_book(client, admin)
    reader = member(client, 'a@example.com')
    record = client.post('/borrow', headers=reader, json={'book_id': book}).get_json()['record_id']
    uid = user_id('a@example.com')

    assert client.post(f'/admin/members/{uid}/block', headers=admin).status_code == 200
    assert client.post('/login', json={'email_id': 'a@example.com', 'password': 'pw'}).status_code == 403
    assert client.post('/borrow', headers=reader, json={'book_id': book}).status_code == 403
    res = client.post('/admin/issue', headers=admin, json={'book_id': book, 'user_id': uid})
    assert res.status_code == 403
    members = client.get('/admin/members', headers=admin).get_json()['all_users']
    assert members[0]['is_blocked'] is True
    assert client.put(f'/admin/return/{record}', headers=reader).status_code == 200

    assert client.delete(f'/admin/members/{uid}/block', headers=admin).status_code == 200
    assert client.post('/login', json={'email_id': 'a@example.com', 'password': 'pw'}).status_code == 200


def test_only_admins_block_and_only_members_can_be_blocked(client, admin):
    reader = member(client, 'a@example.com')
    uid = user_id('a@example.com')
    with app.app_context():
        admin_id = Users.query.filter_by(role='admin').first().id
    assert client.post(f'/admin/members/{uid}/block', headers=reader).status_code == 403
    assert client.post(f'/admin/members/{admin_id}/block', headers=admin).status_code == 404


def test_catalogue_search_filter_and_pages(client, admin):
    add_book(client, admin)
    add_book(client, admin, isbn='111', title='Emma', author='Jane Austen', genre='Classic')
    add_book(client, admin, isbn='222', title='Persuasion', author='Jane Austen', genre='Classic',
             total_copies=1)

    def books(**params):
        return client.get('/books', headers=admin, query_string=params)

    assert books().get_json()['total'] == 3
    assert [b['title'] for b in books(q='austen').get_json()['all_books']] == ['Emma', 'Persuasion']
    assert books(genre='classic').get_json()['total'] == 2
    assert books(q='100%').get_json()['total'] == 0

    reader = member(client, 'a@example.com')
    persuasion = books(q='Persuasion').get_json()['all_books'][0]['id']
    client.post('/borrow', headers=reader, json={'book_id': persuasion})
    assert books(available='1').get_json()['total'] == 2

    page = books(page=2, per_page=2).get_json()
    assert (page['page'], page['pages'], len(page['all_books'])) == (2, 2, 1)
    assert books(page=0).status_code == 400
    assert books(sort='price; DROP TABLE BOOK').status_code == 400
    assert books(sort='author').get_json()['all_books'][0]['author'] == 'Frank Herbert'


def test_overdue_list_and_pending_fines(client, admin):
    book = add_book(client, admin)
    reader = member(client, 'a@example.com')
    record = client.post('/borrow', headers=reader, json={'book_id': book}).get_json()['record_id']
    assert client.get('/admin/overdue', headers=admin).get_json()['overdue'] == []

    backdate(record, 3)
    body = client.get('/admin/overdue', headers=admin).get_json()
    assert body['total_outstanding'] == 3
    assert body['overdue'][0]['days_late'] == 3 and body['overdue'][0]['email_id'] == 'a@example.com'
    report = client.get('/user/reports', headers=reader).get_json()
    assert (report['overdue_count'], report['pending_fine']) == (1, 3)
    assert client.get('/admin/overdue', headers=reader).status_code == 403

    assert client.put(f'/admin/return/{record}', headers=reader).get_json()['fine_amount'] == 3
    assert client.get('/user/reports', headers=reader).get_json()['pending_fine'] == 0


def test_hold_queue_reserves_returned_copy(client, admin):
    book = add_book(client, admin, total_copies=1)
    first = member(client, 'a@example.com')
    second = member(client, 'b@example.com')
    third = member(client, 'c@example.com')

    assert client.post('/holds', headers=second, json={'book_id': book}).status_code == 409  # still on shelf
    record = client.post('/borrow', headers=first, json={'book_id': book}).get_json()['record_id']
    assert client.post('/holds', headers=first, json={'book_id': book}).status_code == 409  # already has it
    res = client.post('/holds', headers=second, json={'book_id': book})
    assert res.status_code == 201 and res.get_json()['position'] == 1
    assert client.post('/holds', headers=second, json={'book_id': book}).status_code == 409
    assert client.post('/holds', headers=third, json={'book_id': book}).get_json()['position'] == 2

    client.put(f'/admin/return/{record}', headers=first)
    assert client.post('/borrow', headers=third, json={'book_id': book}).status_code == 409
    assert client.post('/borrow', headers=second, json={'book_id': book}).status_code == 201
    holds = client.get('/holds', headers=third).get_json()['holds']
    assert [(h['position'], h['user_id']) for h in holds] == [(1, user_id('c@example.com'))]
    assert len(client.get('/holds', headers=admin).get_json()['holds']) == 1


def test_cancel_hold_owner_or_desk_only(client, admin):
    book = add_book(client, admin, total_copies=1)
    first = member(client, 'a@example.com')
    second = member(client, 'b@example.com')
    client.post('/borrow', headers=first, json={'book_id': book})
    hold = client.post('/holds', headers=second, json={'book_id': book}).get_json()['hold_id']
    assert client.delete(f'/holds/{hold}', headers=first).status_code == 404
    assert client.delete(f'/holds/{hold}', headers=second).status_code == 200
    assert client.delete(f'/holds/{hold}', headers=admin).status_code == 409


def test_blocking_cancels_waiting_holds(client, admin):
    book = add_book(client, admin, total_copies=1)
    first = member(client, 'a@example.com')
    second = member(client, 'b@example.com')
    client.post('/borrow', headers=first, json={'book_id': book})
    client.post('/holds', headers=second, json={'book_id': book})
    client.post(f"/admin/members/{user_id('b@example.com')}/block", headers=admin)
    assert client.get('/holds', headers=admin).get_json()['holds'] == []


def test_upgrade_schema_adds_column_and_indexes_to_old_database():
    path = os.path.join(tempfile.mkdtemp(), 'old.db')
    with sqlite3.connect(path) as con:
        con.executescript("""
            CREATE TABLE USERS (id INTEGER PRIMARY KEY, full_name TEXT, email_id TEXT, password TEXT,
                                address TEXT, pincode INTEGER, role TEXT);
            INSERT INTO USERS VALUES (1, 'A', 'a@x', 'h', 'r', 1, 'user');
            CREATE TABLE BOOK (id INTEGER PRIMARY KEY, genre TEXT);
            CREATE TABLE BORROW_RECORD (id INTEGER PRIMARY KEY, book_id INTEGER, user_id INTEGER,
                                        status TEXT);
            CREATE TABLE HOLD (id INTEGER PRIMARY KEY, book_id INTEGER, status TEXT);
        """)
    engine = create_engine(f'sqlite:///{path}')
    for _ in range(2):  # idempotent
        with engine.begin() as conn:
            upgrade_schema(conn)
    insp = inspect(engine)
    assert 'is_blocked' in {c['name'] for c in insp.get_columns('USERS')}
    indexes = {i['name'] for i in insp.get_indexes('BORROW_RECORD')}
    assert {'ix_borrow_user_status', 'ix_borrow_book_status'} <= indexes
    with engine.connect() as conn:
        assert conn.exec_driver_sql('SELECT is_blocked FROM USERS').scalar() == 0
    engine.dispose()
