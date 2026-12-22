"""API regression tests. Run from the repository root: python -m pytest backend/tests"""
import os
import tempfile

import pytest

os.environ['LIBRARY_DB_PATH'] = os.path.join(tempfile.mkdtemp(), 'test.db')

from backend.run import app  # noqa: E402  (needs the env var first)
from backend.models.models import Book, BorrowRecord, Users  # noqa: E402
from backend.utils.db import db  # noqa: E402


@pytest.fixture()
def client():
    app.config['TESTING'] = True
    with app.app_context():
        BorrowRecord.query.delete()
        Book.query.delete()
        Users.query.filter(Users.role == 'user').delete()
        db.session.commit()
    return app.test_client()


def login(client, email, password):
    token = client.post('/login', json={'email_id': email, 'password': password}).get_json()['token']
    return {'Authorization': f'Bearer {token}'}


def member(client, email):
    res = client.post('/register', json={'full_name': email.split('@')[0], 'email_id': email,
                                         'password': 'pw',
                                         'address': '1 Road', 'pincode': 400001})
    assert res.status_code == 201, res.get_json()
    return login(client, email, 'pw')


@pytest.fixture()
def admin(client):
    return login(client, 'ADMIN@gmail.com', 'admin')


BOOK = {'title': 'Dune', 'author': 'Frank Herbert', 'isbn': '9780441013593', 'genre': 'Sci-fi',
        'total_copies': 2, 'price': 10}


def add_book(client, admin, **changes):
    assert client.post('/admin/book', headers=admin, json={**BOOK, **changes}).status_code == 201
    return client.get('/books', headers=admin).get_json()['all_books'][-1]['id']


def test_only_the_borrower_or_the_desk_can_return(client, admin):
    book = add_book(client, admin)
    owner = member(client, 'a@example.com')
    other = member(client, 'b@example.com')
    record = client.post('/borrow', headers=owner, json={'book_id': book}).get_json()['record_id']
    assert client.put(f'/admin/return/{record}', headers=other).status_code == 404
    assert client.put(f'/admin/return/{record}', headers=owner).status_code == 200
    record = client.post('/borrow', headers=owner, json={'book_id': book}).get_json()['record_id']
    assert client.put(f'/admin/return/{record}', headers=admin).status_code == 200


def test_one_active_copy_per_member(client, admin):
    book = add_book(client, admin)
    reader = member(client, 'a@example.com')
    assert client.post('/borrow', headers=reader, json={'book_id': book}).status_code == 201
    assert client.post('/borrow', headers=reader, json={'book_id': book}).status_code == 409


def test_desk_cannot_issue_to_an_admin(client, admin):
    book = add_book(client, admin)
    with app.app_context():
        admin_id = Users.query.filter_by(role='admin').first().id
    res = client.post('/admin/issue', headers=admin, json={'book_id': book, 'user_id': admin_id})
    assert res.status_code == 404


def test_duplicate_isbn_on_edit_is_a_conflict(client, admin):
    add_book(client, admin)
    second = add_book(client, admin, isbn='111', title='Emma')
    res = client.put(f'/admin/book/{second}', headers=admin, json={**BOOK, 'title': 'Emma'})
    assert res.status_code == 409


def test_copies_are_validated(client, admin):
    assert client.post('/admin/book', headers=admin, json={**BOOK, 'total_copies': 'two'}).status_code == 400
    assert client.post('/admin/book', headers=admin, json={**BOOK, 'total_copies': 0}).status_code == 400


def test_csv_export_produces_a_file(client, admin):
    book = add_book(client, admin)
    reader = member(client, 'a@example.com')
    client.post('/borrow', headers=reader, json={'book_id': book})
    name = client.get('/user/export_csv', headers=reader).get_json()['file_name']
    res = client.get(f'/user/export_csv/{name}', headers=reader)
    assert res.status_code == 200 and b'Dune' in res.data
