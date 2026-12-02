from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.api import create_api_app


def test_health_endpoint_returns_ok():
    app = create_api_app(bot=MagicMock())
    client = TestClient(app)

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"ok": True}
