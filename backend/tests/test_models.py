from app.db import models
from app.db.base import Base


def test_initial_schema_covers_core_kubepilot_entities() -> None:
    expected_tables = {
        "users",
        "clusters",
        "namespaces",
        "workloads",
        "kubernetes_events",
        "incident_records",
        "log_entries",
        "metrics_snapshots",
        "remediation_recommendations",
        "remediation_executions",
        "audit_logs",
    }

    assert models.Base is Base
    assert expected_tables <= Base.metadata.tables.keys()
