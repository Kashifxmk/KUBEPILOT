from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from app.services.kubernetes_monitor import KubernetesMonitor


def resource(**kwargs):
    return SimpleNamespace(**kwargs)


def assert_timeout(kwargs) -> None:
    assert kwargs["_request_timeout"] == 10


class FakeCoreApi:
    def read_namespaced_pod_log(self, **kwargs):
        assert kwargs["name"] == "checkout-abc"
        assert kwargs["namespace"] == "production"
        assert kwargs["container"] == "checkout"
        assert kwargs["previous"] is True
        assert kwargs["tail_lines"] == 100
        assert kwargs["limit_bytes"] == 20_000
        assert kwargs["since_seconds"] == 900
        assert kwargs["timestamps"] is True
        assert kwargs["_request_timeout"] == 5
        return "2026-12-07T22:00:00Z container restarted"

    def list_node(self, **kwargs):
        assert_timeout(kwargs)
        return resource(
            items=[
                resource(
                    status=resource(
                        conditions=[resource(type="Ready", status="True")],
                    )
                )
            ]
        )

    def list_namespace(self, **kwargs):
        assert_timeout(kwargs)
        return resource(
            items=[
                resource(metadata=resource(name="production")),
                resource(metadata=resource(name="jobs")),
            ]
        )

    def list_pod_for_all_namespaces(self, **kwargs):
        assert_timeout(kwargs)
        assert kwargs["watch"] is False
        return resource(
            items=[
                resource(
                    metadata=resource(
                        name="checkout-abc",
                        namespace="production",
                        creation_timestamp=datetime.now(UTC) - timedelta(minutes=5),
                    ),
                    spec=resource(
                        containers=[resource(name="checkout")],
                        node_name="node-1",
                    ),
                    status=resource(
                        phase="Running",
                        container_statuses=[
                            resource(
                                name="checkout",
                                ready=False,
                                restart_count=4,
                                state=resource(waiting=resource(reason="CrashLoopBackOff")),
                            )
                        ],
                        conditions=[],
                    ),
                ),
                resource(
                    metadata=resource(
                        name="worker-pending",
                        namespace="jobs",
                        creation_timestamp=None,
                    ),
                    spec=resource(containers=[resource(name="worker")], node_name=None),
                    status=resource(
                        phase="Pending",
                        container_statuses=None,
                        conditions=[
                            resource(
                                type="PodScheduled",
                                status="False",
                                reason="Unschedulable",
                            )
                        ],
                    ),
                ),
            ]
        )

    def list_event_for_all_namespaces(self, **kwargs):
        assert_timeout(kwargs)
        assert kwargs["limit"] == 200
        return resource(
            items=[
                resource(
                    metadata=resource(
                        uid="event-1",
                        name="event-1",
                        namespace="production",
                    ),
                    type="Warning",
                    reason="BackOff",
                    involved_object=resource(name="checkout-abc"),
                    message="Back-off restarting failed container",
                    event_time=datetime.now(UTC),
                    last_timestamp=None,
                    first_timestamp=None,
                )
            ]
        )


class FakeAppsApi:
    def list_deployment_for_all_namespaces(self, **kwargs):
        assert_timeout(kwargs)
        return resource(
            items=[
                resource(
                    metadata=resource(name="checkout", namespace="production"),
                    spec=resource(replicas=3),
                    status=resource(ready_replicas=1),
                ),
                resource(
                    metadata=resource(name="paused", namespace="production"),
                    spec=resource(replicas=0),
                    status=resource(ready_replicas=0),
                ),
            ]
        )

    def list_stateful_set_for_all_namespaces(self, **kwargs):
        assert_timeout(kwargs)
        return resource(items=[])


def test_kubernetes_discovery_maps_read_only_cluster_resources() -> None:
    monitor = KubernetesMonitor(
        core_api=FakeCoreApi(),
        apps_api=FakeAppsApi(),
        cluster_name="test-cluster",
    )

    resources = monitor.discover_resources()
    dashboard = monitor.get_dashboard_snapshot()

    assert resources.cluster.name == "test-cluster"
    assert resources.cluster.status == "healthy"
    assert resources.namespaces == ["jobs", "production"]
    assert resources.workloads[0].status == "degraded"
    assert resources.workloads[0].cpu_millicores is None
    assert resources.pods[0].status == "crash_loop_back_off"
    assert resources.pods[0].restarts == 4
    assert resources.pods[0].restarted_container_names == ["checkout"]
    assert resources.pods[1].status == "pending"
    assert resources.pods[1].status_reason == "Unschedulable"
    assert resources.workloads[1].desired_replicas == 0
    assert resources.workloads[1].status == "healthy"
    assert resources.events[0].reason == "BackOff"
    assert dashboard.resource_source == "kubernetes"
    assert dashboard.metrics == []
    assert dashboard.cpu_percent is None
    assert dashboard.metrics_status == "not_configured"
    assert dashboard.active_incidents == 1
    assert dashboard.incidents[0].severity == "critical"
    assert any("BackOff" in item for item in dashboard.incidents[0].evidence)


def test_kubernetes_monitor_reads_bounded_previous_container_logs() -> None:
    monitor = KubernetesMonitor(core_api=FakeCoreApi(), apps_api=FakeAppsApi())

    content = monitor.get_pod_log(
        namespace="production",
        pod_name="checkout-abc",
        container_name="checkout",
        previous=True,
        tail_lines=100,
        limit_bytes=20_000,
        since_seconds=900,
    )

    assert content == "2026-12-07T22:00:00Z container restarted"
