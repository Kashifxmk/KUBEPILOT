from typing import Protocol

from app.schemas.dashboard import DashboardSnapshot, EventSummary, PodSummary, WorkloadSummary
from app.schemas.investigation import (
    InvestigationAnalysis,
    InvestigationContext,
    InvestigationEvidence,
    InvestigationResult,
)


class InvestigationProvider(Protocol):
    name: str

    def analyze(self, context: InvestigationContext) -> InvestigationAnalysis: ...


class IncidentNotFoundError(Exception):
    pass


class InvestigationService:
    def __init__(self, provider: InvestigationProvider | None = None) -> None:
        self._provider = provider

    def investigate(self, snapshot: DashboardSnapshot, incident_id: str) -> InvestigationResult:
        incident = next((item for item in snapshot.incidents if item.id == incident_id), None)
        if incident is None:
            raise IncidentNotFoundError(incident_id)

        workload = next(
            (item for item in snapshot.workloads if item.name == incident.affected_workload),
            None,
        )
        namespace = self._incident_namespace(incident.id, workload)
        evidence = [
            InvestigationEvidence(source="incident_rule", detail=detail)
            for detail in incident.evidence
        ]
        limitations: list[str] = [
            "Logs are fetched separately and only when requested; they are not included in this evidence response.",
        ]

        if workload is not None:
            namespace = workload.namespace
            evidence.append(
                InvestigationEvidence(
                    source="workload",
                    detail=(
                        f"{workload.kind} {workload.namespace}/{workload.name} has "
                        f"{workload.ready_replicas}/{workload.desired_replicas} ready replicas "
                        f"and is {workload.status}."
                    ),
                )
            )
        else:
            limitations.append(
                f"No matching workload summary was found for {incident.affected_workload}."
            )

        matching_pods = [
            pod
            for pod in snapshot.pods
            if namespace is not None
            and pod.namespace == namespace
            and (
                pod.name == incident.affected_workload
                or pod.name.startswith(f"{incident.affected_workload}-")
            )
        ]
        for pod in matching_pods:
            detail = (
                f"Pod {pod.namespace}/{pod.name} is {pod.status}, "
                f"{pod.ready_containers}/{pod.total_containers} containers ready, "
                f"{pod.restarts} restarts."
            )
            if pod.status_reason:
                detail += f" Status reason: {pod.status_reason}."
            evidence.append(
                InvestigationEvidence(
                    source="pod",
                    detail=detail,
                    occurred_at=pod.created_at,
                )
            )

        matching_events = [
            event
            for event in snapshot.events
            if self._event_matches(event, incident.affected_workload, namespace, matching_pods)
        ]
        for event in matching_events:
            evidence.append(
                InvestigationEvidence(
                    source="event",
                    detail=f"{event.event_type} event {event.reason}: {event.message}",
                    occurred_at=event.occurred_at,
                )
            )

        if snapshot.metrics_status == "available":
            for name, value in (
                ("CPU", snapshot.cpu_percent),
                ("Memory", snapshot.memory_percent),
            ):
                if value is not None:
                    evidence.append(
                        InvestigationEvidence(
                            source="metric",
                            detail=f"Cluster-wide {name} utilization is {value:.1f}%.",
                        )
                    )
            limitations.append(
                "CPU and memory utilization are cluster-wide and cannot be attributed to this workload."
            )
        else:
            limitations.append(
                f"Cluster usage metrics are {snapshot.metrics_status}; no utilization measurements are available."
            )

        context = InvestigationContext(
            incident=incident,
            cluster=snapshot.cluster,
            resource_source=snapshot.resource_source,
            metrics_status=snapshot.metrics_status,
            related_pods=matching_pods,
            evidence=evidence,
            limitations=limitations,
        )
        analysis = self._provider.analyze(context) if self._provider is not None else None
        return InvestigationResult(
            status="analyzed" if analysis is not None else "evidence_only",
            provider=self._provider.name if self._provider is not None else None,
            message=(
                "Analysis was generated from the current evidence."
                if analysis is not None
                else "AI analysis is not configured. Evidence was gathered locally; no cluster data was sent to an AI service."
            ),
            context=context,
            analysis=analysis,
        )

    @staticmethod
    def _incident_namespace(
        incident_id: str,
        workload: WorkloadSummary | None,
    ) -> str | None:
        if workload is not None:
            return workload.namespace
        namespace, separator, _ = incident_id.partition(":")
        return namespace if separator else None

    @staticmethod
    def _event_matches(
        event: EventSummary,
        workload_name: str,
        namespace: str | None,
        matching_pods: list[PodSummary],
    ) -> bool:
        if namespace is None or event.namespace != namespace:
            return False
        return event.object_name == workload_name or any(
            event.object_name == pod.name for pod in matching_pods
        )
