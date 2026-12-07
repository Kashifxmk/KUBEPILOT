from fastapi.testclient import TestClient

from app.main import app
from app.schemas.dashboard import DashboardSnapshot
from app.schemas.investigation import InvestigationContext
from app.services.investigation import InvestigationService
from app.services.mock_monitor import get_dashboard_snapshot
from app.services.pod_logs import PodLogsService

client = TestClient(app)


class FakeLogReader:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def get_pod_log(
        self,
        namespace: str,
        pod_name: str,
        container_name: str,
        previous: bool,
        tail_lines: int,
        limit_bytes: int,
        since_seconds: int,
    ) -> str:
        self.calls.append(
            {
                "namespace": namespace,
                "pod_name": pod_name,
                "container_name": container_name,
                "previous": previous,
                "tail_lines": tail_lines,
                "limit_bytes": limit_bytes,
                "since_seconds": since_seconds,
            }
        )
        return "container exited after readiness failure"


def test_mock_mode_reports_logs_unavailable_without_fabricating_them() -> None:
    response = client.get("/api/v1/dashboard/incidents/INC-2048/logs")

    assert response.status_code == 200
    assert response.json()["status"] == "unavailable"
    assert response.json()["logs"] == []
    assert "does not fabricate" in response.json()["message"]


def test_live_incident_logs_are_read_on_demand_for_related_crash_loop_pods() -> None:
    snapshot: DashboardSnapshot = get_dashboard_snapshot()
    context: InvestigationContext = InvestigationService().investigate(
        snapshot,
        "INC-2048",
    ).context
    matching_pod = context.related_pods[0].model_copy(
        update={
            "container_names": ["checkout", "sidecar"],
            "restarted_container_names": ["checkout"],
        }
    )
    live_context = context.model_copy(
        update={
            "resource_source": "kubernetes",
            "related_pods": [matching_pod],
        }
    )
    reader = FakeLogReader()

    result = PodLogsService().collect(live_context, reader)

    assert result.status == "available"
    assert len(result.logs) == 2
    assert [item.previous for item in result.logs] == [True, False]
    assert all(call["tail_lines"] == 100 for call in reader.calls)
    assert all(call["since_seconds"] == 900 for call in reader.calls)


def test_log_collection_caps_pod_count_and_total_characters() -> None:
    snapshot = get_dashboard_snapshot()
    context = InvestigationService().investigate(snapshot, "INC-2048").context
    pod = context.related_pods[0].model_copy(
        update={"container_names": ["checkout"]}
    )
    capped_context = context.model_copy(
        update={
            "resource_source": "kubernetes",
            "related_pods": [pod.model_copy(update={"name": f"checkout-{index}"}) for index in range(4)],
        }
    )

    class LargeLogReader(FakeLogReader):
        def get_pod_log(self, **kwargs) -> str:
            super().get_pod_log(**kwargs)
            return "x" * 30_000

    reader = LargeLogReader()
    result = PodLogsService().collect(capped_context, reader)

    assert len(reader.calls) == 3
    assert result.truncated is True
    assert sum(len(item.content) for item in result.logs) == 80_000
