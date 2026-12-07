from typing import Literal

from pydantic import BaseModel


class ContainerLog(BaseModel):
    pod_name: str
    container_name: str
    previous: bool
    content: str


class IncidentLogsResult(BaseModel):
    status: Literal["available", "empty", "unavailable"]
    message: str
    logs: list[ContainerLog]
    truncated: bool
    tail_lines_per_container: int
    max_bytes_per_container: int
    lookback_seconds: int
