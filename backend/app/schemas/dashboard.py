from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

PodStatus = Literal["running", "pending", "failed", "succeeded", "unknown", "crash_loop_back_off"]
IncidentSeverity = Literal["critical", "warning", "info"]


class ClusterSummary(BaseModel):
    name: str
    provider: str
    region: str
    status: Literal["healthy", "degraded", "offline"]
    node_count: int
    namespace_count: int


class WorkloadSummary(BaseModel):
    name: str
    namespace: str
    kind: str
    status: Literal["healthy", "degraded", "failing"]
    ready_replicas: int
    desired_replicas: int
    cpu_millicores: int | None
    memory_mib: int | None


class PodSummary(BaseModel):
    name: str
    namespace: str
    status: PodStatus
    ready_containers: int
    total_containers: int
    container_names: list[str] = Field(default_factory=list)
    restarted_container_names: list[str] = Field(default_factory=list)
    restarts: int
    node_name: str | None
    status_reason: str | None
    created_at: datetime | None


class IncidentSummary(BaseModel):
    id: str
    title: str
    severity: IncidentSeverity
    status: Literal["open", "investigating", "resolved"]
    affected_workload: str
    age: str
    evidence: list[str] = Field(default_factory=list)


class EventSummary(BaseModel):
    id: str
    event_type: Literal["Warning", "Normal"]
    reason: str
    object_name: str
    namespace: str
    message: str
    occurred_at: datetime | None


class MetricPoint(BaseModel):
    time: str
    cpu: float
    memory: float


class DashboardSnapshot(BaseModel):
    cluster: ClusterSummary
    resource_source: Literal["mock", "kubernetes"]
    metrics_status: Literal["available", "unavailable", "not_configured"]
    active_incidents: int
    healthy_workloads: int
    total_workloads: int
    cpu_percent: float | None
    memory_percent: float | None
    metrics: list[MetricPoint]
    workloads: list[WorkloadSummary]
    pods: list[PodSummary]
    incidents: list[IncidentSummary]
    events: list[EventSummary]


class ResourceDiscovery(BaseModel):
    cluster: ClusterSummary
    namespaces: list[str]
    workloads: list[WorkloadSummary]
    pods: list[PodSummary]
    events: list[EventSummary]


class MetricsSnapshot(BaseModel):
    status: Literal["available", "unavailable", "not_configured"]
    cpu_percent: float | None
    memory_percent: float | None
    points: list[MetricPoint]
