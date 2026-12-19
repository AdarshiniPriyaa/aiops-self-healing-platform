
import pytest
from application.app import app


@pytest.fixture
def client():
    app.config["TESTING"] = True

    with app.test_client() as client:
        yield client


def test_home(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.json["status"] == "running"


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json["status"] == "healthy"


def test_readiness(client):
    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json["status"] == "ready"


def test_get_tasks(client):
    response = client.get("/api/tasks")

    assert response.status_code == 200
    assert len(response.json) == 2


def test_metrics(client):
    client.get("/health")
    response = client.get("/metrics")

    assert response.status_code == 200
    assert b"http_requests_total" in response.data
    assert b"http_request_duration_seconds" in response.data


def test_failure_simulation_disabled(client, monkeypatch):
    monkeypatch.delenv(
        "ENABLE_FAILURE_SIMULATION",
        raising=False
    )

    response = client.post("/simulate/error")

    assert response.status_code == 403


def test_failure_simulation_enabled(client, monkeypatch):
    monkeypatch.setenv(
        "ENABLE_FAILURE_SIMULATION",
        "true"
    )

    response = client.post("/simulate/error")

    assert response.status_code == 500

