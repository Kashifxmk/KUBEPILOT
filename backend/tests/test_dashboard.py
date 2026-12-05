from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint_reports_ready() -> None:
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_dashboard_returns_mock_cluster_and_operational_data() -> None:
    response = client.get("/api/v1/dashboard")
    payload = response.json()

    assert response.status_code == 200
    assert payload["cluster"]["name"] == "production-us-east"
    assert payload["active_incidents"] == 3
    assert payload["healthy_workloads"] < payload["total_workloads"]
    assert any(workload["status"] == "failing" for workload in payload["workloads"])
    assert any(event["event_type"] == "Warning" for event in payload["events"])
    assert payload["resource_source"] == "mock"
    assert any(pod["status"] == "crash_loop_back_off" for pod in payload["pods"])
    assert len(payload["metrics"]) == 12


def test_resource_discovery_returns_mock_resources() -> None:
    response = client.get("/api/v1/dashboard/resources")
    payload = response.json()

    assert response.status_code == 200
    assert payload["namespaces"] == ["data", "jobs", "production"]
    assert len(payload["pods"]) == 4
