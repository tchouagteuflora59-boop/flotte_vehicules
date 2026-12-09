"""Les tests de l'API tournent par défaut sur une base SQLite temporaire : ni Docker ni PostgreSQL nécessaires.

Pour les rejouer sur PostgreSQL, pointer FLOTV_TEST_DATABASE_URL vers une base JETABLE (les tables y sont
supprimées et recréées à chaque test), par exemple :
    FLOTV_TEST_DATABASE_URL=postgresql+psycopg://flotv:flotv_dev@127.0.0.1:5433/flotv_test pytest

DATABASE_URL doit être posée AVANT d'importer flotv (config.py la lit à l'import)."""
import os
import tempfile

os.environ["DATABASE_URL"] = os.getenv("FLOTV_TEST_DATABASE_URL") or f"sqlite:///{tempfile.mkdtemp()}/test.db"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from flotv.db.models import Base  # noqa: E402
from flotv.db.session import engine  # noqa: E402
from flotv.server import security  # noqa: E402
from flotv.server.app import app  # noqa: E402
from flotv.server.bootstrap import create_super_admin  # noqa: E402


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    security.TOKENS.clear()
    return TestClient(app)


def _login(client, username, password):
    r = client.post("/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture
def sa(client):
    """En-têtes d'authentification du Super Administrateur."""
    create_super_admin("boss", "Le Chef", "secret")
    return _login(client, "boss", "secret")


@pytest.fixture
def admin(client, sa):
    """En-têtes d'un Administrateur ordinaire, déjà validé."""
    r = client.post("/auth/register", json={"username": "ana", "full_name": "Ana", "password": "pw"})
    assert r.status_code == 201
    uid = next(u["id"] for u in client.get("/users", headers=sa).json() if u["username"] == "ana")
    assert client.post(f"/users/{uid}/decision", json={"approve": True}, headers=sa).status_code == 200
    return _login(client, "ana", "pw")
