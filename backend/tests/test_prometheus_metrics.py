from datetime import UTC, datetime

import httpx

from app.services.prometheus_metrics import PrometheusMetricsCollector


def test_prometheus_range_queries_produce_aligned_cpu_and_memory_points() -> None:
    timestamp = datetime.now(UTC).timestamp()
    requests = []

    def handle_request(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        value = "42.5" if 'mode="idle"' in request.url.params["query"] else "68.2"
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": {
                    "result": [
                        {
                            "values": [
                                [timestamp - 7200, "35"],
                                [timestamp, value],
                            ]
                        }
                    ]
                },
            },
        )

    collector = PrometheusMetricsCollector(
        "http://prometheus.local",
        bearer_token="test-token",
        transport=httpx.MockTransport(handle_request),
    )

    snapshot = collector.collect()

    assert snapshot.status == "available"
    assert snapshot.cpu_percent == 42.5
    assert snapshot.memory_percent == 68.2
    assert len(snapshot.points) == 2
    assert len(requests) == 2
    assert all(request.url.path == "/api/v1/query_range" for request in requests)
    assert all(request.headers["Authorization"] == "Bearer test-token" for request in requests)


def test_prometheus_metrics_are_explicitly_unavailable_when_not_configured() -> None:
    snapshot = PrometheusMetricsCollector(prometheus_url="").collect()

    assert snapshot.status == "not_configured"
    assert snapshot.cpu_percent is None
    assert snapshot.memory_percent is None
    assert snapshot.points == []


def test_prometheus_api_failure_returns_unavailable_without_mock_fallback() -> None:
    def handle_request(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="backend maintenance")

    collector = PrometheusMetricsCollector(
        "http://prometheus.local",
        transport=httpx.MockTransport(handle_request),
    )

    snapshot = collector.collect()

    assert snapshot.status == "unavailable"
    assert snapshot.cpu_percent is None
    assert snapshot.points == []


def test_stale_prometheus_samples_are_not_returned_as_current_utilization() -> None:
    timestamp = datetime.now(UTC).timestamp() - 3 * 60 * 60

    def handle_request(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": {"result": [{"values": [[timestamp, "50"]]}]},
            },
        )

    collector = PrometheusMetricsCollector(
        "http://prometheus.local",
        transport=httpx.MockTransport(handle_request),
    )

    snapshot = collector.collect()

    assert snapshot.status == "unavailable"
    assert snapshot.cpu_percent is None
    assert snapshot.points == []
