from typing import Protocol

from app.core.config import settings
from app.schemas.dashboard import DashboardSnapshot, ResourceDiscovery
from app.services.mock_monitor import (
    get_dashboard_snapshot,
    get_mock_resource_discovery,
)


class MonitorUnavailableError(Exception):
    pass


class MonitorProvider(Protocol):
    def get_dashboard_snapshot(self) -> DashboardSnapshot: ...

    def discover_resources(self) -> ResourceDiscovery: ...

    def close(self) -> None: ...


class MockMonitor:
    def get_dashboard_snapshot(self) -> DashboardSnapshot:
        return get_dashboard_snapshot()

    def discover_resources(self) -> ResourceDiscovery:
        return get_mock_resource_discovery()

    def close(self) -> None:
        return None


def get_monitor_provider() -> MonitorProvider:
    if settings.cluster_source == "mock":
        return MockMonitor()
    from app.services.kubernetes_monitor import KubernetesMonitor

    return KubernetesMonitor()
