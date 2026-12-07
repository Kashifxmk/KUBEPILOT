export type DashboardSnapshot = {
  cluster: {
    name: string
    provider: string
    region: string
    status: 'healthy' | 'degraded' | 'offline'
    node_count: number
    namespace_count: number
  }
  resource_source: 'mock' | 'kubernetes'
  metrics_status: 'available' | 'unavailable' | 'not_configured'
  active_incidents: number
  healthy_workloads: number
  total_workloads: number
  cpu_percent: number | null
  memory_percent: number | null
  metrics: { time: string; cpu: number; memory: number }[]
  workloads: {
    name: string
    namespace: string
    kind: string
    status: 'healthy' | 'degraded' | 'failing'
    ready_replicas: number
    desired_replicas: number
    cpu_millicores: number | null
    memory_mib: number | null
  }[]
  pods: {
    name: string
    namespace: string
    status: 'running' | 'pending' | 'failed' | 'succeeded' | 'unknown' | 'crash_loop_back_off'
    ready_containers: number
    total_containers: number
    restarts: number
    node_name: string | null
    status_reason: string | null
    created_at: string | null
  }[]
  incidents: {
    id: string
    title: string
    severity: 'critical' | 'warning' | 'info'
    status: 'open' | 'investigating' | 'resolved'
    affected_workload: string
    age: string
    evidence: string[]
  }[]
  events: {
    id: string
    event_type: 'Warning' | 'Normal'
    reason: string
    object_name: string
    namespace: string
    message: string
    occurred_at: string | null
  }[]
}

export type InvestigationResult = {
  status: 'evidence_only' | 'analyzed'
  provider: string | null
  message: string
  context: {
    incident: DashboardSnapshot['incidents'][number]
    cluster: DashboardSnapshot['cluster']
    resource_source: DashboardSnapshot['resource_source']
    metrics_status: DashboardSnapshot['metrics_status']
    evidence: {
      source: 'incident_rule' | 'workload' | 'pod' | 'event' | 'metric'
      detail: string
      occurred_at: string | null
    }[]
    limitations: string[]
    related_pods: (DashboardSnapshot['pods'][number] & {
      container_names: string[]
      restarted_container_names: string[]
    })[]
  }
  analysis: {
    summary: string
    observations: string[]
    suggested_checks: string[]
  } | null
}

export type IncidentLogsResult = {
  status: 'available' | 'empty' | 'unavailable'
  message: string
  logs: {
    pod_name: string
    container_name: string
    previous: boolean
    content: string
  }[]
  truncated: boolean
  tail_lines_per_container: number
  max_bytes_per_container: number
  lookback_seconds: number
}
