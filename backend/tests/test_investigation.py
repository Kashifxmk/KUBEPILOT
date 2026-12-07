from app.schemas.dashboard import DashboardSnapshot
from app.schemas.investigation import InvestigationAnalysis, InvestigationContext
from app.services.investigation import IncidentNotFoundError, InvestigationService
from app.services.mock_monitor import get_dashboard_snapshot
from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_investigation_returns_local_evidence_without_an_ai_provider() -> None:
    response = client.get("/api/v1/dashboard/incidents/INC-2048/investigation")
    payload = response.json()

    assert response.status_code == 200
    assert payload["status"] == "evidence_only"
    assert payload["provider"] is None
    assert "no cluster data was sent" in payload["message"]
    assert any(
        item["source"] == "pod" and "CrashLoopBackOff" in item["detail"]
        for item in payload["context"]["evidence"]
    )
    assert any(
        item["source"] == "event" and "BackOff" in item["detail"]
        for item in payload["context"]["evidence"]
    )
    assert any("Cluster logs are not collected" in item for item in payload["context"]["limitations"])
    assert payload["analysis"] is None


def test_investigation_returns_not_found_for_unknown_incident() -> None:
    response = client.get("/api/v1/dashboard/incidents/not-a-real-incident/investigation")

    assert response.status_code == 404
    assert response.json()["detail"] == "Incident not found."


def test_investigation_service_accepts_a_provider_without_binding_to_one() -> None:
    class TestProvider:
        name = "test-provider"

        def analyze(self, context: InvestigationContext) -> InvestigationAnalysis:
            return InvestigationAnalysis(
                summary=f"Reviewed {context.incident.id}",
                observations=[item.detail for item in context.evidence],
                suggested_checks=[],
            )

    snapshot: DashboardSnapshot = get_dashboard_snapshot()
    result = InvestigationService(TestProvider()).investigate(snapshot, "INC-2048")

    assert result.status == "analyzed"
    assert result.provider == "test-provider"
    assert result.analysis is not None
    assert result.analysis.summary == "Reviewed INC-2048"


def test_investigation_service_rejects_unknown_incidents() -> None:
    snapshot = get_dashboard_snapshot()

    try:
        InvestigationService().investigate(snapshot, "unknown")
    except IncidentNotFoundError:
        pass
    else:
        raise AssertionError("Expected an unknown incident to be rejected")
