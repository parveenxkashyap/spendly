import pytest

from app import create_app
from database.db import seed_db


@pytest.fixture
def client(tmp_path):
    db_file = tmp_path / "test_spendly.db"
    flask_app = create_app(str(db_file))
    flask_app.config["TESTING"] = True
    with flask_app.test_client() as test_client:
        yield test_client


def test_landing_and_auth_redirect(client):
    assert client.get("/").status_code == 200
    res = client.get("/dashboard", follow_redirects=False)
    assert res.status_code == 302
    assert "/login" in res.headers["Location"]


def test_register_login_profile_and_logout(client):
    res = client.post(
        "/register",
        data={"name": "Parveen", "email": "parveen@example.com", "password": "password123"},
        follow_redirects=False,
    )
    assert res.status_code == 302
    assert "/dashboard" in res.headers["Location"]

    # Duplicate email returns 409
    dup = client.post(
        "/register",
        data={"name": "Parveen", "email": "parveen@example.com", "password": "password123"},
    )
    assert dup.status_code == 409

    # Profile update
    prof = client.post("/profile", data={"name": "Parveen K."})
    assert prof.status_code == 200
    assert b"Parveen K." in prof.data

    # Logout and re-login
    client.get("/logout")
    bad_login = client.post(
        "/login", data={"email": "parveen@example.com", "password": "wrong"}
    )
    assert bad_login.status_code == 401

    good_login = client.post(
        "/login",
        data={"email": "parveen@example.com", "password": "password123"},
        follow_redirects=False,
    )
    assert good_login.status_code == 302


def test_expense_crud_and_user_isolation(client):
    # User 1 creates an expense
    client.post(
        "/register",
        data={"name": "User One", "email": "u1@example.com", "password": "password123"},
    )
    add_res = client.post(
        "/expenses/add",
        data={
            "title": "Coffee",
            "amount": "150",
            "category": "Food",
            "expense_date": "2026-04-10",
            "notes": "Latte",
        },
        follow_redirects=True,
    )
    assert add_res.status_code == 200
    assert b"Coffee" in add_res.data
    assert b"150.00" in add_res.data

    # Edit expense 1
    edit_res = client.post(
        "/expenses/1/edit",
        data={
            "title": "Cold Coffee",
            "amount": "180",
            "category": "Food",
            "expense_date": "2026-04-10",
            "notes": "Iced",
        },
        follow_redirects=True,
    )
    assert b"Cold Coffee" in edit_res.data
    assert b"180.00" in edit_res.data

    # User 2 cannot edit or delete User 1's expense
    client.get("/logout")
    client.post(
        "/register",
        data={"name": "User Two", "email": "u2@example.com", "password": "password123"},
    )
    assert client.get("/expenses/1/edit").status_code == 404
    assert client.post("/expenses/1/delete").status_code == 404

    # User 1 can delete their own expense
    client.get("/logout")
    client.post(
        "/login", data={"email": "u1@example.com", "password": "password123"}
    )
    del_res = client.post("/expenses/1/delete", follow_redirects=True)
    assert del_res.status_code == 200
    assert b"Cold Coffee" not in del_res.data


def test_seed_db_is_idempotent(tmp_path):
    db_file = tmp_path / "seed.db"
    seed_db(db_file)
    seed_db(db_file)
    app = create_app(str(db_file))
    app.config["TESTING"] = True
    with app.test_client() as c:
        res = c.post(
            "/login",
            data={"email": "demo@spendly.local", "password": "demo1234"},
            follow_redirects=True,
        )
        assert res.status_code == 200
        assert b"Groceries" in res.data
