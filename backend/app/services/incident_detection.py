from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app.schemas.dashboard import (
    IncidentSeverity,
    IncidentSummary,
    MetricsSnapshot,
    PodSummary,
    ResourceDiscovery,
    WorkloadSummary,
)

PENDING_GRACE_PERIOD = timedelta(minutes=5)
EVENT_CORRELATION_WINDOW = timedelta(minutes=30)
RESTART_WARNING_THRESHOLD = 5
CPU_WARNING_PERCENT = 80
CPU_CRITICAL_PERCENT = 95
MEMORY_WARNING_PERCENT = 85
MEMORY_CRITICAL_PERCENT = 95
INCIDENT_EVENT_REASONS = {"BackOff", "Failed", "FailedMount", "FailedScheduling", "Unhealthy"}
SEVERITY_RANK = {"info": 0, "warning": 1, "critical": 2}


@dataclass
class Finding:
    namespace: str
    target: str
    title: str
    severity: IncidentSeverity
    age: str = "detected now"
    evidence: set[str] = field(default_factory=set)


class IncidentDetectionService:
    def detect(
        self,
        resources: ResourceDiscovery,
        metrics: MetricsSnapshot,
        now: datetime | None = None,
    ) -> list[IncidentSummary]:
        current_time = now or datetime.now(UTC)
        findings: dict[tuple[str, str], Finding] = {}
        pods_by_workload: dict[tuple[str, str], list[PodSummary]] = {}

        if resources.cluster.status != "healthy":
            self._add_finding(
                findings,
                "cluster",
                resources.cluster.name,
                "Cluster has nodes that are not ready",
                "critical",
                f"Cluster node health is degraded; node count: {resources.cluster.node_count}",
            )

        for workload in resources.workloads:
            target_key = (workload.namespace, workload.name)
            if workload.status == "failing":
                self._add_finding(
                    findings,
                    *target_key,
                    "Workload has no ready replicas",
                    "critical",
                    f"Ready replicas: {workload.ready_replicas}/{workload.desired_replicas}",
                )
            elif workload.status == "degraded":
                self._add_finding(
                    findings,
                    *target_key,
                    "Workload has unavailable replicas",
                    "warning",
                    f"Ready replicas: {workload.ready_replicas}/{workload.desired_replicas}",
                )

        for pod in resources.pods:
            workload = self._workload_for_pod(pod, resources.workloads)
            target = workload.name if workload else pod.name
            target_key = (pod.namespace, target)
            if workload is not None:
                pods_by_workload.setdefault(target_key, []).append(pod)

            if pod.status == "crash_loop_back_off":
                self._add_finding(
                    findings,
                    *target_key,
                    "Pod is crash looping",
                    "critical",
                    f"{pod.name}: CrashLoopBackOff; restarts: {pod.restarts}",
                    pod.created_at,
                    current_time,
                )
            elif pod.status == "failed":
                self._add_finding(
                    findings,
                    *target_key,
                    "Pod has failed",
                    "critical",
                    f"{pod.name}: pod phase is Failed",
                    pod.created_at,
                    current_time,
                )
            elif pod.status == "pending" and self._age(pod.created_at, current_time) >= PENDING_GRACE_PERIOD:
                self._add_finding(
                    findings,
                    *target_key,
                    "Pod has remained pending",
                    "warning",
                    f"{pod.name}: pending for at least {int(PENDING_GRACE_PERIOD.total_seconds() // 60)} minutes",
                    pod.created_at,
                    current_time,
                )

            if pod.restarts >= RESTART_WARNING_THRESHOLD and pod.status != "crash_loop_back_off":
                self._add_finding(
                    findings,
                    *target_key,
                    "Pod has restarted repeatedly",
                    "warning",
                    f"{pod.name}: {pod.restarts} container restarts",
                    pod.created_at,
                    current_time,
                )

        self._add_metric_finding(
            findings,
            resources,
            metrics.cpu_percent,
            "CPU",
            CPU_WARNING_PERCENT,
            CPU_CRITICAL_PERCENT,
        )
        self._add_metric_finding(
            findings,
            resources,
            metrics.memory_percent,
            "Memory",
            MEMORY_WARNING_PERCENT,
            MEMORY_CRITICAL_PERCENT,
        )
        self._correlate_events(findings, resources, pods_by_workload, current_time)

        return [
            IncidentSummary(
                id=f"{finding.namespace}:{finding.target}",
                title=finding.title,
                severity=finding.severity,
                status="open",
                affected_workload=finding.target,
                age=finding.age,
                evidence=sorted(finding.evidence),
            )
            for finding in sorted(
                findings.values(),
                key=lambda item: (
                    -SEVERITY_RANK[item.severity],
                    item.namespace,
                    item.target,
                ),
            )
        ]

    @staticmethod
    def _add_metric_finding(
        findings: dict[tuple[str, str], Finding],
        resources: ResourceDiscovery,
        value: float | None,
        metric_name: str,
        warning_threshold: float,
        critical_threshold: float,
    ) -> None:
        if value is None or value < warning_threshold:
            return
        severity: IncidentSeverity = "critical" if value >= critical_threshold else "warning"
        IncidentDetectionService._add_finding(
            findings,
            "cluster",
            f"{resources.cluster.name} {metric_name.lower()}",
            f"High {metric_name.lower()} utilization",
            severity,
            f"{metric_name} utilization: {value:.1f}%",
        )

    @staticmethod
    def _add_finding(
        findings: dict[tuple[str, str], Finding],
        namespace: str,
        target: str,
        title: str,
        severity: IncidentSeverity,
        evidence: str,
        occurred_at: datetime | None = None,
        now: datetime | None = None,
    ) -> None:
        key = (namespace, target)
        finding = findings.get(key)
        age = IncidentDetectionService._format_age(occurred_at, now) if occurred_at else "detected now"
        if finding is None:
            finding = Finding(namespace=namespace, target=target, title=title, severity=severity, age=age)
            findings[key] = finding
        elif SEVERITY_RANK[severity] > SEVERITY_RANK[finding.severity]:
            finding.title = title
            finding.severity = severity
            finding.age = age
        finding.evidence.add(evidence)

    @staticmethod
    def _workload_for_pod(pod: PodSummary, workloads: list[WorkloadSummary]) -> WorkloadSummary | None:
        matches = [
            workload
            for workload in workloads
            if workload.namespace == pod.namespace and pod.name.startswith(f"{workload.name}-")
        ]
        return max(matches, key=lambda workload: len(workload.name), default=None)

    @staticmethod
    def _correlate_events(
        findings: dict[tuple[str, str], Finding],
        resources: ResourceDiscovery,
        pods_by_workload: dict[tuple[str, str], list[PodSummary]],
        now: datetime,
    ) -> None:
        pods_by_name = {(pod.namespace, pod.name): pod for pod in resources.pods}
        workloads_by_key = {(workload.namespace, workload.name): workload for workload in resources.workloads}

        for event in resources.events:
            if event.event_type != "Warning" or not IncidentDetectionService._is_recent(
                event.occurred_at,
                now,
            ):
                continue
            event_key = (event.namespace, event.object_name)
            pod = pods_by_name.get(event_key)
            workload = workloads_by_key.get(event_key)
            if workload is None and pod is not None:
                workload = IncidentDetectionService._workload_for_pod(pod, resources.workloads)
            target = workload.name if workload else event.object_name
            target_key = (event.namespace, target)
            finding = findings.get(target_key)
            if finding is None and event.reason in INCIDENT_EVENT_REASONS:
                IncidentDetectionService._add_finding(
                    findings,
                    *target_key,
                    f"Kubernetes warning event: {event.reason}",
                    "warning",
                    f"{event.reason}: {event.message}",
                    event.occurred_at,
                    now,
                )
                finding = findings[target_key]
            elif finding is not None:
                finding.evidence.add(f"{event.reason}: {event.message}")

        for target_key, pods in pods_by_workload.items():
            finding = findings.get(target_key)
            if finding is None:
                continue
            for pod in pods:
                if pod.status_reason:
                    finding.evidence.add(f"{pod.name}: {pod.status_reason}")

    @staticmethod
    def _is_recent(occurred_at: datetime | None, now: datetime) -> bool:
        if occurred_at is None:
            return False
        return IncidentDetectionService._age(occurred_at, now) <= EVENT_CORRELATION_WINDOW

    @staticmethod
    def _age(timestamp: datetime | None, now: datetime) -> timedelta:
        if timestamp is None:
            return timedelta(0)
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=UTC)
        return max(now - timestamp, timedelta(0))

    @staticmethod
    def _format_age(timestamp: datetime | None, now: datetime | None) -> str:
        if timestamp is None:
            return "unknown"
        age = IncidentDetectionService._age(timestamp, now or datetime.now(UTC))
        minutes = int(age.total_seconds() // 60)
        if minutes < 1:
            return "less than 1m"
        if minutes < 60:
            return f"{minutes}m"
        hours = minutes // 60
        if hours < 24:
            return f"{hours}h"
        return f"{hours // 24}d"
