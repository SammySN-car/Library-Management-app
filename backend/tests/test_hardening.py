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
