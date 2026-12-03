from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_expected_payload() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "application": "personal-finance-ai",
        "version": "0.1.0",
    }


def test_openapi_docs_are_served() -> None:
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").json()["info"]["title"] == "Personal Finance AI"
