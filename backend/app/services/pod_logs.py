from typing import Literal, Protocol, runtime_checkable

from app.schemas.investigation import InvestigationContext
from app.schemas.pod_logs import ContainerLog, IncidentLogsResult
LOG_TAIL_LINES = 100
MAX_LOG_BYTES_PER_CONTAINER = 20_000
LOG_LOOKBACK_SECONDS = 900
MAX_LOG_PODS = 3
MAX_CONTAINERS_PER_POD = 2
MAX_TOTAL_LOG_CHARACTERS = 80_000


@runtime_checkable
class PodLogReader(Protocol):
    def get_pod_log(
        self,
        namespace: str,
        pod_name: str,
        container_name: str,
        previous: bool,
        tail_lines: int,
        limit_bytes: int,
        since_seconds: int,
    ) -> str: ...


class PodLogsService:
    def collect(
        self,
        context: InvestigationContext,
        log_reader: PodLogReader | None,
    ) -> IncidentLogsResult:
        if context.resource_source == "mock":
            return self._result(
                "unavailable",
                "Pod log collection requires a live Kubernetes provider; mock mode does not fabricate log content.",
                [],
                False,
            )

        if log_reader is None:
            return self._result(
                "unavailable",
                "The configured cluster provider does not support pod log collection.",
                [],
                False,
            )

        eligible_pods = [
            pod
            for pod in context.related_pods
            if pod.status not in {"pending", "unknown"} and pod.container_names
        ]
        selected_pods = eligible_pods[:MAX_LOG_PODS]
        truncated = len(selected_pods) < len(eligible_pods)
        if not selected_pods:
            return self._result(
                "empty",
                "No running or previously run containers matched this incident.",
                [],
                False,
            )

        logs: list[ContainerLog] = []
        remaining_characters = MAX_TOTAL_LOG_CHARACTERS
        for pod in selected_pods:
            containers = pod.container_names[:MAX_CONTAINERS_PER_POD]
            truncated = truncated or len(containers) < len(pod.container_names)
            for container_name in containers:
                previous = (
                    pod.status == "crash_loop_back_off"
                    and container_name in pod.restarted_container_names
                )
                content = log_reader.get_pod_log(
                    namespace=pod.namespace,
                    pod_name=pod.name,
                    container_name=container_name,
                    previous=previous,
                    tail_lines=LOG_TAIL_LINES,
                    limit_bytes=MAX_LOG_BYTES_PER_CONTAINER,
                    since_seconds=LOG_LOOKBACK_SECONDS,
                )
                if not content:
                    continue
                if len(content) > remaining_characters:
                    content = content[:remaining_characters]
                    truncated = True
                if content:
                    logs.append(
                        ContainerLog(
                            pod_name=pod.name,
                            container_name=container_name,
                            previous=previous,
                            content=content,
                        )
                    )
                    remaining_characters -= len(content)
                if remaining_characters == 0:
                    truncated = True
                    break
            if remaining_characters == 0:
                break

        if logs:
            return self._result("available", "Recent pod logs were collected on demand.", logs, truncated)
        return self._result("empty", "The matching containers returned no recent log lines.", [], truncated)

    @staticmethod
    def _result(
        status: Literal["available", "empty", "unavailable"],
        message: str,
        logs: list[ContainerLog],
        truncated: bool,
    ) -> IncidentLogsResult:
        return IncidentLogsResult(
            status=status,
            message=message,
            logs=logs,
            truncated=truncated,
            tail_lines_per_container=LOG_TAIL_LINES,
            max_bytes_per_container=MAX_LOG_BYTES_PER_CONTAINER,
            lookback_seconds=LOG_LOOKBACK_SECONDS,
        )
