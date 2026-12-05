from datetime import UTC, datetime, timedelta

from app.schemas.dashboard import MetricsSnapshot, PodSummary
from app.services.incident_detection import IncidentDetectionService
from app.services.mock_monitor import get_mock_resource_discovery


def test_detection_groups_pod_and_workload_findings_and_correlates_events() -> None:
    resources = get_mock_resource_discovery()
    metrics = MetricsSnapshot(
        status="available",
        cpu_percent=96,
        memory_percent=87,
        points=[],
    )

    incidents = IncidentDetectionService().detect(resources, metrics)
    checkout = next(item for item in incidents if item.affected_workload == "checkout-service")
    cpu = next(item for item in incidents if item.affected_workload.endswith(" cpu"))

    assert checkout.severity == "critical"
    assert any("CrashLoopBackOff" in item for item in checkout.evidence)
    assert any("BackOff" in item for item in checkout.evidence)
    assert cpu.severity == "critical"
    assert any(item.affected_workload.endswith(" memory") for item in incidents)


def test_pending_pod_requires_grace_period_before_detection() -> None:
    resources = get_mock_resource_discovery()
    now = datetime.now(UTC)
    pending_pod = PodSummary(
        name="new-worker",
        namespace="jobs",
        status="pending",
        ready_containers=0,
        total_containers=1,
        restarts=0,
        node_name=None,
        status_reason="Unschedulable",
        created_at=now - timedelta(minutes=4),
    )
    resources = resources.model_copy(
        update={
            "cluster": resources.cluster.model_copy(update={"status": "healthy"}),
            "workloads": [],
            "pods": [pending_pod],
            "events": [],
        }
    )
    no_metrics = MetricsSnapshot(
        status="not_configured",
        cpu_percent=None,
        memory_percent=None,
        points=[],
    )

    assert IncidentDetectionService().detect(resources, no_metrics, now=now) == []

    resources.pods[0] = pending_pod.model_copy(
        update={"created_at": now - timedelta(minutes=6)}
    )
    incidents = IncidentDetectionService().detect(resources, no_metrics, now=now)

    assert len(incidents) == 1
    assert incidents[0].title == "Pod has remained pending"


def test_restart_rule_detects_a_running_pod_after_threshold() -> None:
    resources = get_mock_resource_discovery()
    pod = resources.pods[0].model_copy(update={"restarts": 5})
    resources = resources.model_copy(
        update={
            "cluster": resources.cluster.model_copy(update={"status": "healthy"}),
            "workloads": [],
            "pods": [pod],
            "events": [],
        }
    )
    no_metrics = MetricsSnapshot(
        status="not_configured",
        cpu_percent=None,
        memory_percent=None,
        points=[],
    )

    incidents = IncidentDetectionService().detect(resources, no_metrics)

    assert len(incidents) == 1
    assert incidents[0].title == "Pod has restarted repeatedly"
    assert incidents[0].severity == "warning"
