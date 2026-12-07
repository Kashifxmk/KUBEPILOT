from collections.abc import Callable
from typing import TypeVar

from fastapi import APIRouter, HTTPException

from app.schemas.dashboard import DashboardSnapshot, ResourceDiscovery
from app.schemas.investigation import InvestigationResult
from app.schemas.pod_logs import IncidentLogsResult
from app.services.investigation import IncidentNotFoundError, InvestigationService
from app.services.kubernetes_monitor import MonitorUnavailableError
from app.services.monitor import MonitorProvider, get_monitor_provider
from app.services.pod_logs import PodLogReader, PodLogsService

router = APIRouter()
ResponseT = TypeVar("ResponseT")


def _read_from_monitor(operation: Callable[[MonitorProvider], ResponseT]) -> ResponseT:
    monitor: MonitorProvider | None = None
    try:
        monitor = get_monitor_provider()
        return operation(monitor)
    except MonitorUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail="Kubernetes API is unavailable; check cluster connectivity and read-only RBAC.",
        ) from exc
    finally:
        if monitor is not None:
            monitor.close()


@router.get("", response_model=DashboardSnapshot)
def read_dashboard() -> DashboardSnapshot:
    return _read_from_monitor(lambda monitor: monitor.get_dashboard_snapshot())


@router.get("/resources", response_model=ResourceDiscovery)
def discover_cluster_resources() -> ResourceDiscovery:
    return _read_from_monitor(lambda monitor: monitor.discover_resources())


@router.get("/incidents/{incident_id}/investigation", response_model=InvestigationResult)
def investigate_incident(incident_id: str) -> InvestigationResult:
    snapshot = _read_from_monitor(lambda monitor: monitor.get_dashboard_snapshot())
    try:
        return InvestigationService().investigate(snapshot, incident_id)
    except IncidentNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Incident not found.") from exc


@router.get("/incidents/{incident_id}/logs", response_model=IncidentLogsResult)
def read_incident_logs(incident_id: str) -> IncidentLogsResult:
    def collect_logs(monitor: MonitorProvider) -> IncidentLogsResult:
        snapshot = monitor.get_dashboard_snapshot()
        context = InvestigationService().investigate(snapshot, incident_id).context
        log_reader = monitor if isinstance(monitor, PodLogReader) else None
        return PodLogsService().collect(context, log_reader)

    try:
        return _read_from_monitor(collect_logs)
    except IncidentNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Incident not found.") from exc
