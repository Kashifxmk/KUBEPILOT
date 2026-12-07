from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.dashboard import ClusterSummary, IncidentSummary, PodSummary


class InvestigationEvidence(BaseModel):
    source: Literal["incident_rule", "workload", "pod", "event", "metric"]
    detail: str
    occurred_at: datetime | None = None


class InvestigationContext(BaseModel):
    incident: IncidentSummary
    cluster: ClusterSummary
    resource_source: Literal["mock", "kubernetes"]
    metrics_status: Literal["available", "unavailable", "not_configured"]
    related_pods: list[PodSummary]
    evidence: list[InvestigationEvidence]
    limitations: list[str]


class InvestigationAnalysis(BaseModel):
    summary: str
    observations: list[str]
    suggested_checks: list[str]


class InvestigationResult(BaseModel):
    status: Literal["evidence_only", "analyzed"]
    provider: str | None
    message: str
    context: InvestigationContext
    analysis: InvestigationAnalysis | None = None
