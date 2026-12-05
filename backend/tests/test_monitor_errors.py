from fastapi.testclient import TestClient

from app.api.v1 import dashboard
from app.main import app
from app.services.kubernetes_monitor import MonitorUnavailableError

client = TestClient(app)


def test_unavailable_cluster_returns_safe_service_unavailable(monkeypatch) -> None:
    def fail_to_connect():
        raise MonitorUnavailableError("sensitive kubeconfig detail")

    monkeypatch.setattr(dashboard, "get_monitor_provider", fail_to_connect)
    response = client.get("/api/v1/dashboard")

    assert response.status_code == 503
    assert "sensitive kubeconfig detail" not in response.text
    assert "read-only RBAC" in response.json()["detail"]
