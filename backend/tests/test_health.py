from __future__ import annotations

from conftest import SyncASGIClient


def test_health_endpoint_returns_valid_payload(client: SyncASGIClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200

    payload = response.json()
    assert payload["project_name"] == "SHADOWGDP"
    assert payload["status"] == "ok"
    assert "version" in payload and payload["version"]
    assert payload["environment"] == "test"
    assert "timestamp" in payload
