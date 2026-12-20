import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import ReactFlow, { Background, Controls, MiniMap, type Node, type Edge } from 'reactflow'
import 'reactflow/dist/style.css'
import {
  Activity, ArrowRight, Bell, Building2,
  CircleCheck, Clock3, Command, Database, LayoutDashboard, Moon,
  Network, Search, Settings, ShieldCheck, Sparkles, Sun, Users,
  Workflow as WorkflowIcon, X, Zap, FileCheck2, AlertTriangle,
  Check, RefreshCw, PanelLeftClose, PanelLeftOpen, Send, Paperclip,
  ListFilter, Play, SlidersHorizontal
} from 'lucide-react'
import {
  BarChart, Bar, CartesianGrid, XAxis, YAxis, Tooltip,
  ResponsiveContainer
} from 'recharts'
import { api, type Approval, type Workflow } from './api'
import './App.css'

type Section = 'Command Centre' | 'Request Intelligence' | 'Workflow Studio' |
  'Approval Centre' | 'Execution Monitor' | 'Policy Intelligence' |
  'Process Analytics' | 'Audit Trail' | 'Organisation' | 'Settings'

type SearchResult = {
  label: string
  detail: string
  section: Section
  workflowId?: string
}

const sections: { name: Section; icon: typeof LayoutDashboard }[] = [
  { name: 'Command Centre', icon: LayoutDashboard },
  { name: 'Request Intelligence', icon: Sparkles },
  { name: 'Workflow Studio', icon: Network },
  { name: 'Approval Centre', icon: ShieldCheck },
  { name: 'Execution Monitor', icon: Activity },
  { name: 'Policy Intelligence', icon: FileCheck2 },
  { name: 'Process Analytics', icon: Zap },
  { name: 'Audit Trail', icon: Database },
  { name: 'Organisation', icon: Building2 },
  { name: 'Settings', icon: Settings },
]

function App() {
  const [section, setSection] = useState<Section>('Command Centre')
  const [collapsed, setCollapsed] = useState(false)
  const [dark, setDark] = useState(false)
  const [searchOpen, setSearchOpen] = useState(false)
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedWorkflowId, setSelectedWorkflowId] = useState('')
  const [notificationsOpen, setNotificationsOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const [summary, setSummary] = useState<Record<string, number>>({})
  const [workflows, setWorkflows] = useState<Workflow[]>([])
  const [approvals, setApprovals] = useState<Approval[]>([])
  const [bottlenecks, setBottlenecks] = useState<any[]>([])
  const [policies, setPolicies] = useState<any[]>([])
  const [analytics, setAnalytics] = useState<any>({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [readOnly, setReadOnly] = useState(false)

  const refresh = async () => {
    setLoading(true)
    setError('')
    try {
      const [s, w, a, b, p, analytics, health] = await Promise.all([
        api.get('/dashboard/summary'),
        api.get('/workflows'),
        api.get('/approvals/pending'),
        api.get('/analytics/bottlenecks'),
        api.get('/policies'),
        api.get('/analytics/process-mining'),
        api.get('/health'),
      ])
      setSummary(s.data)
      setWorkflows(w.data)
      setApprovals(a.data)
      setBottlenecks(b.data.bottlenecks || [])
      setPolicies(p.data)
      setAnalytics(analytics.data)
      setReadOnly(Boolean(health.data.read_only))
    } catch (err) {
      setError('The backend is unreachable. Start Flask on port 5000.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { refresh(); const id = window.setInterval(refresh, 15000); return () => clearInterval(id) }, [])

  useEffect(() => {
    const handleShortcut = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setSearchOpen(true)
      } else if (event.key === 'Escape') {
        setSearchOpen(false)
        setNotificationsOpen(false)
        setProfileOpen(false)
      }
    }
    window.addEventListener('keydown', handleShortcut)
    return () => window.removeEventListener('keydown', handleShortcut)
  }, [])

  const searchResults: SearchResult[] = [
    ...sections.map(({ name }) => ({ label: name, detail: 'Open section', section: name })),
    ...workflows.map(workflow => ({
      label: workflow.request_id,
      detail: `${workflow.assigned_department} · ${workflow.status}`,
      section: 'Workflow Studio' as Section,
      workflowId: workflow.id,
    })),
    ...policies.map(policy => ({
      label: `${policy.id} · ${policy.title}`,
      detail: String(policy.text || '').slice(0, 100),
      section: 'Policy Intelligence' as Section,
    })),
  ]

  return (
    <div className={dark ? 'app dark' : 'app'}>
      <aside className={collapsed ? 'sidebar collapsed' : 'sidebar'}>
        <div className="brand">
          <div className="brand-mark"><Command size={18} /></div>
          {!collapsed && <div><strong>Hidden Dot</strong><span>AI</span></div>}
        </div>
        <nav>
          {sections.map(({ name, icon: Icon }) => (
            <button key={name} className={section === name ? 'nav-item active' : 'nav-item'}
              onClick={() => setSection(name)} title={collapsed ? name : undefined}>
              <Icon size={18} strokeWidth={1.8} />
              {!collapsed && <span>{name}</span>}
            </button>
          ))}
        </nav>
        <button className="collapse" onClick={() => setCollapsed(!collapsed)}>
          {collapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
          {!collapsed && <span>Collapse</span>}
        </button>
      </aside>

      <main className="main">
        <header className="topbar">
          <div className="breadcrumb"><span>Hidden Dot</span><b>/</b><strong>{section}</strong></div>
          <div className="top-actions">
            <button className="search" onClick={() => setSearchOpen(true)} aria-label="Search sections, workflows and policies"><Search size={16} /><span>Search anything</span><kbd>⌘ K</kbd></button>
            <div className={readOnly ? 'system-status read-only' : 'system-status'}><i /> {readOnly ? 'Read-only public demo' : 'System operational'}</div>
            <div className="notification-wrap">
              <button className="icon-button" aria-label="Notifications" aria-expanded={notificationsOpen}
                onClick={() => setNotificationsOpen(!notificationsOpen)}>
                <Bell size={18} />{(approvals.length > 0 || (summary.overdue_workflows ?? 0) > 0) && <b />}
              </button>
              {notificationsOpen && <div className="notification-popover">
                <div className="popover-heading"><strong>Notifications</strong><span>Live</span></div>
                {approvals.length > 0 && <button onClick={() => { setSection('Approval Centre'); setNotificationsOpen(false) }}>
                  <span className="notice-icon"><ShieldCheck size={15}/></span>
                  <span><strong>{approvals.length} approvals pending</strong><small>Review human authorisation requests</small></span><ArrowRight size={14}/>
                </button>}
                {(summary.overdue_workflows ?? 0) > 0 && <button onClick={() => { setSection('Execution Monitor'); setNotificationsOpen(false) }}>
                  <span className="notice-icon warning"><AlertTriangle size={15}/></span>
                  <span><strong>{summary.overdue_workflows} workflows overdue</strong><small>Review SLA escalation activity</small></span><ArrowRight size={14}/>
                </button>}
                {approvals.length === 0 && !(summary.overdue_workflows ?? 0) && <p>You’re all caught up.</p>}
              </div>}
            </div>
            <button className="icon-button" onClick={() => setDark(!dark)} aria-label="Toggle theme">
              {dark ? <Sun size={18} /> : <Moon size={18} />}
            </button>
            <div className="profile-wrap">
              <button className="avatar" aria-label="Open Operations Team profile menu"
                aria-expanded={profileOpen}
                onClick={() => { setProfileOpen(!profileOpen); setNotificationsOpen(false) }}>OT</button>
              {profileOpen && <div className="profile-menu">
                <div className="profile-menu-head">
                  <div className="profile-avatar">OT</div>
                  <div><strong>Operations Team</strong><span>Workspace profile</span></div>
                </div>
                <div className="profile-menu-context"><span>Environment</span><strong>Hidden Dot · Local simulation</strong></div>
                <button onClick={() => { setDark(!dark); setProfileOpen(false) }}>
                  {dark ? <Sun size={15}/> : <Moon size={15}/>}Switch to {dark ? 'light' : 'dark'} appearance
                </button>
                <button onClick={() => { setSection('Settings'); setProfileOpen(false) }}>
                  <Settings size={15}/>Platform settings<ArrowRight size={14}/>
                </button>
                <div className="profile-menu-foot">Demo workspace · No external sign-in</div>
              </div>}
            </div>
          </div>
        </header>

        <AnimatePresence mode="wait">
          <motion.div key={section} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }} transition={{ duration: 0.22 }} className="content">
            {error && <div className="error-banner"><AlertTriangle size={16} />{error}<button onClick={refresh}><RefreshCw size={14}/>Retry</button></div>}
            {readOnly && <div className="readonly-banner"><ShieldCheck size={15}/><span><strong>Public read-only demo</strong> · Changes, approvals and workflow execution are disabled.</span></div>}
            {loading && <div className="loading-line" />}
            {section === 'Command Centre' && <Dashboard summary={summary} workflows={workflows} bottlenecks={bottlenecks} analytics={analytics} refresh={refresh} onNewRequest={() => setSection('Request Intelligence')} />}
            {section === 'Request Intelligence' && <RequestIntelligence refresh={refresh} readOnly={readOnly} />}
            {section === 'Workflow Studio' && <WorkflowStudio workflows={workflows} refresh={refresh} selectedWorkflowId={selectedWorkflowId} />}
            {section === 'Approval Centre' && <Approvals approvals={approvals} refresh={refresh} readOnly={readOnly} />}
            {section === 'Execution Monitor' && <ExecutionMonitor workflows={workflows} refresh={refresh} readOnly={readOnly} />}
            {section === 'Policy Intelligence' && <Policies policies={policies} />}
            {section === 'Process Analytics' && <ProcessAnalytics bottlenecks={bottlenecks} analytics={analytics} />}
            {section === 'Audit Trail' && <AuditTrail workflows={workflows} />}
            {section === 'Organisation' && <Organisation />}
            {section === 'Settings' && <SettingsPage />}
          </motion.div>
        </AnimatePresence>
      </main>
      {searchOpen && <SearchOverlay
        items={searchResults}
        query={searchTerm}
        onQueryChange={setSearchTerm}
        onClose={() => setSearchOpen(false)}
        onSelect={item => {
          setSection(item.section)
          setSelectedWorkflowId(item.workflowId || '')
          setSearchOpen(false)
          setSearchTerm('')
        }}
      />}
    </div>
  )
}

function SearchOverlay({ items, query, onQueryChange, onClose, onSelect }: {
  items: SearchResult[]
  query: string
  onQueryChange: (value: string) => void
  onClose: () => void
  onSelect: (item: SearchResult) => void
}) {
  const matches = items.filter(item => `${item.label} ${item.detail}`.toLowerCase().includes(query.toLowerCase())).slice(0, 8)
  return <div className="search-backdrop" onMouseDown={event => {
    if (event.target === event.currentTarget) onClose()
  }}>
    <div className="search-dialog">
      <div className="search-input-row"><Search size={17}/><input autoFocus value={query} onChange={event => onQueryChange(event.target.value)} placeholder="Search workflows, policies, sections..." /><kbd>ESC</kbd><button onClick={onClose} aria-label="Close search"><X size={16}/></button></div>
      <div className="search-results">
        <span className="search-caption">{query ? 'MATCHING RESULTS' : 'QUICK NAVIGATION'}</span>
        {matches.map((item, index) => <button key={`${item.label}-${index}`} onClick={() => onSelect(item)}>
          <span className="search-result-icon">{item.workflowId ? <WorkflowIcon size={15}/> : <Search size={14}/>}</span>
          <span><strong>{item.label}</strong><small>{item.detail}</small></span><kbd>↵</kbd>
        </button>)}
        {matches.length === 0 && <p className="search-empty">No matching workflows, policies or sections.</p>}
      </div>
      <div className="search-footer"><span>Navigate with live workspace data</span><span><kbd>CTRL</kbd> + <kbd>K</kbd> to search</span></div>
    </div>
  </div>
}

function PageHeader({ eyebrow, title, subtitle, action }: { eyebrow?: string; title: string; subtitle?: string; action?: ReactNode }) {
  return <div className="page-header"><div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1>{title}</h1>{subtitle && <p>{subtitle}</p>}</div>{action}</div>
}

function Dashboard({ summary, workflows, bottlenecks, analytics, refresh, onNewRequest }: any) {
  const metrics = [
    { label: 'Total requests', value: summary.requests ?? 0, icon: Send, trend: 'Recorded in system' },
    { label: 'Active workflows', value: summary.workflows ?? 0, icon: WorkflowIcon, trend: 'Live tracking' },
    { label: 'Pending approvals', value: summary.pending_approvals ?? 0, icon: ShieldCheck, trend: 'Awaiting decision' },
    { label: 'Completed', value: summary.completed_workflows ?? 0, icon: CircleCheck, trend: 'Verified records' },
  ]
  const completed = summary.completed_workflows ?? 0
  const delayed = summary.overdue_workflows ?? 0
  const awaiting = summary.pending_approvals ?? 0
  const moving = Math.max(0, (summary.workflows ?? 0) - completed - delayed - awaiting)
  const healthTotal = completed + delayed + awaiting + moving
  const doneEnd = healthTotal ? completed / healthTotal * 100 : 0
  const movingEnd = healthTotal ? doneEnd + moving / healthTotal * 100 : 0
  const awaitingEnd = healthTotal ? movingEnd + awaiting / healthTotal * 100 : 0
  const healthBackground = healthTotal
    ? `conic-gradient(#438a70 0 ${doneEnd}%, #aeb0bb ${doneEnd}% ${movingEnd}%, #7770e8 ${movingEnd}% ${awaitingEnd}%, #c85f65 ${awaitingEnd}% 100%)`
    : 'conic-gradient(var(--border) 0 100%)'
  const deptData = Object.entries(analytics.departments || {}).map(([name, value]: any) => ({
    name, waiting: value.average_waiting_hours, processing: value.average_processing_hours,
  }))
  return <>
    <PageHeader eyebrow="OPERATIONS OVERVIEW" title="Good morning, Operations Team." subtitle="Your organisation's workflows, intelligently orchestrated."
      action={<button className="secondary-button" onClick={refresh}><RefreshCw size={15}/>Refresh</button>} />
    <section className="command-hero">
      <div className="command-hero-copy">
        <div className="hero-kicker"><i /> OPERATIONS INTELLIGENCE <span>·</span> SIMULATED 05 DEC 2026</div>
        <h2>Work is moving.<br /><em>See what’s next.</em></h2>
        <p>One considered view of requests, decisions and the work between them.</p>
        <button className="hero-action" onClick={onNewRequest}>Start with a request <ArrowRight size={15}/></button>
      </div>
      <div className="hero-visual" aria-hidden="true">
        <div className="hero-orbit orbit-outer" /><div className="hero-orbit orbit-inner" />
        <div className="hero-core"><Command size={22}/></div>
        <div className="hero-node node-one"><CircleCheck size={14}/></div>
        <div className="hero-node node-two"><Clock3 size={14}/></div>
        <div className="hero-node node-three"><WorkflowIcon size={14}/></div>
        <div className="hero-float-label"><i/> SYSTEM IN SYNC <span>·</span> API LIVE</div>
      </div>
    </section>
    <div className="metrics-grid">
      {metrics.map(({ label, value, icon: Icon, trend }, i) => (
        <motion.div className="metric-card" key={label} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * .07 }}>
          <div className="metric-top"><span>{label}</span><div className="metric-icon"><Icon size={17}/></div></div>
          <div className="metric-value">{value}</div><div className="metric-trend">{trend}</div>
        </motion.div>
      ))}
    </div>
    <div className="dashboard-grid">
      <section className="panel workflow-panel">
        <PanelTitle title="Workflow activity" subtitle="Live operational timeline" />
        {workflows.length === 0 ? <EmptyState /> : workflows.slice(0, 5).map((wf: Workflow) => (
          <div className="workflow-row" key={wf.id}>
            <div className="workflow-dot" />
            <div className="workflow-info"><strong>{wf.request_id}</strong><span>{wf.assigned_department} · {wf.category}</span></div>
            <div className="workflow-stage"><span>{wf.status.replace('_', ' ')}</span><div className="progress"><i style={{ width: wf.status === 'completed' ? '100%' : wf.status === 'in_progress' ? '68%' : '32%' }}/></div></div>
            <div className="workflow-progress">{wf.status === 'completed' ? '100%' : wf.status === 'in_progress' ? '68%' : '32%'}</div>
          </div>
        ))}
      </section>
      <section className="panel intelligence-panel">
        <PanelTitle title="Operational intelligence" action={<span className="ai-chip"><Sparkles size={12}/> AI</span>} />
        {bottlenecks.slice(0, 3).map((b: any, i: number) => (
          <div className="insight" key={i}><div className={b.severity === 'high' ? 'insight-symbol danger' : 'insight-symbol'}><AlertTriangle size={16}/></div>
            <div><strong>{b.department} delay detected</strong><p>{b.stage}: {b.avg_wait_hours}h median waiting time.</p></div>
          </div>
        ))}
      </section>
      <section className="panel chart-panel">
        <PanelTitle title="Department performance" subtitle="Average waiting time by department" />
        <div className="chart-wrap">
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={deptData} layout="vertical" margin={{ left: 18, right: 18 }}>
              <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="var(--border)" />
              <XAxis type="number" hide />
              <YAxis type="category" dataKey="name" width={96} tick={{ fontSize: 12, fill: 'var(--muted)' }} axisLine={false} tickLine={false}/>
              <Tooltip cursor={{ fill: 'transparent' }} contentStyle={{ borderRadius: 10, border: '1px solid var(--border)' }}/>
              <Bar dataKey="waiting" fill="#7770E8" radius={[0, 6, 6, 0]} barSize={16}/>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>
      <section className="panel health-panel">
        <PanelTitle title="Workflow health" />
        <div className="health-ring" style={{ background: healthBackground }}><div><strong>{completed}</strong><span>completed</span></div></div>
        <div className="health-list">
          <div><i className="green"/>Moving<strong>{moving}</strong></div>
          <div><i className="violet"/>Awaiting<strong>{awaiting}</strong></div>
          <div><i className="red"/>Delayed<strong>{delayed}</strong></div>
        </div>
      </section>
    </div>
  </>
}

function PanelTitle({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return <div className="panel-title"><div><h3>{title}</h3>{subtitle && <p>{subtitle}</p>}</div>{action}</div>
}

function EmptyState() {
  return <div className="empty-state"><WorkflowIcon size={28}/><strong>No workflow activity yet</strong><span>Submit a request to begin orchestration.</span></div>
}

function RequestIntelligence({ refresh, readOnly }: { refresh: () => void; readOnly: boolean }) {
  const [text, setText] = useState('')
  const [department, setDepartment] = useState('IT & AI')
  const [requester] = useState('Tara Joshi')
  const [busy, setBusy] = useState(false)
  const [stage, setStage] = useState('')
  const [result, setResult] = useState<any>(null)
  const [validations, setValidations] = useState<any[]>([])
  const [submissionError, setSubmissionError] = useState('')

  const submit = async () => {
    if (text.trim().length < 3) return
    setBusy(true); setResult(null); setValidations([]); setSubmissionError('')
    try {
      setStage('Understanding intent')
      const submitted = await api.post('/requests', { text, department, requester })
      const id = submitted.data.id
      setStage('Extracting entities')
      await api.post(`/requests/${id}/analyse`)
      setStage('Identifying organisational policies')
      const validation = await api.post(`/requests/${id}/validate`)
      setValidations(validation.data.evaluations)
      setStage('Validating business rules')
      setStage('Building workflow')
      const workflow = await api.post(`/requests/${id}/generate-workflow`)
      setStage('Preparing execution')
      await api.post(`/workflows/${workflow.data.id}/execute`)
      setResult({ id, workflowId: workflow.data.id, extraction: submitted.data.extraction })
      refresh()
    } catch (err: any) {
      const message = err?.response?.data?.error || err?.message || 'Request could not be processed'
      setStage(message)
      setSubmissionError(message)
    } finally {
      setTimeout(() => setBusy(false), 300)
    }
  }

  const e = result?.extraction || {}
  return <>
    <PageHeader eyebrow="REQUEST INTELLIGENCE" title="Turn intent into action."
      subtitle="Describe what your organisation needs. Hidden Dot AI will interpret, validate and orchestrate the work." />
    <div className="request-grid">
      <section className="request-composer">
        <div className="composer-label"><Sparkles size={16}/><span>New intelligent request</span></div>
        <textarea disabled={readOnly} value={text} onChange={e => setText(e.target.value)}
          placeholder="We need 15 laptops for the AI & ML department with an estimated budget of ₹9,00,000..." />
        <div className="composer-footer">
          <button className="attach" type="button" disabled title="Document upload is not supported by the current backend API">
            <Paperclip size={16}/>Document upload unavailable
          </button>
          <div className="composer-controls">
            <select disabled={readOnly} value={department} onChange={e => setDepartment(e.target.value)}>
              {['IT & AI','Finance','Procurement','Operations','Administration'].map(d => <option key={d}>{d}</option>)}
            </select>
            <button className="primary-button" onClick={submit} disabled={readOnly || busy || text.length < 3}>
              {busy ? <RefreshCw className="spin" size={16}/> : <Send size={16}/>} Submit request
            </button>
          </div>
        </div>
        {submissionError && <div className="request-error"><AlertTriangle size={14}/>{submissionError}</div>}
        {busy && <div className="processing"><div className="processing-orb"><Sparkles size={18}/></div><div><strong>Hidden Dot Intelligence</strong><span>{stage}</span></div><div className="processing-bars"><i/><i/><i/></div></div>}
      </section>
      <section className="extraction-panel">
        <PanelTitle title="Extracted intelligence" action={result && <span className="success-chip"><Check size={12}/>Analysed</span>} />
        {!result ? <div className="extraction-empty"><div className="orb"/><p>Submit an intent to reveal extracted entities.</p></div> :
          <div className="entity-grid">
            {[
              ['Category', e.request_type], ['Requester', e.requester || requester], ['Department', e.department || department],
              ['Amount', e.estimated_inr ? `₹${Number(e.estimated_inr).toLocaleString('en-IN')}` : 'Not provided'],
              ['Quantity', e.quantity ?? 'Not provided'], ['Vendor', e.vendor || 'Pending selection'],
              ['Deadline', e.deadline || 'Not provided'], ['Confidence', `${Math.round((e.confidence || 0) * 100)}%`],
            ].map(([k,v]) => <div className="entity" key={k}><span>{k}</span><strong>{String(v)}</strong></div>)}
          </div>}
      </section>
    </div>
    {validations.length > 0 && <section className="panel validation-panel">
      <PanelTitle title="Policy validation" subtitle="Deterministic rules from the Hidden Dot policy library" />
      <div className="validation-list">
        {validations.map(v => <div className="validation-row" key={v.policy_id}>
          <div className={`validation-status ${v.status}`}><ShieldCheck size={16}/></div>
          <div><span>{v.policy_id} · {v.rule}</span><strong>{v.explanation}</strong></div>
          <b className={`status-badge ${v.status}`}>{v.status.replace('_',' ')}</b>
        </div>)}
      </div>
    </section>}
  </>
}

function WorkflowStudio({ workflows, refresh, selectedWorkflowId }: {
  workflows: Workflow[]
  refresh: () => void
  selectedWorkflowId: string
}) {
  const [selected, setSelected] = useState<Workflow | null>(null)
  const [selectedStepId, setSelectedStepId] = useState('')
  const [drawerOpen, setDrawerOpen] = useState(true)
  const wf = workflows.find(workflow => workflow.id === selectedWorkflowId) || selected || workflows[0]
  const selectedStep = wf?.steps?.find(step => step.id === selectedStepId)
  const nodes: Node[] = useMemo(() => {
    const steps = wf?.steps || []
    return steps.map((s, i) => ({
      id: s.id,
      position: { x: i % 2 ? 260 : 40, y: i * 115 },
      data: { label: s.name, status: s.status, department: s.responsible_department },
      style: {
        width: 210, borderRadius: 12, border: s.status === 'completed' ? '1px solid #438A70' : s.status === 'blocked' ? '1px solid #C85F65' : '1px solid #E9E9EC',
        background: s.status === 'completed' ? '#F6FBF8' : '#FFFFFF', color: '#171923', padding: 12,
        boxShadow: '0 12px 30px rgba(23,25,35,.08)',
      },
    }))
  }, [wf])
  const edges: Edge[] = useMemo(() => nodes.slice(1).map((n, i) => ({
    id: `e${i}`, source: nodes[i].id, target: n.id, animated: true,
    style: { stroke: '#7770E8', strokeWidth: 1.5 },
  })), [nodes])

  return <>
    <PageHeader eyebrow="WORKFLOW STUDIO" title="Orchestrate with clarity."
      subtitle="Inspect dependencies, assigned work and live execution state."
      action={<button className="secondary-button" onClick={refresh}><RefreshCw size={15}/>Refresh</button>} />
    <div className="studio-layout">
      <aside className="workflow-list">
        {workflows.map(w => <button key={w.id} className={wf?.id === w.id ? 'workflow-select active' : 'workflow-select'} onClick={() => { setSelected(w); setDrawerOpen(true); setSelectedStepId('') }}>
          <span className="workflow-list-icon"><WorkflowIcon size={16}/></span><div><strong>{w.request_id}</strong><small>{w.assigned_department}</small></div><ChevronRightIcon/>
        </button>)}
      </aside>
      <section className="flow-canvas">
        {wf ? <ReactFlow nodes={nodes} edges={edges} fitView minZoom={.45}
          onNodeClick={(_, node) => { setSelectedStepId(node.id); setDrawerOpen(true) }}>
          <Background/><Controls/><MiniMap pannable zoomable/>
        </ReactFlow> : <EmptyState />}
      </section>
      {wf && drawerOpen && <aside className="detail-drawer">
        <div className="drawer-head"><div><span>{selectedStep ? 'WORKFLOW STEP' : 'WORKFLOW'}</span><strong>{selectedStep?.name || wf.id}</strong></div><button aria-label="Close workflow details" onClick={() => setDrawerOpen(false)}><X size={16}/></button></div>
        <div className="drawer-status"><b className={`status-badge ${wf.status}`}>{wf.status}</b><span>{wf.category}</span></div>
        <h4>{selectedStep ? 'Step details' : 'Execution details'}</h4>
        <div className="detail-row"><span>Department</span><strong>{selectedStep?.responsible_department || wf.assigned_department}</strong></div>
        {selectedStep && <div className="detail-row"><span>Step status</span><strong>{selectedStep.status}</strong></div>}
        {selectedStep && <div className="detail-row"><span>Execution action</span><strong>{selectedStep.execution_action || '—'}</strong></div>}
        {!selectedStep && <div className="detail-row"><span>SLA deadline</span><strong>{wf.sla_deadline ? new Date(wf.sla_deadline).toLocaleString() : '—'}</strong></div>}
        <h4>Steps</h4>
        {(wf.steps || []).map(s => <div className="step-detail" key={s.id}><CircleCheck size={14}/><div><strong>{s.name}</strong><span>{s.status}</span></div></div>)}
      </aside>}
    </div>
  </>
}

function ChevronRightIcon() { return <ArrowRight size={14}/> }

function Approvals({ approvals, refresh, readOnly }: { approvals: Approval[]; refresh: () => void; readOnly: boolean }) {
  const [modal, setModal] = useState<{ approval: Approval; action: 'approve'|'reject'|'request-changes' } | null>(null)
  const [comment, setComment] = useState('')
  const [actor, setActor] = useState('Neha Kapoor')
  const [role, setRole] = useState('finance')
  const [actionError, setActionError] = useState('')
  const [actionBusy, setActionBusy] = useState(false)
  const act = async () => {
    if (!modal || comment.trim().length === 0) return
    setActionBusy(true)
    setActionError('')
    try {
      await api.post(`/approvals/${modal.approval.id}/${modal.action}`, { comments: comment }, {
        headers: { 'X-User-Name': actor, 'X-User-Role': role },
      })
      setModal(null); setComment(''); refresh()
    } catch (err: any) {
      setActionError(err?.response?.data?.error || 'The approval could not be recorded.')
    } finally {
      setActionBusy(false)
    }
  }
  return <>
    <PageHeader eyebrow="HUMAN AUTHORISATION" title="Approval Centre."
      subtitle="Consequential actions remain blocked until authorised." />
    <div className="approval-grid">
      {approvals.map(a => <motion.article className="approval-card" key={a.id} whileHover={{ y: -4 }}>
        <div className="approval-card-head"><span className="approval-icon"><ShieldCheck size={17}/></span><b className="status-badge pending">Pending</b></div>
        <p>{a.request_id}</p><h3>Human approval required</h3>
        <div className="approval-meta"><span><Users size={14}/>Role: {a.required_role}</span><span><Clock3 size={14}/>Waiting now</span></div>
        <div className="approval-actions">
          <button disabled={readOnly} title={readOnly ? 'Disabled in public read-only mode' : undefined} className="approve" onClick={() => setModal({ approval: a, action: 'approve' })}><Check size={15}/>Approve</button>
          <button disabled={readOnly} title={readOnly ? 'Disabled in public read-only mode' : undefined} onClick={() => setModal({ approval: a, action: 'request-changes' })}>Request changes</button>
          <button disabled={readOnly} title={readOnly ? 'Disabled in public read-only mode' : undefined} className="reject" onClick={() => setModal({ approval: a, action: 'reject' })}>Reject</button>
        </div>
      </motion.article>)}
      {approvals.length === 0 && <div className="panel empty-wide"><CircleCheck size={28}/><strong>Approval queue clear</strong><p>There are no pending consequential decisions.</p></div>}
    </div>
    {modal && <div className="modal-backdrop" onMouseDown={() => setModal(null)}>
      <motion.div className="modal" initial={{ opacity: 0, scale: .96 }} animate={{ opacity: 1, scale: 1 }} onMouseDown={e => e.stopPropagation()}>
        <div className="modal-head"><div><span>CONFIRM AUTHORISATION</span><h3>{modal.action.replace('-', ' ')}</h3></div><button onClick={() => setModal(null)}><X size={17}/></button></div>
        <label>Authenticated identity<input value={actor} onChange={e => setActor(e.target.value)}/></label>
        <label>Authorisation role<select value={role} onChange={e => setRole(e.target.value)}><option value="finance">Finance</option><option value="director">Director</option><option value="department_manager">Department Manager</option><option value="admin">Admin</option></select></label>
        <label>Decision comments<textarea value={comment} onChange={e => setComment(e.target.value)} placeholder="Record the reason for this decision..." /></label>
        {actionError && <div className="request-error"><AlertTriangle size={14}/>{actionError}</div>}
        <div className="modal-actions"><button onClick={() => setModal(null)}>Cancel</button><button disabled={actionBusy || !comment.trim()} className={modal.action === 'reject' ? 'danger-button' : 'primary-button'} onClick={act}>{actionBusy ? 'Saving…' : `Confirm ${modal.action.replace('-', ' ')}`}</button></div>
      </motion.div>
    </div>}
  </>
}

function ExecutionMonitor({ workflows, refresh, readOnly }: { workflows: Workflow[]; refresh: () => void; readOnly: boolean }) {
  const [executionError, setExecutionError] = useState('')
  const [runningId, setRunningId] = useState('')
  const run = async (id: string) => {
    setExecutionError('')
    setRunningId(id)
    try {
      await api.post(`/workflows/${id}/execute`)
      await refresh()
    } catch (err: any) {
      setExecutionError(err?.response?.data?.error || 'The workflow could not be advanced.')
    } finally {
      setRunningId('')
    }
  }
  return <>
    <PageHeader eyebrow="EXECUTION MONITOR" title="Controlled operations."
      subtitle="Advance eligible tasks and inspect persistent mock-tool results."
      action={<button className="secondary-button" onClick={refresh}><RefreshCw size={15}/>Refresh</button>} />
    {executionError && <div className="request-error"><AlertTriangle size={14}/>{executionError}</div>}
    <div className="execution-layout">
      {workflows.map(w => <section className="panel execution-card" key={w.id}>
        <div className="execution-head"><div><span>{w.request_id}</span><h3>{w.assigned_department}</h3></div><b className={`status-badge ${w.status}`}>{w.status}</b></div>
        <div className="execution-timeline">
          {(w.steps || []).map(s => <div className="timeline-row" key={s.id}><span className={`timeline-dot ${s.status}`}/><div><strong>{s.name}</strong><small>{s.status} · {s.responsible_department}</small></div></div>)}
        </div>
        <button className="primary-button full" title={readOnly ? 'Disabled in public read-only mode' : undefined} disabled={readOnly || runningId === w.id} onClick={() => run(w.id)}>
          {runningId === w.id ? <RefreshCw className="spin" size={15}/> : <Play size={15}/>}
          {runningId === w.id ? 'Advancing…' : 'Advance eligible tasks'}
        </button>
      </section>)}
      {workflows.length === 0 && <EmptyState />}
    </div>
  </>
}

function Policies({ policies }: { policies: any[] }) {
  const [selected, setSelected] = useState<any>(policies[0])
  useEffect(() => { if (!selected && policies[0]) setSelected(policies[0]) }, [policies])
  return <>
    <PageHeader eyebrow="POLICY INTELLIGENCE" title="Organisational rules."
      subtitle="Authoritative policy content used for deterministic validation." />
    <div className="policy-layout">
      <div className="policy-list">{policies.map(p => <button key={p.id} className={selected?.id === p.id ? 'policy-card active' : 'policy-card'} onClick={() => setSelected(p)}>
        <span>{p.id}</span><div><strong>{p.title}</strong><p>{p.text?.slice(0, 90)}...</p></div>
      </button>)}</div>
      {selected && <section className="panel policy-detail"><div className="policy-detail-head"><span>{selected.id}</span><b>Active</b></div><h2>{selected.title}</h2><p>{selected.text}</p>
        <h4>Explainability chain</h4><div className="explain-chain"><div><ShieldCheck size={15}/><span>Policy reference</span><strong>{selected.id}</strong></div><ArrowRight size={14}/><div><SlidersHorizontal size={15}/><span>Condition</span><strong>Deterministically evaluated</strong></div><ArrowRight size={14}/><div><CircleCheck size={15}/><span>Result</span><strong>Recorded in audit trail</strong></div></div>
      </section>}
    </div>
  </>
}

function ProcessAnalytics({ bottlenecks, analytics }: { bottlenecks: any[]; analytics: any }) {
  const deptData = Object.entries(analytics.departments || {}).map(([name, v]: any) => ({ name, waiting: v.average_waiting_hours, processing: v.average_processing_hours }))
  return <>
    <PageHeader eyebrow="PROCESS INTELLIGENCE" title="Find where time disappears."
      subtitle="Historical evidence, measured delays and explainable operational recommendations." />
    <section className="panel radar-panel"><PanelTitle title="Bottleneck radar" action={<span className="ai-chip"><Zap size={12}/>Measured</span>} />
      <div className="radar-grid">
        {bottlenecks.map((b, i) => <article className="bottleneck-card" key={i}><div className="bottleneck-head"><span>{b.department}</span><b className={b.severity === 'high' ? 'severity high' : 'severity'}>{b.severity}</b></div>
          <h3>{b.stage}</h3><div className="bottleneck-stat"><strong>{b.avg_wait_hours}h</strong><span>median waiting time</span></div><p>Historical case count: <b>{b.case_count}</b></p><div className="evidence">Evidence: measured from historical workflow timestamps.</div></article>)}
      </div>
    </section>
    <div className="analytics-grid"><section className="panel"><PanelTitle title="Waiting vs processing" subtitle="Average hours by department" /><ResponsiveContainer width="100%" height={260}>
      <BarChart data={deptData}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border)"/><XAxis dataKey="name" tick={{fontSize:11,fill:'var(--muted)'}}/><YAxis tick={{fontSize:11,fill:'var(--muted)'}}/><Tooltip/><Bar dataKey="waiting" fill="#7770E8" radius={[5,5,0,0]}/><Bar dataKey="processing" fill="#E3E2F7" radius={[5,5,0,0]}/></BarChart>
    </ResponsiveContainer></section><section className="panel intelligence-panel"><PanelTitle title="Hidden Dot Intelligence" action={<Sparkles size={16}/>}/><div className="insight-feature"><span>RECURRING PATTERN</span><h3>Organisations lose time in waiting queues.</h3><p>{bottlenecks[0] ? `${bottlenecks[0].department} shows the strongest measured delay at ${bottlenecks[0].avg_wait_hours} hours.` : 'No bottleneck data is available.'}</p></div></section></div>
  </>
}

function AuditTrail({ workflows }: { workflows: Workflow[] }) {
  const [events, setEvents] = useState<any[]>([])
  const [filtersOpen, setFiltersOpen] = useState(false)
  const [eventType, setEventType] = useState('all')
  const [actor, setActor] = useState('all')
  const [afterDate, setAfterDate] = useState('')
  const [query, setQuery] = useState('')
  useEffect(() => {
    Promise.all(workflows.map(w => api.get(`/audit/${w.id}`).catch(() => ({ data: [] })))).then(results => {
      setEvents(results.flatMap(r => r.data).sort((a,b) => String(a.timestamp).localeCompare(String(b.timestamp))).reverse())
    })
  }, [workflows])
  const actors = [...new Set(events.map(event => event.actor).filter(Boolean))]
  const eventTypes = [...new Set(events.map(event => event.action).filter(Boolean))]
  const visibleEvents = events.filter(event => {
    const matchesQuery = `${event.action} ${event.actor} ${event.workflow_id} ${event.request_id} ${event.details}`.toLowerCase().includes(query.toLowerCase())
    const matchesType = eventType === 'all' || event.action === eventType
    const matchesActor = actor === 'all' || event.actor === actor
    const matchesDate = !afterDate || String(event.timestamp).slice(0, 10) >= afterDate
    return matchesQuery && matchesType && matchesActor && matchesDate
  })
  return <>
    <PageHeader eyebrow="AUDIT TRAIL" title="Every action, accounted for."
      subtitle="Chronological system and human authorisation history." />
    <div className="panel audit-panel"><div className="audit-toolbar">
      <button aria-expanded={filtersOpen} onClick={() => setFiltersOpen(!filtersOpen)}><ListFilter size={15}/>{filtersOpen ? 'Hide filters' : 'Filters'}</button>
      <select className="audit-select" aria-label="Filter by event type" value={eventType} onChange={event => setEventType(event.target.value)}>
        <option value="all">All event types</option>{eventTypes.map(type => <option key={type} value={type}>{String(type).replaceAll('_',' ')}</option>)}
      </select>
      <div className="audit-search"><Search size={15}/><input aria-label="Search audit events" value={query} onChange={event => setQuery(event.target.value)} placeholder="Search audit events"/></div>
    </div>
    {filtersOpen && <div className="audit-filters">
      <label>Actor<select value={actor} onChange={event => setActor(event.target.value)}><option value="all">All actors</option>{actors.map(name => <option key={name}>{name}</option>)}</select></label>
      <label>On or after<input type="date" value={afterDate} onChange={event => setAfterDate(event.target.value)}/></label>
      <button onClick={() => { setEventType('all'); setActor('all'); setAfterDate(''); setQuery('') }}>Clear filters</button>
      <span>{visibleEvents.length} of {events.length} events</span>
    </div>}
      <div className="audit-table"><div className="audit-table-head"><span>Event</span><span>Actor</span><span>Workflow</span><span>Timestamp</span></div>
        {visibleEvents.map(e => <div className="audit-row" key={e.id}><div><i/><strong>{e.action.replaceAll('_',' ')}</strong></div><span>{e.actor}</span><span>{e.workflow_id || '—'}</span><time>{new Date(e.timestamp).toLocaleString()}</time></div>)}
        {visibleEvents.length === 0 && <EmptyState />}
      </div>
    </div>
  </>
}

function Organisation() {
  const [employees, setEmployees] = useState<any[]>([])
  useEffect(() => { api.get('/employees').then(r => setEmployees(r.data)).catch(() => setEmployees([])) }, [])
  return <><PageHeader eyebrow="ORGANISATION" title="People and responsibility."
    subtitle="Authorised roles and departmental ownership." /><div className="people-grid">{employees.map(e => <div className="person-card" key={e.id}><div className="person-avatar">{e.name.split(' ').map((n:string) => n[0]).join('')}</div><div><strong>{e.name}</strong><span>{e.role.replaceAll('_',' ')}</span><small>{e.department}</small></div><b className={e.available ? 'available' : ''}>{e.on_leave ? 'On leave' : 'Available'}</b></div>)}</div></>
}

function SettingsPage() {
  return <><PageHeader eyebrow="SETTINGS" title="Platform configuration." subtitle="Local system preferences and operational controls."/><div className="settings-grid"><section className="panel"><h3>Environment</h3><div className="setting-row"><div><strong>Backend URL</strong><span>Flask REST API</span></div><code>/api</code></div><div className="setting-row"><div><strong>Simulation date</strong><span>Company clock</span></div><strong>2026-12-05</strong></div><div className="setting-row"><div><strong>Standard SLA</strong><span>Configured workflow deadline</span></div><strong>48 hours</strong></div></section></div></>
}

export default App
