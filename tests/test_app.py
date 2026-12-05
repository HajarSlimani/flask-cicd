import sqlite3

import pytest
from app import create_app


@pytest.fixture
def app(tmp_path):
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.sqlite3")})


@pytest.fixture
def client(app):
    return app.test_client()


def tasks_in_db(app):
    with sqlite3.connect(app.config["DATABASE"]) as db:
        return db.execute("SELECT id, title, done FROM tasks ORDER BY id").fetchall()


def test_home(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Mes tâches" in response.get_data(as_text=True)


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_add_task(client, app):
    response = client.post("/tasks", data={"title": "  Tester Jenkins  "}, follow_redirects=True)
    assert response.status_code == 200
    assert "Tester Jenkins" in response.get_data(as_text=True)
    assert tasks_in_db(app) == [(1, "Tester Jenkins", 0)]


@pytest.mark.parametrize("title", ["", "   ", "x" * 121])
def test_invalid_title(client, app, title):
    assert client.post("/tasks", data={"title": title}).status_code == 400
    assert tasks_in_db(app) == []


def test_toggle_task(client, app):
    client.post("/tasks", data={"title": "Construire Docker"})
    assert client.post("/tasks/1/toggle").status_code == 303
    assert tasks_in_db(app) == [(1, "Construire Docker", 1)]
    assert client.post("/tasks/1/toggle").status_code == 303
    assert tasks_in_db(app) == [(1, "Construire Docker", 0)]


def test_delete_task(client, app):
    client.post("/tasks", data={"title": "Publier une image"})
    assert client.post("/tasks/1/delete").status_code == 303
    assert tasks_in_db(app) == []


@pytest.mark.parametrize("action", ["toggle", "delete"])
def test_missing_task(client, action):
    assert client.post(f"/tasks/999/{action}").status_code == 404


def test_tasks_persist_between_app_instances(app, client):
    client.post("/tasks", data={"title": "Conserver les donnees"})
    restarted = create_app({"TESTING": True, "DATABASE": app.config["DATABASE"]})
    assert "Conserver les donnees" in restarted.test_client().get("/").get_data(as_text=True)


def test_health_database_unavailable(app, client):
    with sqlite3.connect(app.config["DATABASE"]) as db:
        db.execute("DROP TABLE tasks")
    response = client.get("/health")
    assert response.status_code == 503
    assert response.get_json() == {"status": "error"}
