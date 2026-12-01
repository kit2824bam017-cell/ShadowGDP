from __future__ import annotations

from conftest import SyncASGIClient
from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import app


class _EmptyScalars:
    def all(self):
        return []


class _MockEmptyDbSession:
    def scalars(self, _stmt):
        return _EmptyScalars()


class _MockBrokenDbSession:
    def scalars(self, _stmt):
        raise OperationalError("SELECT 1", {}, Exception("database offline"))


def test_regions_returns_empty_unseeded_response(client: SyncASGIClient) -> None:
    app.dependency_overrides[get_db] = lambda: _MockEmptyDbSession()
    try:
        response = client.get("/api/v1/regions")
        assert response.status_code == 200
        payload = response.json()
        assert payload["items"] == []
        assert payload["total"] == 0
        assert payload["seeded"] is False
        assert "not been installed" in payload["message"]
    finally:
        app.dependency_overrides.clear()


def test_regions_returns_structured_503_when_db_unavailable(client: SyncASGIClient) -> None:
    app.dependency_overrides[get_db] = lambda: _MockBrokenDbSession()
    try:
        response = client.get("/api/v1/regions")
        assert response.status_code == 503
        payload = response.json()
        assert payload["error"]["code"] == "http_503"
        assert "unavailable" in payload["error"]["message"].lower()
        assert payload["path"] == "/api/v1/regions"
    finally:
        app.dependency_overrides.clear()


def test_validation_error_returns_structured_422(client: SyncASGIClient) -> None:
    response = client.get("/api/v1/regions?limit=0")
    assert response.status_code == 422
    payload = response.json()
    assert payload["error"]["code"] == "validation_error"
    assert payload["path"] == "/api/v1/regions"


def test_unknown_route_returns_structured_404(client: SyncASGIClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    payload = response.json()
    assert payload["error"]["code"] == "http_404"
