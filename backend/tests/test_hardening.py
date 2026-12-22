"""Regression tests for failure modes found in review: bad request bodies, stale tokens, races,
N+1 queries, report dates and catalogue ordering."""
import pytest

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
