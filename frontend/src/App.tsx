import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import {
  Activity,
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  Bell,
  Boxes,
  ChevronDown,
  CircleHelp,
  Clock3,
  Command,
  Cpu,
  ExternalLink,
  GitBranch,
  LayoutDashboard,
  LifeBuoy,
  ListFilter,
  MoreHorizontal,
  Network,
  Plus,
  Radio,
  Search,
  Server,
  Settings,
  ShieldCheck,
  Sparkles,
  TerminalSquare,
  Workflow,
  X,
  Zap,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { DashboardSnapshot, IncidentLogsResult, InvestigationResult } from './types'

const API_URL = import.meta.env.VITE_API_URL ?? ''

type DialogContent = 'generic' | 'docs' | 'settings' | 'search' | 'notifications' | 'assistant'

function App() {
  const [dashboard, setDashboard] = useState<DashboardSnapshot | null>(null)
  const [error, setError] = useState('')
  const [dialog, setDialog] = useState<{ title: string; description: string; content: DialogContent } | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [notificationsEnabled, setNotificationsEnabled] = useState(true)
  const [refreshEnabled, setRefreshEnabled] = useState(true)
  const [investigation, setInvestigation] = useState<InvestigationResult | null>(null)
  const [investigationLoading, setInvestigationLoading] = useState(false)
  const [investigationError, setInvestigationError] = useState('')
  const [incidentLogs, setIncidentLogs] = useState<IncidentLogsResult | null>(null)
  const [logsLoading, setLogsLoading] = useState(false)
  const [logsError, setLogsError] = useState('')

  const showDialog = (title: string, description: string, content: DialogContent = 'generic') => {
    setDialog({ title, description, content })
  }

  const navigateToSection = (section: string) => {
    setDialog(null)
    document.getElementById(section)?.scrollIntoView({ behavior: 'smooth' })
    window.history.replaceState(null, '', `#${section}`)
  }

  const openAssistant = () => {
    setInvestigation(null)
    setInvestigationError('')
    setIncidentLogs(null)
    setLogsError('')
    showDialog('Investigate an incident', 'Review current cluster evidence. No data is sent to an AI service.', 'assistant')
  }

  const investigateIncident = async (incidentId: string) => {
    setInvestigation(null)
    setInvestigationError('')
    setIncidentLogs(null)
    setLogsError('')
    setInvestigationLoading(true)
    try {
      const response = await fetch(
        `${API_URL}/api/v1/dashboard/incidents/${encodeURIComponent(incidentId)}/investigation`,
      )
      if (!response.ok) throw new Error(`Investigation API returned ${response.status}`)
      setInvestigation(await response.json() as InvestigationResult)
    } catch (cause: unknown) {
      setInvestigationError(cause instanceof Error ? cause.message : 'Unable to load incident evidence')
    } finally {
      setInvestigationLoading(false)
    }
  }

  const loadIncidentLogs = async (incidentId: string) => {
    setIncidentLogs(null)
    setLogsError('')
    setLogsLoading(true)
    try {
      const response = await fetch(
        `${API_URL}/api/v1/dashboard/incidents/${encodeURIComponent(incidentId)}/logs`,
      )
      if (!response.ok) throw new Error(`Incident logs API returned ${response.status}`)
      setIncidentLogs(await response.json() as IncidentLogsResult)
    } catch (cause: unknown) {
      setLogsError(cause instanceof Error ? cause.message : 'Unable to load incident logs')
    } finally {
      setLogsLoading(false)
    }
  }

  useEffect(() => {
    const controller = new AbortController()
    const loadDashboard = () => {
      fetch(`${API_URL}/api/v1/dashboard`, { signal: controller.signal })
        .then((response) => {
          if (!response.ok) throw new Error(`Dashboard API returned ${response.status}`)
          return response.json() as Promise<DashboardSnapshot>
        })
        .then(setDashboard)
        .catch((cause: unknown) => {
          if (cause instanceof DOMException && cause.name === 'AbortError') return
          setError(cause instanceof Error ? cause.message : 'Unable to load dashboard data')
        })
    }
    loadDashboard()
    const refreshTimer = refreshEnabled ? window.setInterval(loadDashboard, 60_000) : undefined
    return () => {
      controller.abort()
      if (refreshTimer !== undefined) window.clearInterval(refreshTimer)
    }
  }, [refreshEnabled])

  useEffect(() => {
    if (!dialog) return
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setDialog(null)
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [dialog])

  useEffect(() => {
    const openSearchShortcut = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setSearchQuery('')
        setDialog({ title: 'Search dashboard', description: 'Find a dashboard section.', content: 'search' })
      }
    }
    window.addEventListener('keydown', openSearchShortcut)
    return () => window.removeEventListener('keydown', openSearchShortcut)
  }, [])

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><Command size={18} strokeWidth={2.4} /></div>
          <span>Kube<span className="brand-light">Pilot</span></span>
          <span className="brand-version">BETA</span>
        </div>

        <button className="workspace-switcher" onClick={() => showDialog('Workspace', 'Northstar Labs is the active workspace. Workspace switching is not configured in this local demo.')}>
          <span className="workspace-avatar">N</span>
          <span className="workspace-copy"><strong>Northstar Labs</strong><small>Platform team</small></span>
          <ChevronDown size={15} />
        </button>

        <div className="nav-label">WORKSPACE</div>
        <nav className="nav-list" aria-label="Main navigation">
          <a className="nav-item active" href="#overview"><LayoutDashboard size={17} /> Overview <span className="nav-active-dot" /></a>
          <a className="nav-item" href="#clusters"><Boxes size={17} /> Clusters <span className="nav-count">3</span></a>
          <a className="nav-item" href="#workloads"><Workflow size={17} /> Workloads</a>
          <a className="nav-item" href="#incidents"><AlertTriangle size={17} /> Incidents <span className="nav-count alert-count">{dashboard?.active_incidents ?? '—'}</span></a>
          <a className="nav-item" href="#events"><Activity size={17} /> Events</a>
          <button className="nav-item" onClick={() => showDialog('Logs', 'Log streaming is not connected yet. Configure a log provider to view cluster logs here.')}><TerminalSquare size={17} /> Logs</button>
        </nav>

        <div className="nav-label nav-label-spaced">OBSERVABILITY</div>
        <nav className="nav-list" aria-label="Observability navigation">
          <a className="nav-item" href="#metrics"><Radio size={17} /> Metrics</a>
          <button className="nav-item" onClick={() => showDialog('Topology', 'Topology visualization is not available in this demo yet.')}><Network size={17} /> Topology</button>
          <button className="nav-item" onClick={() => showDialog('Deployments', 'Deployment history is not connected yet.')}><GitBranch size={17} /> Deployments</button>
        </nav>

        <div className="sidebar-bottom">
          <div className="help-card">
            <div className="help-icon"><Sparkles size={16} /></div>
            <strong>Need a hand?</strong>
            <p>Ask KubePilot AI to investigate an issue.</p>
            <button className="help-link" onClick={openAssistant}>Open assistant <ArrowUpRight size={13} /></button>
          </div>
          <button className="nav-item bottom-nav" onClick={() => showDialog('Settings', 'Manage local dashboard preferences.', 'settings')}><Settings size={17} /> Settings</button>
          <div className="user-profile">
            <div className="user-avatar">AK</div>
            <span className="workspace-copy"><strong>Alex Kim</strong><small>Site reliability engineer</small></span>
            <button className="profile-menu" aria-label="Profile options" onClick={() => showDialog('Profile', 'Signed in locally as Alex Kim. Account management is not configured in this demo.')}><MoreHorizontal size={17} /></button>
          </div>
        </div>
      </aside>

      <main className="main-content" id="overview">
        <header className="topbar">
          <div className="breadcrumbs"><span>Workspace</span><span className="crumb-slash">/</span><strong>Overview</strong></div>
          <div className="topbar-actions">
            <button className="search-trigger" onClick={() => showDialog('Search dashboard', 'Find a dashboard section.', 'search')}><Search size={15} /><span>Search anything...</span><kbd>⌘ K</kbd></button>
            <button className="icon-button notification-button" aria-label="Notifications" onClick={() => showDialog('Notifications', 'Recent cluster incidents that may need your attention.', 'notifications')}><Bell size={17} />{notificationsEnabled && dashboard?.active_incidents ? <i /> : null}</button>
            <div className="topbar-divider" />
            <button className="docs-button" onClick={() => showDialog('KubePilot docs', 'Quick links and information about this dashboard.', 'docs')}><CircleHelp size={16} /><span>Docs</span><ExternalLink size={12} /></button>
          </div>
        </header>

        {error && <div className="error-banner" role="alert">Couldn’t load live dashboard data: {error}. Check that the API is running.</div>}
        {!dashboard && !error && <div className="loading-banner">Connecting to your cluster workspace…</div>}
        {dashboard && (
          <>
            <section className="page-heading">
              <div>
                <div className="eyebrow"><span className="eyebrow-line" /> CLUSTER OPERATIONS</div>
                <h1>Good morning, Alex <span className="wave">✦</span></h1>
                <p className="page-subtitle">Here’s what’s happening across your infrastructure today.</p>
              </div>
              <div className="heading-actions">
                <button className="outline-button" onClick={() => showDialog('Time range', 'The local dashboard currently displays the API’s available time range: last 24 hours.')}><Clock3 size={15} /> Last 24 hours <ChevronDown size={14} /></button>
                <button className="primary-button" onClick={() => showDialog('Add cluster', 'Cluster registration is not connected yet. The dashboard currently uses the configured mock or read-only Kubernetes provider.')}><Plus size={16} /> Add cluster</button>
              </div>
            </section>

            <section className="cluster-banner" id="clusters">
              <div className="cluster-leading">
                <div className="cluster-icon"><Boxes size={19} /></div>
                <div>
                  <div className="cluster-title-row"><h2>{dashboard.cluster.name}</h2><span className="environment-tag">PRODUCTION</span></div>
                  <div className="cluster-subtitle">{dashboard.cluster.provider} <span>·</span> {dashboard.cluster.region} <span>·</span> {dashboard.cluster.node_count} nodes</div>
                </div>
              </div>
              <div className="cluster-health"><span className={`health-dot ${dashboard.cluster.status}`} /><span className="health-copy"><strong>{dashboard.cluster.status === 'healthy' ? 'All systems operational' : 'Cluster needs attention'}</strong><small>Last synced just now</small></span></div>
              <button className="cluster-menu" aria-label="Cluster options" onClick={() => showDialog('Cluster options', `Current cluster: ${dashboard.cluster.name}. Cluster management actions are not configured in this demo.`)}><MoreHorizontal size={19} /></button>
            </section>

            <section className="stats-grid" aria-label="Cluster summary">
              <StatCard label="Active incidents" value={String(dashboard.active_incidents).padStart(2, '0')} detail={dashboard.resource_source === 'mock' ? '2 need attention' : 'Live rule findings'} icon={<AlertTriangle size={17} />} tone="red" trend={dashboard.resource_source === 'mock' ? 'up' : undefined} trendText={dashboard.resource_source === 'mock' ? '2 new' : undefined} />
              <StatCard label="Healthy workloads" value={`${dashboard.healthy_workloads}/${dashboard.total_workloads}`} detail={`Across ${dashboard.cluster.namespace_count} namespaces`} icon={<ShieldCheck size={17} />} tone="green" trend={dashboard.resource_source === 'mock' ? 'up' : undefined} trendText={dashboard.resource_source === 'mock' ? '8.2%' : undefined} />
              <StatCard label="CPU utilization" value={dashboard.cpu_percent === null ? '—' : `${dashboard.cpu_percent.toFixed(1)}%`} detail={dashboard.metrics_status === 'not_configured' ? 'Prometheus not configured' : dashboard.metrics_status === 'unavailable' ? 'Prometheus unavailable' : 'Cluster-wide average'} icon={<Cpu size={17} />} tone="blue" trend={dashboard.resource_source === 'mock' ? 'down' : undefined} trendText={dashboard.resource_source === 'mock' ? '4.1%' : undefined} />
              <StatCard label="Memory utilization" value={dashboard.memory_percent === null ? '—' : `${dashboard.memory_percent.toFixed(1)}%`} detail={dashboard.metrics_status === 'not_configured' ? 'Prometheus not configured' : dashboard.metrics_status === 'unavailable' ? 'Prometheus unavailable' : 'Cluster-wide average'} icon={<Server size={17} />} tone="purple" trend={dashboard.resource_source === 'mock' ? 'up' : undefined} trendText={dashboard.resource_source === 'mock' ? '2.6%' : undefined} />
            </section>

            <section className="content-grid">
              <article className="panel metrics-panel" id="metrics">
                <div className="panel-heading">
                  <div><h3>Resource utilization</h3><p>Cluster resource consumption over time</p></div>
                  <button className="select-button" onClick={() => showDialog('Node filter', 'Node-specific metric series are not available from the current dashboard API. Showing all nodes.')} >All nodes <ChevronDown size={14} /></button>
                </div>
                {dashboard.metrics.length > 0 && <div className="chart-legend">
                  <span><i className="legend-dot cpu-dot" /> CPU <strong>{dashboard.cpu_percent}%</strong></span>
                  <span><i className="legend-dot memory-dot" /> Memory <strong>{dashboard.memory_percent}%</strong></span>
                </div>}
                {dashboard.metrics.length > 0 ? <div className="chart-wrap">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={dashboard.metrics} margin={{ top: 10, right: 7, left: -18, bottom: 0 }}>
                      <defs>
                        <linearGradient id="cpuFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#52b5ff" stopOpacity={0.19} /><stop offset="95%" stopColor="#52b5ff" stopOpacity={0} /></linearGradient>
                        <linearGradient id="memoryFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#9b83ff" stopOpacity={0.16} /><stop offset="95%" stopColor="#9b83ff" stopOpacity={0} /></linearGradient>
                      </defs>
                      <CartesianGrid stroke="#202a3a" strokeDasharray="3 5" vertical={false} />
                      <XAxis dataKey="time" axisLine={false} tickLine={false} tick={{ fill: '#77849a', fontSize: 11 }} dy={10} />
                      <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} axisLine={false} tickLine={false} tick={{ fill: '#77849a', fontSize: 11 }} tickFormatter={(value: number) => `${value}%`} />
                      <Tooltip contentStyle={{ background: '#111a28', border: '1px solid #293549', borderRadius: 9, color: '#edf2f8', fontSize: 12 }} />
                      <Area type="monotone" dataKey="cpu" name="CPU" stroke="#52b5ff" strokeWidth={2} fill="url(#cpuFill)" />
                      <Area type="monotone" dataKey="memory" name="Memory" stroke="#9b83ff" strokeWidth={2} fill="url(#memoryFill)" />
                    </AreaChart>
                  </ResponsiveContainer>
                </div> : <div className="chart-empty">{dashboard.metrics_status === 'not_configured' ? 'Usage metrics aren’t available from the Kubernetes API alone. Configure Prometheus to collect CPU and memory utilization.' : 'Prometheus did not return usable data. Check its URL, query permissions, and node-exporter metrics.'}</div>}
                <div className="chart-footnote"><span><i className="live-dot" /> {dashboard.resource_source === 'mock' ? 'Mock metrics' : 'Kubernetes API'}</span><span>{dashboard.metrics.length ? 'Updated just now' : 'Usage metrics unavailable'}</span></div>
              </article>

              <article className="panel incidents-panel" id="incidents">
                <div className="panel-heading">
                  <div><h3>Active incidents <span className="heading-count">{dashboard.active_incidents}</span></h3><p>Issues that may need your attention</p></div>
                  <div className="incident-actions">
                    <button className="text-button" onClick={openAssistant}><Sparkles size={13} /> Investigate</button>
                    <button className="text-button" onClick={() => navigateToSection('incidents')}>View all <ArrowUpRight size={14} /></button>
                  </div>
                </div>
                <div className="incident-list">
                  {dashboard.incidents.map((incident) => (
                    <div className="incident-row" key={incident.id}>
                      <div className={`incident-indicator ${incident.severity}`}><AlertTriangle size={14} /></div>
                      <div className="incident-info"><div className="incident-title">{incident.title}</div><div className="incident-meta"><span>{incident.id}</span><i />{incident.affected_workload}</div>{incident.evidence.slice(0, 1).map((item) => <div className="incident-evidence" key={item}>{item}</div>)}</div>
                      <div className="incident-time">{incident.age}</div>
                    </div>
                  ))}
                  {dashboard.incidents.length === 0 && <div className="incident-empty">No active rule findings.</div>}
                </div>
                <button className="incident-footer" onClick={() => navigateToSection('incidents')}>Open incident center <ArrowUpRight size={14} /></button>
              </article>
            </section>

            <section className="panel pods-panel" id="pods">
              <div className="panel-heading">
                <div><h3>Pod monitoring <span className="heading-count">{dashboard.pods.length}</span></h3><p>Pod phase, readiness, and restart counts from the selected cluster</p></div>
                <span className={`source-tag ${dashboard.resource_source}`}>{dashboard.resource_source === 'mock' ? 'MOCK DATA' : 'LIVE CLUSTER'}</span>
              </div>
              <div className="workload-table-wrap">
                <table className="workload-table pod-table">
                  <thead><tr><th>POD</th><th>NAMESPACE</th><th>PHASE</th><th>READY</th><th>RESTARTS</th><th>NODE / REASON</th></tr></thead>
                  <tbody>
                    {dashboard.pods.map((pod) => (
                      <tr key={`${pod.namespace}/${pod.name}`}>
                        <td><div className="workload-name"><span className={`workload-icon ${pod.status === 'running' || pod.status === 'succeeded' ? 'healthy' : pod.status === 'pending' ? 'degraded' : 'failing'}`}><Boxes size={14} /></span><span><strong>{pod.name}</strong><small>{pod.created_at ? new Date(pod.created_at).toLocaleString() : 'Creation time unavailable'}</small></span></div></td>
                        <td><span className="namespace-label">{pod.namespace}</span></td>
                        <td><span className={`status-pill ${pod.status === 'running' || pod.status === 'succeeded' ? 'healthy' : pod.status === 'pending' ? 'degraded' : 'failing'}`}><i />{pod.status.replace(/_/g, ' ')}</span></td>
                        <td>{pod.ready_containers}/{pod.total_containers}</td>
                        <td className={pod.restarts > 0 ? 'replica-warning' : ''}>{pod.restarts}</td>
                        <td><div className="resource-cell"><span>{pod.node_name ?? 'Not scheduled'}</span>{pod.status_reason && <><i /><span>{pod.status_reason}</span></>}</div></td>
                      </tr>
                    ))}
                    {dashboard.pods.length === 0 && <tr><td className="empty-table" colSpan={6}>No pods were returned for this cluster.</td></tr>}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="content-grid lower-grid">
              <article className="panel workloads-panel" id="workloads">
                <div className="panel-heading">
                  <div><h3>Workload health</h3><p>Monitor deployments across your namespaces</p></div>
                  <div className="table-actions"><button className="icon-button small-icon" aria-label="Filter workloads" onClick={() => showDialog('Filter workloads', 'Workload filtering is not available yet. The table shows the first four workloads returned by the API.')}><ListFilter size={15} /></button><button className="text-button" onClick={() => navigateToSection('workloads')}>All workloads <ArrowUpRight size={14} /></button></div>
                </div>
                <div className="workload-table-wrap">
                  <table className="workload-table">
                    <thead><tr><th>WORKLOAD</th><th>NAMESPACE</th><th>STATUS</th><th>READY</th><th>CPU / MEMORY</th><th /></tr></thead>
                    <tbody>
                      {dashboard.workloads.slice(0, 4).map((workload) => (
                        <tr key={workload.name}>
                          <td><div className="workload-name"><span className={`workload-icon ${workload.status}`}><Workflow size={14} /></span><span><strong>{workload.name}</strong><small>{workload.kind}</small></span></div></td>
                          <td><span className="namespace-label">{workload.namespace}</span></td>
                          <td><span className={`status-pill ${workload.status}`}><i />{workload.status}</span></td>
                          <td><span className={workload.ready_replicas < workload.desired_replicas ? 'replica-warning' : ''}>{workload.ready_replicas}<span className="replica-divider">/</span>{workload.desired_replicas}</span></td>
                          <td><div className="resource-cell"><span>{workload.cpu_millicores}m</span><i /><span>{workload.memory_mib} Mi</span></div></td>
                          <td><button className="row-menu" aria-label={`More options for ${workload.name}`} onClick={() => showDialog(workload.name, `${workload.kind} in ${workload.namespace}. Workload actions are read-only in this dashboard.`)}><MoreHorizontal size={16} /></button></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </article>

              <article className="panel events-panel" id="events">
                <div className="panel-heading">
                  <div><h3>Recent events</h3><p>Latest activity from your cluster</p></div>
                  <button className="icon-button small-icon" aria-label="Event options" onClick={() => showDialog('Event options', 'Events are currently shown in newest-first order. Event controls are not available yet.')}><MoreHorizontal size={17} /></button>
                </div>
                <div className="event-list">
                  {dashboard.events.slice(0, 4).map((event) => (
                    <div className="event-row" key={event.id}>
                      <div className={`event-marker ${event.event_type.toLowerCase()}`}>{event.event_type === 'Warning' ? <AlertTriangle size={13} /> : <Zap size={13} />}</div>
                      <div className="event-content"><div className="event-title"><strong>{event.reason}</strong><span>{event.namespace}</span></div><p>{event.message}</p><small>{event.object_name}</small></div>
                    </div>
                  ))}
                </div>
                <button className="events-footer" onClick={() => navigateToSection('events')}>View event stream <ArrowUpRight size={14} /></button>
              </article>
            </section>
            <footer className="dashboard-footer"><span><i className="live-dot" /> All systems connected</span><span>KubePilot mock environment <b>·</b> API v0.1.0</span></footer>
          </>
        )}
      </main>
      <button className="floating-help" aria-label="Support" onClick={() => showDialog('Support', 'For help, review the dashboard documentation or check the API health endpoint at /healthz.', 'docs')}><LifeBuoy size={17} /></button>

      {dialog && (
        <div className="dialog-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setDialog(null)
        }}>
          <section className="app-dialog" role="dialog" aria-modal="true" aria-labelledby="dialog-title">
            <header className="dialog-header">
              <div><h2 id="dialog-title">{dialog.title}</h2><p>{dialog.description}</p></div>
              <button className="icon-button dialog-close" aria-label="Close dialog" onClick={() => setDialog(null)}><X size={17} /></button>
            </header>
            {dialog.content === 'settings' && (
              <div className="dialog-options">
                <label><span><strong>Dashboard auto-refresh</strong><small>Fetch updated dashboard data every minute.</small></span><input type="checkbox" checked={refreshEnabled} onChange={(event) => setRefreshEnabled(event.target.checked)} /></label>
                <label><span><strong>Incident notifications</strong><small>Show the notification indicator for active incidents.</small></span><input type="checkbox" checked={notificationsEnabled} onChange={(event) => setNotificationsEnabled(event.target.checked)} /></label>
                <p className="dialog-note">Preferences are stored for this page session only.</p>
              </div>
            )}
            {dialog.content === 'docs' && (
              <div className="dialog-link-list">
                <button onClick={() => navigateToSection('overview')}>Dashboard overview <ArrowUpRight size={14} /></button>
                <button onClick={() => navigateToSection('clusters')}>Cluster status <ArrowUpRight size={14} /></button>
                <button onClick={() => navigateToSection('metrics')}>Metrics and resource usage <ArrowUpRight size={14} /></button>
                <button onClick={() => navigateToSection('workloads')}>Workload health <ArrowUpRight size={14} /></button>
                <button onClick={() => navigateToSection('events')}>Incidents and events <ArrowUpRight size={14} /></button>
              </div>
            )}
            {dialog.content === 'search' && (
              <div className="search-dialog-content">
                <label className="dialog-search"><Search size={16} /><input autoFocus value={searchQuery} onChange={(event) => setSearchQuery(event.target.value)} placeholder="Search dashboard sections…" /></label>
                <div className="dialog-link-list">
                  {[
                    ['Overview', 'overview'],
                    ['Clusters', 'clusters'],
                    ['Metrics', 'metrics'],
                    ['Incidents', 'incidents'],
                    ['Workloads', 'workloads'],
                    ['Events', 'events'],
                  ].filter(([label]) => label.toLowerCase().includes(searchQuery.toLowerCase())).map(([label, section]) => (
                    <button key={section} onClick={() => navigateToSection(section)}>{label}<ArrowUpRight size={14} /></button>
                  ))}
                  {searchQuery && !['Overview', 'Clusters', 'Metrics', 'Incidents', 'Workloads', 'Events'].some((label) => label.toLowerCase().includes(searchQuery.toLowerCase())) && <p className="dialog-note">No matching dashboard sections.</p>}
                </div>
              </div>
            )}
            {dialog.content === 'notifications' && (
              <div className="dialog-link-list">
                {dashboard?.incidents.length ? dashboard.incidents.map((incident) => (
                  <button key={incident.id} onClick={() => navigateToSection('incidents')}><span><strong>{incident.title}</strong><small>{incident.id} · {incident.age}</small></span><ArrowUpRight size={14} /></button>
                )) : <p className="dialog-note">There are no active incidents.</p>}
              </div>
            )}
            {dialog.content === 'assistant' && (
              <div className="assistant-panel">
                {!investigation && (
                  <>
                    {investigationError && <p className="investigation-error" role="alert">{investigationError}</p>}
                    {investigationLoading && <p className="dialog-note">Gathering current incident evidence…</p>}
                    {!investigationLoading && dashboard?.incidents.map((incident) => (
                      <button className="investigation-choice" key={incident.id} onClick={() => void investigateIncident(incident.id)}>
                        <span><strong>{incident.title}</strong><small>{incident.id} · {incident.severity} · {incident.affected_workload}</small></span>
                        <Sparkles size={15} />
                      </button>
                    ))}
                    {!investigationLoading && dashboard?.incidents.length === 0 && <p className="dialog-note">There are no active incidents to investigate.</p>}
                  </>
                )}
                {investigation && (
                  <>
                    <button className="investigation-back" onClick={() => setInvestigation(null)}>← All incidents</button>
                    <div className="investigation-summary">
                      <strong>{investigation.context.incident.title}</strong>
                      <p>{investigation.message}</p>
                      <small>{investigation.context.cluster.name} · {investigation.context.resource_source} data</small>
                    </div>
                    {investigation.analysis && (
                      <div className="investigation-analysis">
                        <h3>Analysis · {investigation.provider}</h3>
                        <p>{investigation.analysis.summary}</p>
                        {investigation.analysis.observations.map((observation, index) => <p key={`observation-${index}`}>{observation}</p>)}
                        {investigation.analysis.suggested_checks.length > 0 && (
                          <>
                            <h4>Suggested checks</h4>
                            {investigation.analysis.suggested_checks.map((check, index) => <p key={`check-${index}`}>{check}</p>)}
                          </>
                        )}
                      </div>
                    )}
                    <h3 className="investigation-section-title">Observed evidence</h3>
                    <ul className="investigation-evidence">
                      {investigation.context.evidence.map((item, index) => (
                        <li key={`${item.source}-${index}`}><span>{item.source.replace('_', ' ')}</span>{item.detail}</li>
                      ))}
                      {investigation.context.evidence.length === 0 && <li>No workload, pod, event, or metric evidence was returned.</li>}
                    </ul>
                    <div className="logs-action">
                      <div><strong>Recent pod logs</strong><small>Fetched locally only when requested.</small></div>
                      <button className="text-button" disabled={logsLoading} onClick={() => void loadIncidentLogs(investigation.context.incident.id)}>
                        {logsLoading ? 'Loading…' : incidentLogs ? 'Reload logs' : 'Load logs'}
                      </button>
                    </div>
                    {logsError && <p className="investigation-error" role="alert">{logsError}</p>}
                    {incidentLogs && (
                      <div className="incident-logs">
                        <p>{incidentLogs.message}</p>
                        <small>Up to {incidentLogs.tail_lines_per_container} lines / {Math.round(incidentLogs.max_bytes_per_container / 1000)} KB per container · last {Math.round(incidentLogs.lookback_seconds / 60)} minutes{incidentLogs.truncated ? ' · output capped' : ''}</small>
                        {incidentLogs.logs.map((log, index) => (
                          <section key={`${log.pod_name}-${log.container_name}-${index}`}>
                            <h4>{log.pod_name} · {log.container_name}{log.previous ? ' · previous container' : ''}</h4>
                            <pre>{log.content}</pre>
                          </section>
                        ))}
                      </div>
                    )}
                    <h3 className="investigation-section-title">Limitations</h3>
                    <ul className="investigation-limitations">
                      {investigation.context.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}
                    </ul>
                  </>
                )}
              </div>
            )}
            {dialog.content === 'generic' && <p className="dialog-note">This control is responding, but the related management feature is not connected in this demo.</p>}
          </section>
        </div>
      )}
    </div>
  )
}

function StatCard({ label, value, detail, icon, tone, trend, trendText }: {
  label: string
  value: string
  detail: string
  icon: ReactNode
  tone: string
  trend?: 'up' | 'down'
  trendText?: string
}) {
  return (
    <article className="stat-card">
      <div className="stat-top"><span>{label}</span><span className={`stat-icon ${tone}`}>{icon}</span></div>
      <div className="stat-value-row"><strong>{value}</strong>{trend && trendText && <span className={`trend ${trend === 'up' && tone === 'red' ? 'negative' : trend === 'down' || tone === 'green' ? 'positive' : ''}`}>{trend === 'down' ? <ArrowDownRight size={13} /> : <ArrowUpRight size={13} />}{trendText}</span>}</div>
      <div className="stat-detail">{detail}</div>
      {trend && <div className={`stat-sparkline ${tone}`}><span /></div>}
    </article>
  )
}

export default App
