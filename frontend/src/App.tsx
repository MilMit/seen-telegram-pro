import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  Activity,
  CheckCircle2,
  Download,
  Eye,
  Flame,
  Globe,
  Languages,
  LayoutDashboard,
  Moon,
  Pause,
  Play,
  Plus,
  Radio,
  RefreshCw,
  Search,
  Server,
  ShieldCheck,
  Sparkles,
  Square,
  Sun,
  Terminal,
  Trash2,
  Upload,
  Wifi,
  WifiOff,
  X,
} from 'lucide-react'
import { LiveChart } from './components/LiveChart'
import { Lang, TRANSLATIONS } from './i18n'
import {
  Campaign,
  ChartPoint,
  LogEntry,
  Overview,
  ProxyHealth,
  ProxyItem,
  ProxyProtocol,
  SpeedProfile,
} from './types'

type Tab = 'dashboard' | 'campaigns' | 'proxies' | 'console'

const STATUS_BADGE: Record<string, string> = {
  running: 'bg-cyan-500/15 text-cyan-400 border-cyan-500/30',
  watching: 'bg-indigo-500/15 text-indigo-400 border-indigo-500/30',
  paused: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  completed: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  stopped: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
  failed: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
  idle: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
}

const HEALTH_BADGE: Record<ProxyHealth, string> = {
  healthy: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  slow: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  untested: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
  dead: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
}

export default function App() {
  const [lang, setLang] = useState<Lang>('fa')
  const [dark, setDark] = useState(true)
  const [tab, setTab] = useState<Tab>('dashboard')
  const [wsConnected, setWsConnected] = useState(false)

  const [overview, setOverview] = useState<Overview>({
    total_views_sent: 0,
    total_views_failed: 0,
    success_rate: 0,
    live_views_per_sec: 0,
    active_campaigns: 0,
    total_campaigns: 0,
    proxies: { total: 0, healthy: 0, slow: 0, untested: 0, dead: 0 },
  })
  const [campaigns, setCampaigns] = useState<Campaign[]>([])
  const [proxies, setProxies] = useState<ProxyItem[]>([])
  const [logs, setLogs] = useState<LogEntry[]>([])
  const [chartData, setChartData] = useState<ChartPoint[]>([])

  // Modals & forms
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [formTarget, setFormTarget] = useState('')
  const [formPostSpec, setFormPostSpec] = useState('')
  const [formName, setFormName] = useState('')
  const [formViews, setFormViews] = useState(0)
  const [formConcurrency, setFormConcurrency] = useState(50)
  const [formSpeed, setFormSpeed] = useState<SpeedProfile>('normal')
  const [formAutoWatch, setFormAutoWatch] = useState(false)
  const [formWatchInterval, setFormWatchInterval] = useState(30)
  const [formError, setFormError] = useState('')

  // Proxy Hub state
  const [proxyText, setProxyText] = useState('')
  const [defaultProto, setDefaultProto] = useState<ProxyProtocol>('http')
  const [healthFilter, setHealthFilter] = useState<string>('all')
  const [protoFilter, setProtoFilter] = useState<string>('all')
  const [checkProgress, setCheckProgress] = useState<{ done: number; total: number } | null>(null)
  const [scraping, setScraping] = useState(false)
  const [scrapeInfo, setScrapeInfo] = useState<string>('')
  const [customScrapeUrls, setCustomScrapeUrls] = useState<string>('')
  const [dragActive, setDragActive] = useState(false)

  // Console state
  const [logFilter, setLogFilter] = useState<string>('all')
  const [logSearch, setLogSearch] = useState('')

  const t = TRANSLATIONS[lang]
  const wsRef = useRef<WebSocket | null>(null)

  useEffect(() => {
    document.documentElement.lang = lang
    document.documentElement.dir = lang === 'fa' ? 'rtl' : 'ltr'
  }, [lang])

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
  }, [dark])

  const fetchAll = useCallback(async () => {
    try {
      const [ovRes, campRes, proxRes, logRes] = await Promise.all([
        fetch('/api/overview'),
        fetch('/api/campaigns'),
        fetch('/api/proxies'),
        fetch('/api/logs?limit=150'),
      ])
      if (ovRes.ok) setOverview(await ovRes.json())
      if (campRes.ok) setCampaigns(await campRes.json())
      if (proxRes.ok) {
        const pData = await proxRes.json()
        setProxies(pData.items || [])
      }
      if (logRes.ok) setLogs(await logRes.json())
    } catch {
      // Backend might be starting up
    }
  }, [])

  // WebSocket live connection
  useEffect(() => {
    fetchAll()

    let reconnectTimer: number | undefined
    const connect = () => {
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const ws = new WebSocket(`${proto}//${window.location.host}/ws`)
      wsRef.current = ws

      ws.onopen = () => setWsConnected(true)
      ws.onclose = () => {
        setWsConnected(false)
        reconnectTimer = window.setTimeout(connect, 2500)
      }
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data)
          if (msg.type === 'snapshot') {
            if (msg.data.overview) setOverview(msg.data.overview)
            if (msg.data.campaigns) setCampaigns(msg.data.campaigns)
            if (msg.data.logs) setLogs(msg.data.logs)
          } else if (msg.type === 'log') {
            setLogs((prev) => [...prev.slice(-249), msg.data])
          } else if (msg.type === 'campaign_updated') {
            const updated: Campaign = msg.data
            setCampaigns((prev) => {
              const exists = prev.some((c) => c.id === updated.id)
              return exists ? prev.map((c) => (c.id === updated.id ? updated : c)) : [updated, ...prev]
            })
            fetch('/api/overview')
              .then((r) => r.json())
              .then((ov: Overview) => {
                setOverview(ov)
                setChartData((prev) => [
                  ...prev.slice(-29),
                  {
                    time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
                    sent: ov.total_views_sent,
                    failed: ov.total_views_failed,
                    speed: ov.live_views_per_sec,
                  },
                ])
              })
              .catch(() => {})
          } else if (msg.type === 'campaign_deleted') {
            setCampaigns((prev) => prev.filter((c) => c.id !== msg.data.id))
          } else if (msg.type === 'proxies_updated') {
            fetch('/api/proxies')
              .then((r) => r.json())
              .then((d) => setProxies(d.items || []))
              .catch(() => {})
            fetch('/api/overview')
              .then((r) => r.json())
              .then(setOverview)
              .catch(() => {})
            setCheckProgress(null)
          } else if (msg.type === 'proxy_check_progress') {
            setCheckProgress(msg.data)
          }
        } catch {
          // ignore malformed messages
        }
      }
    }

    connect()
    return () => {
      if (reconnectTimer) clearTimeout(reconnectTimer)
      wsRef.current?.close()
    }
  }, [fetchAll])

  // Periodic chart heartbeat every 4s so the chart stays alive
  useEffect(() => {
    const id = window.setInterval(() => {
      setChartData((prev) => [
        ...prev.slice(-29),
        {
          time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
          sent: overview.total_views_sent,
          failed: overview.total_views_failed,
          speed: overview.live_views_per_sec,
        },
      ])
    }, 4000)
    return () => clearInterval(id)
  }, [overview])

  const handleCreateCampaign = async (e: React.FormEvent) => {
    e.preventDefault()
    setFormError('')
    try {
      const res = await fetch('/api/campaigns', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: formName || null,
          target: formTarget,
          post_spec: formPostSpec || null,
          target_views_per_post: formViews,
          concurrency: formConcurrency,
          speed_profile: formSpeed,
          auto_watch: formAutoWatch,
          watch_interval_sec: formWatchInterval,
        }),
      })
      if (!res.ok) {
        const err = await res.json()
        setFormError(err.detail || 'Error creating campaign')
        return
      }
      setShowCreateModal(false)
      setFormTarget('')
      setFormPostSpec('')
      setFormName('')
      setTab('campaigns')
    } catch {
      setFormError('Network error')
    }
  }

  const campaignAction = async (id: string, action: 'pause' | 'resume' | 'stop' | 'delete') => {
    if (action === 'delete') {
      await fetch(`/api/campaigns/${id}`, { method: 'DELETE' })
      setCampaigns((prev) => prev.filter((c) => c.id !== id))
      return
    }
    await fetch(`/api/campaigns/${id}/${action}`, { method: 'POST' })
  }

  const handleImportProxies = async (raw: string) => {
    if (!raw.trim()) return
    await fetch('/api/proxies/import', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ raw_text: raw, default_protocol: defaultProto }),
    })
    setProxyText('')
    fetchAll()
  }

  const handleScrapeProxies = async () => {
    setScraping(true)
    setScrapeInfo('')
    try {
      const customList = customScrapeUrls
        .split('\n')
        .map((u) => u.trim())
        .filter(Boolean)
      const res = await fetch('/api/proxies/scrape', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          protocols: ['http', 'https', 'socks4', 'socks5'],
          limit_per_source: 200,
          custom_urls: customList,
          default_custom_protocol: defaultProto,
        }),
      })
      if (res.ok) {
        const data = await res.json()
        setScrapeInfo(
          `${t.scrapeResult}: +${data.added} (${data.fetched} fetched • ${data.sources_ok}/${data.sources_total} sources)`
        )
      }
      await fetchAll()
    } finally {
      setScraping(false)
    }
  }

  const handleDropFile = async (e: React.DragEvent) => {
    e.preventDefault()
    setDragActive(false)
    const file = e.dataTransfer.files?.[0]
    if (!file) return
    const text = await file.text()
    await handleImportProxies(text)
  }

  const filteredProxies = useMemo(() => {
    return proxies.filter((p) => {
      if (healthFilter !== 'all' && p.health !== healthFilter) return false
      if (protoFilter !== 'all' && p.protocol !== protoFilter) return false
      return true
    })
  }, [proxies, healthFilter, protoFilter])

  const filteredLogs = useMemo(() => {
    return logs.filter((l) => {
      if (logFilter !== 'all' && l.level !== logFilter) return false
      if (logSearch.trim() && !l.message.toLowerCase().includes(logSearch.toLowerCase())) return false
      return true
    })
  }, [logs, logFilter, logSearch])

  const usableProxies = overview.proxies.healthy + overview.proxies.slow + overview.proxies.untested

  const navItems: { id: Tab; label: string; icon: React.ReactNode }[] = [
    { id: 'dashboard', label: t.navDashboard, icon: <LayoutDashboard className="w-5 h-5" /> },
    { id: 'campaigns', label: t.navCampaigns, icon: <Flame className="w-5 h-5" /> },
    { id: 'proxies', label: t.navProxies, icon: <Server className="w-5 h-5" /> },
    { id: 'console', label: t.navConsole, icon: <Terminal className="w-5 h-5" /> },
  ]

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-gradient-to-br from-slate-50 via-slate-100 to-cyan-50/40 dark:from-[#070a12] dark:via-[#0b1120] dark:to-[#0f172a]">
      {/* Desktop Sidebar */}
      <aside className="hidden md:flex md:w-64 md:flex-col glass border-e border-slate-200/70 dark:border-slate-800/70 p-5 justify-between sticky top-0 h-screen">
        <div>
          <div className="flex items-center gap-3 mb-8">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-cyan-500 to-indigo-500 flex items-center justify-center text-white shadow-lg shadow-cyan-500/25">
              <Eye className="w-6 h-6" />
            </div>
            <div>
              <h1 className="font-bold text-base tracking-tight">{t.appName}</h1>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">v2.0 Multi-Platform</p>
            </div>
          </div>

          <nav className="space-y-1.5">
            {navItems.map((item) => (
              <button
                key={item.id}
                onClick={() => setTab(item.id)}
                className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                  tab === item.id
                    ? 'bg-gradient-to-r from-cyan-500/15 to-indigo-500/15 text-cyan-600 dark:text-cyan-400 border border-cyan-500/30 shadow-sm'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-200/50 dark:hover:bg-slate-800/50'
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            ))}
          </nav>
        </div>

        <div className="space-y-3 pt-4 border-t border-slate-200/70 dark:border-slate-800/70">
          <div className="flex items-center justify-between text-xs px-2">
            <span className="flex items-center gap-1.5">
              {wsConnected ? (
                <Wifi className="w-3.5 h-3.5 text-emerald-500" />
              ) : (
                <WifiOff className="w-3.5 h-3.5 text-rose-500" />
              )}
              <span className={wsConnected ? 'text-emerald-500 font-medium' : 'text-rose-500'}>
                {wsConnected ? t.connected : t.disconnected}
              </span>
            </span>
          </div>

          <div className="flex gap-2">
            <button
              onClick={() => setLang((l) => (l === 'fa' ? 'en' : 'fa'))}
              className="flex-1 glass-subtle rounded-xl py-2 px-3 text-xs font-medium flex items-center justify-center gap-1.5 hover:border-cyan-500/40 transition"
            >
              <Languages className="w-4 h-4 text-cyan-500" />
              {lang === 'fa' ? 'EN' : 'فارسی'}
            </button>
            <button
              onClick={() => setDark((d) => !d)}
              className="glass-subtle rounded-xl py-2 px-3 text-xs flex items-center justify-center hover:border-cyan-500/40 transition"
              aria-label="Toggle theme"
            >
              {dark ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-indigo-500" />}
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 p-4 md:p-7 pb-24 md:pb-8 max-w-7xl w-full mx-auto space-y-6">
        {/* Top Mobile Header + Action */}
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-xl md:text-2xl font-bold tracking-tight flex items-center gap-2">
              {navItems.find((n) => n.id === tab)?.label}
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">{t.subtitle}</p>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setLang((l) => (l === 'fa' ? 'en' : 'fa'))}
              className="md:hidden glass-subtle rounded-xl p-2 text-xs"
            >
              <Languages className="w-4 h-4 text-cyan-500" />
            </button>
            <button
              onClick={() => setDark((d) => !d)}
              className="md:hidden glass-subtle rounded-xl p-2 text-xs"
            >
              {dark ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-indigo-500" />}
            </button>
            <button
              onClick={() => setShowCreateModal(true)}
              className="bg-gradient-to-r from-cyan-500 to-indigo-600 hover:from-cyan-400 hover:to-indigo-500 text-white px-4 py-2.5 rounded-xl text-sm font-semibold shadow-lg shadow-cyan-500/25 flex items-center gap-2 transition"
            >
              <Plus className="w-4 h-4" />
              <span>{t.newCampaign}</span>
            </button>
          </div>
        </header>

        {/* DASHBOARD TAB */}
        {tab === 'dashboard' && (
          <div className="space-y-6">
            {/* KPI Cards */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="glass rounded-2xl p-4">
                <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs mb-2">
                  <span>{t.kpiViewsSent}</span>
                  <CheckCircle2 className="w-4 h-4 text-cyan-500" />
                </div>
                <div className="text-2xl md:text-3xl font-bold font-mono">{overview.total_views_sent.toLocaleString()}</div>
              </div>

              <div className="glass rounded-2xl p-4">
                <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs mb-2">
                  <span>{t.kpiSuccessRate}</span>
                  <ShieldCheck className="w-4 h-4 text-emerald-500" />
                </div>
                <div className="text-2xl md:text-3xl font-bold font-mono">{overview.success_rate}%</div>
              </div>

              <div className="glass rounded-2xl p-4">
                <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs mb-2">
                  <span>{t.kpiLiveSpeed}</span>
                  <Activity className="w-4 h-4 text-indigo-500" />
                </div>
                <div className="text-2xl md:text-3xl font-bold font-mono">
                  {overview.live_views_per_sec}
                  <span className="text-xs font-sans font-normal text-slate-400 ms-1">{t.viewsPerSec}</span>
                </div>
              </div>

              <div className="glass rounded-2xl p-4">
                <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs mb-2">
                  <span>{t.kpiHealthyProxies}</span>
                  <Globe className="w-4 h-4 text-amber-500" />
                </div>
                <div className="text-2xl md:text-3xl font-bold font-mono">
                  {usableProxies}
                  <span className="text-xs font-normal text-slate-400 ms-1">/ {overview.proxies.total}</span>
                </div>
              </div>
            </div>

            <LiveChart data={chartData} title={t.liveChartTitle} subtitle={t.liveChartSub} />

            {/* Quick Active Campaigns + Mini Console */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
              <div className="glass rounded-2xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="font-semibold text-sm">{t.activeCampaigns}</h3>
                  <span className="text-xs text-cyan-500 font-mono">{campaigns.length}</span>
                </div>
                {campaigns.length === 0 ? (
                  <p className="text-xs text-slate-500 py-6 text-center">{t.noCampaigns}</p>
                ) : (
                  <div className="space-y-2.5 max-h-64 overflow-y-auto">
                    {campaigns.slice(0, 5).map((c) => {
                      const pct = c.stats.total_planned
                        ? Math.min(100, Math.round((c.stats.attempts / c.stats.total_planned) * 100))
                        : 0
                      return (
                        <div key={c.id} className="glass-subtle rounded-xl p-3 space-y-2">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-sm font-medium truncate">{c.name}</span>
                            <span className={`text-[11px] px-2 py-0.5 rounded-full border ${STATUS_BADGE[c.status]}`}>
                              {c.status}
                            </span>
                          </div>
                          <div className="w-full bg-slate-200 dark:bg-slate-700/60 h-1.5 rounded-full overflow-hidden">
                            <div
                              className="h-full bg-gradient-to-r from-cyan-500 to-indigo-500 transition-all duration-300"
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                          <div className="flex justify-between text-[11px] text-slate-500 font-mono">
                            <span>OK: {c.stats.views_sent} | Fail: {c.stats.views_failed}</span>
                            <span>{c.stats.views_per_sec} v/s</span>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>

              <div className="glass rounded-2xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="font-semibold text-sm">{t.consoleTitle}</h3>
                  <button onClick={() => setTab('console')} className="text-xs text-cyan-500 hover:underline">
                    {t.filterAll}
                  </button>
                </div>
                <div className="space-y-1.5 max-h-64 overflow-y-auto font-mono text-xs">
                  {logs.slice(-12).reverse().map((l, idx) => (
                    <div
                      key={idx}
                      className={`px-2.5 py-1.5 rounded-lg ${
                        l.level === 'success'
                          ? 'bg-emerald-500/10 text-emerald-400'
                          : l.level === 'error'
                          ? 'bg-rose-500/10 text-rose-400'
                          : l.level === 'warning'
                          ? 'bg-amber-500/10 text-amber-400'
                          : 'bg-slate-500/10 text-slate-400'
                      }`}
                    >
                      {l.message}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* CAMPAIGNS TAB */}
        {tab === 'campaigns' && (
          <div className="space-y-4">
            {campaigns.length === 0 ? (
              <div className="glass rounded-2xl p-12 text-center space-y-3">
                <Flame className="w-10 h-10 text-cyan-500 mx-auto opacity-80" />
                <p className="text-sm text-slate-500">{t.noCampaigns}</p>
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-4">
                {campaigns.map((c) => {
                  const pct = c.stats.total_planned
                    ? Math.min(100, Math.round((c.stats.attempts / c.stats.total_planned) * 100))
                    : 0
                  return (
                    <div key={c.id} className="glass rounded-2xl p-5 space-y-4">
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex items-center gap-3">
                          <div className="w-10 h-10 rounded-xl bg-cyan-500/10 border border-cyan-500/20 flex items-center justify-center text-cyan-500">
                            {c.auto_watch ? <Radio className="w-5 h-5 animate-pulse" /> : <Eye className="w-5 h-5" />}
                          </div>
                          <div>
                            <h3 className="font-semibold text-base">{c.name}</h3>
                            <p className="text-xs text-slate-500 font-mono">
                              @{c.channel} • {t.posts}: {c.posts.length} • {c.speed_profile.toUpperCase()}
                            </p>
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          <span className={`text-xs px-2.5 py-1 rounded-full border font-medium ${STATUS_BADGE[c.status]}`}>
                            {c.status}
                          </span>

                          {c.status === 'running' || c.status === 'watching' ? (
                            <button
                              onClick={() => campaignAction(c.id, 'pause')}
                              className="glass-subtle p-2 rounded-lg hover:text-amber-400 transition"
                              title={t.pause}
                            >
                              <Pause className="w-4 h-4" />
                            </button>
                          ) : c.status === 'paused' ? (
                            <button
                              onClick={() => campaignAction(c.id, 'resume')}
                              className="glass-subtle p-2 rounded-lg hover:text-emerald-400 transition"
                              title={t.resume}
                            >
                              <Play className="w-4 h-4" />
                            </button>
                          ) : null}

                          {(c.status === 'running' || c.status === 'paused' || c.status === 'watching') && (
                            <button
                              onClick={() => campaignAction(c.id, 'stop')}
                              className="glass-subtle p-2 rounded-lg hover:text-rose-400 transition"
                              title={t.stop}
                            >
                              <Square className="w-4 h-4" />
                            </button>
                          )}

                          <a
                            href={`/api/campaigns/${c.id}/export?fmt=json`}
                            className="glass-subtle px-2.5 py-1.5 rounded-lg text-xs flex items-center gap-1 hover:border-cyan-500/40"
                          >
                            <Download className="w-3.5 h-3.5" /> JSON
                          </a>
                          <a
                            href={`/api/campaigns/${c.id}/export?fmt=csv`}
                            className="glass-subtle px-2.5 py-1.5 rounded-lg text-xs flex items-center gap-1 hover:border-cyan-500/40"
                          >
                            <Download className="w-3.5 h-3.5" /> CSV
                          </a>
                          <button
                            onClick={() => campaignAction(c.id, 'delete')}
                            className="glass-subtle p-2 rounded-lg hover:text-rose-500 transition"
                            title={t.delete}
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </div>

                      <div className="space-y-1.5">
                        <div className="w-full bg-slate-200 dark:bg-slate-800 h-2 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-gradient-to-r from-cyan-500 to-indigo-500 transition-all duration-300"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                        <div className="flex flex-wrap justify-between text-xs text-slate-500 font-mono">
                          <span>
                            Sent: <strong className="text-emerald-400">{c.stats.views_sent}</strong> • Failed:{' '}
                            <strong className="text-rose-400">{c.stats.views_failed}</strong> • Rate:{' '}
                            <strong>{c.stats.success_rate}%</strong>
                            {c.stats.initial_tg_views !== null && (
                              <>
                                {' '}• TG:{' '}
                                <strong className="text-cyan-400">
                                  {c.stats.initial_tg_views} → {c.stats.current_tg_views ?? c.stats.initial_tg_views}
                                </strong>
                              </>
                            )}
                          </span>
                          <span>
                            {c.stats.views_per_sec} v/s • {t.eta}: {c.stats.eta_seconds ?? 0}s
                          </span>
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        )}

        {/* PROXIES TAB */}
        {tab === 'proxies' && (
          <div className="space-y-5">
            {/* Import & Dropzone */}
            <div
              onDragOver={(e) => {
                e.preventDefault()
                setDragActive(true)
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={handleDropFile}
              className={`glass rounded-2xl p-5 space-y-4 transition-all ${
                dragActive ? 'border-cyan-400 ring-2 ring-cyan-500/30' : ''
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <Upload className="w-5 h-5 text-cyan-500" />
                  <span className="text-sm font-medium">{t.proxyDropHint}</span>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    onClick={handleScrapeProxies}
                    disabled={scraping}
                    className="glass-subtle px-3 py-2 rounded-xl text-xs font-medium flex items-center gap-1.5 hover:border-indigo-500/40 transition"
                  >
                    <Sparkles className={`w-4 h-4 text-indigo-400 ${scraping ? 'animate-spin' : ''}`} />
                    {t.scrapeProxies}
                  </button>
                  <button
                    onClick={() => fetch('/api/proxies/check', { method: 'POST' })}
                    className="glass-subtle px-3 py-2 rounded-xl text-xs font-medium flex items-center gap-1.5 hover:border-cyan-500/40 transition"
                  >
                    <RefreshCw className={`w-4 h-4 text-cyan-400 ${checkProgress ? 'animate-spin' : ''}`} />
                    {t.testAllProxies}
                    {checkProgress && ` (${checkProgress.done}/${checkProgress.total})`}
                  </button>
                  <button
                    onClick={() => fetch('/api/proxies/dead', { method: 'DELETE' }).then(fetchAll)}
                    className="glass-subtle px-3 py-2 rounded-xl text-xs font-medium flex items-center gap-1.5 hover:border-rose-500/40 text-rose-400 transition"
                  >
                    <Trash2 className="w-4 h-4" />
                    {t.removeDead}
                  </button>
                  <a
                    href="/api/proxies/export"
                    className="glass-subtle px-3 py-2 rounded-xl text-xs font-medium flex items-center gap-1.5 hover:border-emerald-500/40 transition"
                  >
                    <Download className="w-4 h-4 text-emerald-400" />
                    {t.exportProxies}
                  </a>
                </div>
              </div>

              {scrapeInfo && (
                <div className="bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 text-xs rounded-xl px-3 py-2 font-mono">
                  {scrapeInfo}
                </div>
              )}

              <input
                value={customScrapeUrls}
                onChange={(e) => setCustomScrapeUrls(e.target.value)}
                placeholder={t.scrapeCustomPlaceholder}
                className="w-full glass-subtle rounded-xl px-3 py-2 text-xs font-mono focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
              />

              <div className="flex flex-col md:flex-row gap-3">
                <textarea
                  value={proxyText}
                  onChange={(e) => setProxyText(e.target.value)}
                  rows={3}
                  placeholder="178.48.68.61:4145&#10;socks5://1.2.3.4:1080"
                  className="flex-1 glass-subtle rounded-xl p-3 text-xs font-mono focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
                />
                <div className="flex md:flex-col gap-2 justify-between">
                  <select
                    value={defaultProto}
                    onChange={(e) => setDefaultProto(e.target.value as ProxyProtocol)}
                    className="glass-subtle rounded-xl px-3 py-2 text-xs font-medium"
                  >
                    <option value="http">HTTP</option>
                    <option value="https">HTTPS</option>
                    <option value="socks4">SOCKS4</option>
                    <option value="socks5">SOCKS5</option>
                  </select>
                  <button
                    onClick={() => handleImportProxies(proxyText)}
                    className="bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold px-4 py-2 rounded-xl text-xs transition"
                  >
                    {t.importProxies}
                  </button>
                </div>
              </div>
            </div>

            {/* Filters & Table */}
            <div className="glass rounded-2xl p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap gap-1.5">
                  {(['all', 'healthy', 'slow', 'untested', 'dead'] as const).map((h) => (
                    <button
                      key={h}
                      onClick={() => setHealthFilter(h)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                        healthFilter === h
                          ? 'bg-cyan-500/20 text-cyan-400 border border-cyan-500/40'
                          : 'glass-subtle text-slate-400'
                      }`}
                    >
                      {h === 'all' ? t.filterAll : t[h]}
                    </button>
                  ))}
                </div>

                <select
                  value={protoFilter}
                  onChange={(e) => setProtoFilter(e.target.value)}
                  className="glass-subtle rounded-lg px-3 py-1.5 text-xs"
                >
                  <option value="all">{t.protocol}: {t.filterAll}</option>
                  <option value="http">HTTP</option>
                  <option value="https">HTTPS</option>
                  <option value="socks4">SOCKS4</option>
                  <option value="socks5">SOCKS5</option>
                </select>
              </div>

              <div className="overflow-x-auto max-h-96">
                <table className="w-full text-xs text-start">
                  <thead className="text-slate-400 border-b border-slate-200/70 dark:border-slate-800/70">
                    <tr>
                      <th className="py-2.5 px-3 text-start">{t.address}</th>
                      <th className="py-2.5 px-3 text-start">{t.protocol}</th>
                      <th className="py-2.5 px-3 text-start">{t.status}</th>
                      <th className="py-2.5 px-3 text-start">{t.latency}</th>
                      <th className="py-2.5 px-3 text-start">{t.stats}</th>
                      <th className="py-2.5 px-3 text-end">{t.actions}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200/50 dark:divide-slate-800/50 font-mono">
                    {filteredProxies.slice(0, 150).map((p) => (
                      <tr key={p.id} className="hover:bg-slate-500/5">
                        <td className="py-2 px-3">{p.address}</td>
                        <td className="py-2 px-3 uppercase">{p.protocol}</td>
                        <td className="py-2 px-3">
                          <span className={`px-2 py-0.5 rounded-full border text-[11px] font-sans ${HEALTH_BADGE[p.health]}`}>
                            {t[p.health]}
                          </span>
                        </td>
                        <td className="py-2 px-3">{p.latency_ms !== null ? `${p.latency_ms} ms` : '—'}</td>
                        <td className="py-2 px-3">
                          <span className="text-emerald-400">{p.success_count}</span> /{' '}
                          <span className="text-rose-400">{p.fail_count}</span>
                        </td>
                        <td className="py-2 px-3 text-end">
                          <button
                            onClick={() => fetch(`/api/proxies/${p.id}`, { method: 'DELETE' }).then(fetchAll)}
                            className="text-slate-400 hover:text-rose-500"
                          >
                            <Trash2 className="w-3.5 h-3.5 inline" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* CONSOLE TAB */}
        {tab === 'console' && (
          <div className="glass rounded-2xl p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap gap-1.5">
                {['all', 'success', 'info', 'warning', 'error'].map((lvl) => (
                  <button
                    key={lvl}
                    onClick={() => setLogFilter(lvl)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium capitalize ${
                      logFilter === lvl
                        ? 'bg-cyan-500/20 text-cyan-400 border border-cyan-500/40'
                        : 'glass-subtle text-slate-400'
                    }`}
                  >
                    {lvl}
                  </button>
                ))}
              </div>

              <div className="flex items-center gap-2">
                <div className="relative">
                  <Search className="w-3.5 h-3.5 absolute top-2.5 start-3 text-slate-400" />
                  <input
                    value={logSearch}
                    onChange={(e) => setLogSearch(e.target.value)}
                    placeholder={t.searchLogs}
                    className="glass-subtle rounded-xl ps-8 pe-3 py-1.5 text-xs focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
                  />
                </div>
                <button
                  onClick={() => {
                    fetch('/api/logs', { method: 'DELETE' })
                    setLogs([])
                  }}
                  className="glass-subtle px-3 py-1.5 rounded-xl text-xs text-rose-400"
                >
                  {t.clearLogs}
                </button>
              </div>
            </div>

            <div className="space-y-1.5 max-h-[62vh] overflow-y-auto font-mono text-xs">
              {filteredLogs.slice().reverse().map((l, idx) => (
                <div
                  key={idx}
                  className={`px-3 py-2 rounded-xl flex items-center justify-between gap-3 ${
                    l.level === 'success'
                      ? 'bg-emerald-500/10 text-emerald-400'
                      : l.level === 'error'
                      ? 'bg-rose-500/10 text-rose-400'
                      : l.level === 'warning'
                      ? 'bg-amber-500/10 text-amber-400'
                      : 'bg-slate-500/10 text-slate-400'
                  }`}
                >
                  <span className="break-all">{l.message}</span>
                  <span className="text-[10px] opacity-60 shrink-0">
                    {new Date(l.timestamp).toLocaleTimeString()}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </main>

      {/* Mobile Bottom Nav */}
      <nav className="md:hidden fixed bottom-0 inset-x-0 glass border-t border-slate-200/70 dark:border-slate-800/70 flex justify-around py-2 z-30">
        {navItems.map((item) => (
          <button
            key={item.id}
            onClick={() => setTab(item.id)}
            className={`flex flex-col items-center gap-1 px-3 py-1 rounded-xl text-[11px] ${
              tab === item.id ? 'text-cyan-400 font-semibold' : 'text-slate-500'
            }`}
          >
            {item.icon}
            <span>{item.label}</span>
          </button>
        ))}
      </nav>

      {/* Create Campaign Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <form
            onSubmit={handleCreateCampaign}
            className="glass rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-bold">{t.newCampaign}</h3>
              <button type="button" onClick={() => setShowCreateModal(false)} className="text-slate-400 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>

            {formError && (
              <div className="bg-rose-500/15 border border-rose-500/30 text-rose-400 text-xs rounded-xl p-3">
                {formError}
              </div>
            )}

            <div className="space-y-3 text-xs">
              <div>
                <label className="block mb-1 font-medium">{t.targetLabel} *</label>
                <input
                  required
                  value={formTarget}
                  onChange={(e) => setFormTarget(e.target.value)}
                  placeholder={t.targetPlaceholder}
                  className="w-full glass-subtle rounded-xl px-3 py-2.5 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block mb-1 font-medium">{t.postSpecLabel}</label>
                  <input
                    value={formPostSpec}
                    onChange={(e) => setFormPostSpec(e.target.value)}
                    placeholder={t.postSpecPlaceholder}
                    className="w-full glass-subtle rounded-xl px-3 py-2.5"
                  />
                </div>
                <div>
                  <label className="block mb-1 font-medium">{t.campaignNameLabel}</label>
                  <input
                    value={formName}
                    onChange={(e) => setFormName(e.target.value)}
                    className="w-full glass-subtle rounded-xl px-3 py-2.5"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block mb-1 font-medium">{t.viewsPerPostLabel}</label>
                  <input
                    type="number"
                    min={0}
                    value={formViews}
                    onChange={(e) => setFormViews(Number(e.target.value))}
                    className="w-full glass-subtle rounded-xl px-3 py-2.5 font-mono"
                  />
                </div>
                <div>
                  <label className="block mb-1 font-medium">{t.concurrencyLabel}</label>
                  <input
                    type="number"
                    min={1}
                    max={500}
                    value={formConcurrency}
                    onChange={(e) => setFormConcurrency(Number(e.target.value))}
                    className="w-full glass-subtle rounded-xl px-3 py-2.5 font-mono"
                  />
                </div>
              </div>

              <div>
                <label className="block mb-1 font-medium">{t.speedLabel}</label>
                <select
                  value={formSpeed}
                  onChange={(e) => setFormSpeed(e.target.value as SpeedProfile)}
                  className="w-full glass-subtle rounded-xl px-3 py-2.5"
                >
                  <option value="slow">{t.speedSlow}</option>
                  <option value="normal">{t.speedNormal}</option>
                  <option value="turbo">{t.speedTurbo}</option>
                </select>
              </div>

              <div className="flex items-center justify-between glass-subtle rounded-xl p-3">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={formAutoWatch}
                    onChange={(e) => setFormAutoWatch(e.target.checked)}
                    className="rounded text-cyan-500"
                  />
                  <span className="font-medium">{t.autoWatchLabel}</span>
                </label>
                {formAutoWatch && (
                  <input
                    type="number"
                    min={10}
                    max={3600}
                    value={formWatchInterval}
                    onChange={(e) => setFormWatchInterval(Number(e.target.value))}
                    className="w-20 glass rounded-lg px-2 py-1 text-center font-mono"
                    title={t.watchIntervalLabel}
                  />
                )}
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="glass-subtle px-4 py-2 rounded-xl text-xs font-medium"
              >
                {t.cancel}
              </button>
              <button
                type="submit"
                className="bg-gradient-to-r from-cyan-500 to-indigo-600 text-white px-5 py-2 rounded-xl text-xs font-semibold shadow-lg shadow-cyan-500/20"
              >
                {t.createAndStart}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
