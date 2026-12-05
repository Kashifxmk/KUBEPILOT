import logging
import math
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from app.core.config import settings
from app.schemas.dashboard import MetricPoint, MetricsSnapshot

logger = logging.getLogger(__name__)
RANGE_SECONDS = 24 * 60 * 60
STEP_SECONDS = 2 * 60 * 60
MAX_SAMPLE_AGE_SECONDS = STEP_SECONDS + 5 * 60

QUERIES = {
    "cpu": '100 * (1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m])))',
    "memory": (
        "100 * (1 - sum(node_memory_MemAvailable_bytes) "
        "/ sum(node_memory_MemTotal_bytes))"
    ),
}


class PrometheusResponseError(Exception):
    pass


class PrometheusMetricsCollector:
    def __init__(
        self,
        prometheus_url: str | None = None,
        timeout_seconds: float | None = None,
        bearer_token: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._prometheus_url = (
            settings.prometheus_url if prometheus_url is None else prometheus_url
        )
        self._timeout_seconds = (
            settings.prometheus_timeout_seconds
            if timeout_seconds is None
            else timeout_seconds
        )
        self._bearer_token = (
            settings.prometheus_bearer_token if bearer_token is None else bearer_token
        )
        self._transport = transport

    def collect(self) -> MetricsSnapshot:
        prometheus_url = self._prometheus_url
        if not prometheus_url:
            return MetricsSnapshot(
                status="not_configured",
                cpu_percent=None,
                memory_percent=None,
                points=[],
            )

        end = datetime.now(UTC)
        start = end - timedelta(seconds=RANGE_SECONDS)
        try:
            with httpx.Client(
                timeout=self._timeout_seconds,
                transport=self._transport,
                headers=(
                    {"Authorization": f"Bearer {self._bearer_token}"}
                    if self._bearer_token
                    else None
                ),
            ) as session:
                cpu_values = self._query_range(
                    session,
                    prometheus_url,
                    QUERIES["cpu"],
                    start,
                    end,
                )
                memory_values = self._query_range(
                    session,
                    prometheus_url,
                    QUERIES["memory"],
                    start,
                    end,
                )
        except (httpx.HTTPError, PrometheusResponseError, TypeError, ValueError) as exc:
            logger.warning("Prometheus metrics collection failed (%s)", type(exc).__name__)
            return MetricsSnapshot(
                status="unavailable",
                cpu_percent=None,
                memory_percent=None,
                points=[],
            )

        timestamps = sorted(cpu_values.keys() & memory_values.keys())
        if not timestamps or end.timestamp() - timestamps[-1] > MAX_SAMPLE_AGE_SECONDS:
            return MetricsSnapshot(
                status="unavailable",
                cpu_percent=None,
                memory_percent=None,
                points=[],
            )

        points = [
            MetricPoint(
                time=datetime.fromtimestamp(timestamp, UTC).strftime("%H:%M"),
                cpu=cpu_values[timestamp],
                memory=memory_values[timestamp],
            )
            for timestamp in timestamps
        ]
        return MetricsSnapshot(
            status="available",
            cpu_percent=points[-1].cpu,
            memory_percent=points[-1].memory,
            points=points,
        )

    def _query_range(
        self,
        session: httpx.Client,
        prometheus_url: str,
        query: str,
        start: datetime,
        end: datetime,
    ) -> dict[float, float]:
        response = session.get(
            f"{prometheus_url.rstrip('/')}/api/v1/query_range",
            params={
                "query": query,
                "start": start.timestamp(),
                "end": end.timestamp(),
                "step": STEP_SECONDS,
            },
        )
        response.raise_for_status()
        payload: Any = response.json()
        if not isinstance(payload, dict) or payload.get("status") != "success":
            raise PrometheusResponseError("Prometheus returned an unsuccessful query")

        data = payload.get("data")
        series_list = data.get("result") if isinstance(data, dict) else None
        if not isinstance(series_list, list):
            raise PrometheusResponseError("Prometheus response does not contain query results")

        samples: dict[float, list[float]] = {}
        for series in series_list:
            values = series.get("values") if isinstance(series, dict) else None
            if not isinstance(values, list):
                raise PrometheusResponseError("Prometheus response contains an invalid series")
            for sample in values:
                if not isinstance(sample, list) or len(sample) != 2:
                    raise PrometheusResponseError("Prometheus response contains an invalid sample")
                timestamp = float(sample[0])
                value = float(sample[1])
                if math.isfinite(timestamp) and math.isfinite(value):
                    samples.setdefault(timestamp, []).append(value)

        return {
            timestamp: sum(values) / len(values)
            for timestamp, values in samples.items()
        }
