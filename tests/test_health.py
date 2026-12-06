"""Tests des sondes /health (liveness) et /ready (readiness)."""

from sqlalchemy.exc import OperationalError

from app.core.database import get_db
from app.main import app


def test_health_does_not_need_the_database(client):
    """/health doit répondre même si la base est en panne."""

    def broken_db():
        raise AssertionError("/health ne doit pas ouvrir de session")
        yield  # pragma: no cover

    app.dependency_overrides[get_db] = broken_db
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert "version" in res.json()


def test_ready_when_database_is_up(client):
    res = client.get("/ready")
    assert res.status_code == 200
    assert res.json() == {"status": "ready", "database": "ok"}


def test_ready_returns_503_without_leaking_details(client):
    class FailingSession:
        def execute(self, *_):
            raise OperationalError("SELECT 1", {}, Exception("password=secret"))

    app.dependency_overrides[get_db] = lambda: FailingSession()
    res = client.get("/ready")
    assert res.status_code == 503
    assert res.json()["status"] == "unavailable"
    assert "secret" not in res.text
