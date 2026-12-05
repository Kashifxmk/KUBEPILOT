from datetime import UTC, datetime, timedelta

from app.schemas.dashboard import (
    ClusterSummary,
    DashboardSnapshot,
    EventSummary,
    IncidentSummary,
    MetricPoint,
    PodSummary,
    ResourceDiscovery,
    WorkloadSummary,
)


def get_dashboard_snapshot() -> DashboardSnapshot:
    now = datetime.now(UTC)
    workloads = [
        WorkloadSummary(
            name="api-gateway",
            namespace="production",
            kind="Deployment",
            status="healthy",
            ready_replicas=3,
            desired_replicas=3,
            cpu_millicores=420,
            memory_mib=768,
        ),
        WorkloadSummary(
            name="checkout-service",
            namespace="production",
            kind="Deployment",
            status="failing",
            ready_replicas=1,
            desired_replicas=3,
            cpu_millicores=680,
            memory_mib=1430,
        ),
        WorkloadSummary(
            name="worker-queue",
            namespace="jobs",
            kind="Deployment",
            status="degraded",
            ready_replicas=2,
            desired_replicas=3,
            cpu_millicores=310,
            memory_mib=610,
        ),
        WorkloadSummary(
            name="payments-db",
            namespace="data",
            kind="StatefulSet",
            status="healthy",
            ready_replicas=1,
            desired_replicas=1,
            cpu_millicores=240,
            memory_mib=1180,
        ),
        WorkloadSummary(
            name="frontend",
            namespace="production",
            kind="Deployment",
            status="healthy",
            ready_replicas=4,
            desired_replicas=4,
            cpu_millicores=190,
            memory_mib=392,
        ),
    ]
    incidents = [
        IncidentSummary(
            id="INC-2048",
            title="Checkout pods restarting",
            severity="critical",
            status="investigating",
            affected_workload="checkout-service",
            age="8m",
        ),
        IncidentSummary(
            id="INC-2047",
            title="Worker queue capacity degraded",
            severity="warning",
            status="open",
            affected_workload="worker-queue",
            age="23m",
        ),
        IncidentSummary(
            id="INC-2046",
            title="Elevated API latency",
            severity="warning",
            status="investigating",
            affected_workload="api-gateway",
            age="41m",
        ),
    ]
    events = [
        EventSummary(
            id="evt-1",
            event_type="Warning",
            reason="BackOff",
            object_name="checkout-service-7c9f8d-2m6k4",
            namespace="production",
            message="Back-off restarting failed container",
            occurred_at=now - timedelta(minutes=2),
        ),
        EventSummary(
            id="evt-2",
            event_type="Warning",
            reason="Unhealthy",
            object_name="worker-queue-6d5f4b-9n2w7",
            namespace="jobs",
            message="Readiness probe failed: connection refused",
            occurred_at=now - timedelta(minutes=7),
        ),
        EventSummary(
            id="evt-3",
            event_type="Normal",
            reason="ScalingReplicaSet",
            object_name="frontend",
            namespace="production",
            message="Scaled up replica set frontend-6c8f to 4",
            occurred_at=now - timedelta(minutes=13),
        ),
        EventSummary(
            id="evt-4",
            event_type="Normal",
            reason="Pulled",
            object_name="api-gateway-5b7d2c",
            namespace="production",
            message="Container image pulled successfully",
            occurred_at=now - timedelta(minutes=19),
        ),
    ]
    metrics = [
        MetricPoint(time=f"{hour:02d}:00", cpu=cpu, memory=memory)
        for hour, cpu, memory in [
            (8, 39, 58),
            (9, 44, 60),
            (10, 42, 63),
            (11, 51, 64),
            (12, 48, 62),
            (13, 61, 67),
            (14, 56, 70),
            (15, 68, 72),
            (16, 63, 69),
            (17, 74, 76),
            (18, 66, 73),
            (19, 71, 78),
        ]
    ]

    return DashboardSnapshot(
        cluster=ClusterSummary(
            name="production-us-east",
            provider="Amazon EKS",
            region="us-east-1",
            status="degraded",
            node_count=8,
            namespace_count=12,
        ),
        resource_source="mock",
        metrics_status="available",
        active_incidents=len(incidents),
        healthy_workloads=sum(workload.status == "healthy" for workload in workloads),
        total_workloads=len(workloads),
        cpu_percent=71.0,
        memory_percent=78.0,
        metrics=metrics,
        workloads=workloads,
        pods=[
            PodSummary(
                name="api-gateway-5b7d2c-4p8s2",
                namespace="production",
                status="running",
                ready_containers=1,
                total_containers=1,
                restarts=0,
                node_name="node-1",
                status_reason=None,
                created_at=now - timedelta(hours=5),
            ),
            PodSummary(
                name="checkout-service-7c9f8d-2m6k4",
                namespace="production",
                status="crash_loop_back_off",
                ready_containers=0,
                total_containers=1,
                restarts=8,
                node_name="node-3",
                status_reason="CrashLoopBackOff",
                created_at=now - timedelta(minutes=18),
            ),
            PodSummary(
                name="worker-queue-6d5f4b-9n2w7",
                namespace="jobs",
                status="pending",
                ready_containers=0,
                total_containers=1,
                restarts=0,
                node_name=None,
                status_reason="Unschedulable",
                created_at=now - timedelta(minutes=6),
            ),
            PodSummary(
                name="frontend-6c8f7d-5r3q1",
                namespace="production",
                status="running",
                ready_containers=1,
                total_containers=1,
                restarts=0,
                node_name="node-2",
                status_reason=None,
                created_at=now - timedelta(hours=2),
            ),
        ],
        incidents=incidents,
        events=events,
    )


def get_mock_resource_discovery() -> ResourceDiscovery:
    snapshot = get_dashboard_snapshot()
    return ResourceDiscovery(
        cluster=snapshot.cluster,
        namespaces=["data", "jobs", "production"],
        workloads=snapshot.workloads,
        pods=snapshot.pods,
        events=snapshot.events,
    )
