export type ProxyProtocol = 'http' | 'https' | 'socks4' | 'socks5'
export type ProxyHealth = 'untested' | 'healthy' | 'slow' | 'dead'
export type SpeedProfile = 'slow' | 'normal' | 'turbo'
export type CampaignStatus =
  | 'idle'
  | 'running'
  | 'paused'
  | 'watching'
  | 'completed'
  | 'stopped'
  | 'failed'

export interface ProxyItem {
  id: string
  address: string
  protocol: ProxyProtocol
  health: ProxyHealth
  latency_ms: number | null
  last_checked: string | null
  success_count: number
  fail_count: number
}

export interface ProxySummary {
  total: number
  healthy: number
  slow: number
  untested: number
  dead: number
}

export interface CampaignStats {
  views_sent: number
  views_failed: number
  attempts: number
  total_planned: number
  success_rate: number
  views_per_sec: number
  eta_seconds: number | null
  initial_tg_views: number | null
  current_tg_views: number | null
  started_at: string | null
  finished_at: string | null
}

export interface Campaign {
  id: string
  name: string
  channel: string
  posts: number[]
  status: CampaignStatus
  target_views_per_post: number
  concurrency: number
  speed_profile: SpeedProfile
  auto_watch: boolean
  watch_interval_sec: number
  max_retries: number
  last_watched_post: number | null
  stats: CampaignStats
  created_at: string
}

export interface Overview {
  total_views_sent: number
  total_views_failed: number
  success_rate: number
  live_views_per_sec: number
  active_campaigns: number
  total_campaigns: number
  proxies: ProxySummary
}

export interface LogEntry {
  timestamp: string
  level: 'info' | 'success' | 'warning' | 'error'
  campaign_id: string | null
  message: string
}

export interface ChartPoint {
  time: string
  sent: number
  failed: number
  speed: number
}
