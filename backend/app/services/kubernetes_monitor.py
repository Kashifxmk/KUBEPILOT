import logging
import os
from urllib.parse import urlsplit

from kubernetes import client, config
from kubernetes.client import ApiException, AppsV1Api, CoreV1Api
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import HTTPError

from app.core.config import settings
from app.schemas.dashboard import (
    ClusterSummary,
    DashboardSnapshot,
    EventSummary,
    PodStatus,
    PodSummary,
    ResourceDiscovery,
    WorkloadSummary,
)
from app.services.incident_detection import IncidentDetectionService
from app.services.monitor import MonitorUnavailableError
from app.services.prometheus_metrics import PrometheusMetricsCollector

logger = logging.getLogger(__name__)
REQUEST_TIMEOUT = 10
LOG_REQUEST_TIMEOUT = 5
EVENT_LIMIT = 200


class KubernetesMonitor:
    def __init__(
        self,
        core_api: CoreV1Api | None = None,
        apps_api: AppsV1Api | None = None,
        cluster_name: str | None = None,
        api_client: client.ApiClient | None = None,
    ) -> None:
        self._api_client = api_client
        if core_api is None or apps_api is None:
            self._core_api, self._apps_api, api_host = self._create_clients()
            self._cluster_name = (
                cluster_name
                or settings.kubernetes_cluster_name
                or urlsplit(api_host).hostname
                or "kubernetes-cluster"
            )
        else:
            self._core_api = core_api
            self._apps_api = apps_api
            self._cluster_name = cluster_name or settings.kubernetes_cluster_name or "kubernetes-cluster"

    def _create_clients(self) -> tuple[CoreV1Api, AppsV1Api, str]:
        configuration = client.Configuration()
        try:
            if os.getenv("KUBERNETES_SERVICE_HOST"):
                config.load_incluster_config(client_configuration=configuration)
            else:
                config.load_kube_config(
                    config_file=settings.kubernetes_config_file,
                    context=settings.kubernetes_context,
                    client_configuration=configuration,
                )
            api_client = client.ApiClient(configuration)
        except (ConfigException, OSError, ValueError) as exc:
            raise MonitorUnavailableError("Unable to load Kubernetes client configuration") from exc

        self._api_client = api_client
        return CoreV1Api(api_client), AppsV1Api(api_client), configuration.host

    def discover_resources(self) -> ResourceDiscovery:
        try:
            nodes = self._core_api.list_node(_request_timeout=REQUEST_TIMEOUT).items
            namespaces = self._core_api.list_namespace(_request_timeout=REQUEST_TIMEOUT).items
            pods = self._core_api.list_pod_for_all_namespaces(
                watch=False,
                _request_timeout=REQUEST_TIMEOUT,
            ).items
            deployments = self._apps_api.list_deployment_for_all_namespaces(
                _request_timeout=REQUEST_TIMEOUT,
            ).items
            stateful_sets = self._apps_api.list_stateful_set_for_all_namespaces(
                _request_timeout=REQUEST_TIMEOUT,
            ).items
            events = self._core_api.list_event_for_all_namespaces(
                limit=EVENT_LIMIT,
                _request_timeout=REQUEST_TIMEOUT,
            ).items
        except (ApiException, HTTPError) as exc:
            logger.warning("Kubernetes resource discovery failed (%s)", type(exc).__name__)
            raise MonitorUnavailableError("Unable to read Kubernetes resources") from exc

        return ResourceDiscovery(
            cluster=self._cluster_summary(nodes, namespaces),
            namespaces=sorted(item.metadata.name for item in namespaces if item.metadata.name),
            workloads=[
                *[self._deployment_summary(item) for item in deployments],
                *[self._stateful_set_summary(item) for item in stateful_sets],
            ],
            pods=[self._pod_summary(item) for item in pods],
            events=[self._event_summary(item) for item in events],
        )

    def get_dashboard_snapshot(self) -> DashboardSnapshot:
        resources = self.discover_resources()
        metrics = PrometheusMetricsCollector().collect()
        incidents = IncidentDetectionService().detect(resources, metrics)
        return DashboardSnapshot(
            cluster=resources.cluster,
            resource_source="kubernetes",
            metrics_status=metrics.status,
            active_incidents=len(incidents),
            healthy_workloads=sum(item.status == "healthy" for item in resources.workloads),
            total_workloads=len(resources.workloads),
            cpu_percent=metrics.cpu_percent,
            memory_percent=metrics.memory_percent,
            metrics=metrics.points,
            workloads=resources.workloads,
            pods=resources.pods,
            incidents=incidents,
            events=resources.events,
        )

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
        try:
            log_content = self._core_api.read_namespaced_pod_log(
                name=pod_name,
                namespace=namespace,
                container=container_name,
                previous=previous,
                tail_lines=tail_lines,
                limit_bytes=limit_bytes,
                since_seconds=since_seconds,
                timestamps=True,
                _request_timeout=LOG_REQUEST_TIMEOUT,
            )
        except (ApiException, HTTPError) as exc:
            logger.warning("Kubernetes pod log retrieval failed (%s)", type(exc).__name__)
            raise MonitorUnavailableError("Unable to read Kubernetes pod logs") from exc
        return log_content or ""

    def close(self) -> None:
        if self._api_client is not None:
            self._api_client.close()

    def _cluster_summary(self, nodes: list, namespaces: list) -> ClusterSummary:
        ready_nodes = 0
        for node in nodes:
            conditions = getattr(getattr(node, "status", None), "conditions", None) or []
            if any(condition.type == "Ready" and condition.status == "True" for condition in conditions):
                ready_nodes += 1
        node_count = len(nodes)
        return ClusterSummary(
            name=self._cluster_name,
            provider="Kubernetes",
            region="unknown",
            status="healthy" if node_count > 0 and ready_nodes == node_count else "degraded",
            node_count=node_count,
            namespace_count=len(namespaces),
        )

    @staticmethod
    def _deployment_summary(item) -> WorkloadSummary:
        return KubernetesMonitor._workload_summary(
            item,
            kind="Deployment",
            ready_replicas=getattr(item.status, "ready_replicas", None) or 0,
            desired_replicas=KubernetesMonitor._desired_replicas(item.spec),
        )

    @staticmethod
    def _stateful_set_summary(item) -> WorkloadSummary:
        return KubernetesMonitor._workload_summary(
            item,
            kind="StatefulSet",
            ready_replicas=getattr(item.status, "ready_replicas", None) or 0,
            desired_replicas=KubernetesMonitor._desired_replicas(item.spec),
        )

    @staticmethod
    def _desired_replicas(spec) -> int:
        replicas = getattr(spec, "replicas", None)
        return 1 if replicas is None else replicas

    @staticmethod
    def _workload_summary(item, kind: str, ready_replicas: int, desired_replicas: int) -> WorkloadSummary:
        if ready_replicas >= desired_replicas:
            status = "healthy"
        elif ready_replicas == 0:
            status = "failing"
        else:
            status = "degraded"
        return WorkloadSummary(
            name=item.metadata.name,
            namespace=item.metadata.namespace or "default",
            kind=kind,
            status=status,
            ready_replicas=ready_replicas,
            desired_replicas=desired_replicas,
            cpu_millicores=None,
            memory_mib=None,
        )

    @staticmethod
    def _pod_summary(item) -> PodSummary:
        pod_status = item.status
        container_statuses = getattr(pod_status, "container_statuses", None) or []
        waiting_reasons = [
            status.state.waiting.reason
            for status in container_statuses
            if getattr(getattr(status, "state", None), "waiting", None)
            and status.state.waiting.reason
        ]
        unschedulable = next(
            (
                condition.reason
                for condition in (getattr(pod_status, "conditions", None) or [])
                if condition.type == "PodScheduled" and condition.status == "False" and condition.reason
            ),
            None,
        )
        phase = str(getattr(pod_status, "phase", None) or "Unknown").lower()
        if "CrashLoopBackOff" in waiting_reasons:
            status: PodStatus = "crash_loop_back_off"
        elif phase == "running":
            status = "running"
        elif phase == "pending":
            status = "pending"
        elif phase == "failed":
            status = "failed"
        elif phase == "succeeded":
            status = "succeeded"
        else:
            status = "unknown"

        containers = getattr(getattr(item, "spec", None), "containers", None) or []
        created_at = getattr(item.metadata, "creation_timestamp", None)
        return PodSummary(
            name=item.metadata.name,
            namespace=item.metadata.namespace or "cluster",
            status=status,
            ready_containers=sum(bool(container.ready) for container in container_statuses),
            total_containers=len(containers),
            container_names=[container.name for container in containers if container.name],
            restarted_container_names=[
                container.name
                for container in container_statuses
                if container.name and (container.restart_count or 0) > 0
            ],
            restarts=sum(container.restart_count or 0 for container in container_statuses),
            node_name=getattr(item.spec, "node_name", None),
            status_reason=(
                waiting_reasons[0]
                if waiting_reasons
                else unschedulable or getattr(pod_status, "reason", None)
            ),
            created_at=created_at,
        )

    @staticmethod
    def _event_summary(item) -> EventSummary:
        involved_object = getattr(item, "involved_object", None)
        return EventSummary(
            id=item.metadata.uid or item.metadata.name,
            event_type="Warning" if item.type == "Warning" else "Normal",
            reason=item.reason or "Unknown",
            object_name=getattr(involved_object, "name", None) or "unknown",
            namespace=item.metadata.namespace or "default",
            message=item.message or "",
            occurred_at=(
                getattr(item, "event_time", None)
                or getattr(item, "last_timestamp", None)
                or getattr(item, "first_timestamp", None)
            ),
        )

