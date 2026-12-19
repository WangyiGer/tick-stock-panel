import { useState, type CSSProperties, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import clsx from 'clsx'
import {
  ArrowUpRight, CheckCircle2, ChevronDown, CircleAlert, Clock3,
  Database, Gauge, History, Landmark, Layers3, LayoutDashboard, Newspaper, RefreshCw,
  ShieldAlert, ShieldCheck, Sparkles, Target, TrendingUp, Wallet, Zap,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import './Page.css'

interface SourceStatus {
  ok: boolean
  error?: string
}

interface RealMarket extends SourceStatus {
  universe: number
  combined_universe?: number
  kline_rows: number
  valuation_rows: number
  announcements: number
  news: number
  latest_date: string | null
}

interface Research extends SourceStatus {
  symbols: number
  kline_rows: number
  index_rows: number
  start: string | null
  end: string | null
}

interface Position {
  id: number
  symbol: string
  name: string
  shares: number
  cost_price: number | null
  stop_loss: number | null
  take_profit: number | null
  opened_date: string | null
  market_price?: number | null
  market_value?: number | null
  market_date?: string | null
  unrealized_pnl?: number | null
  unrealized_pnl_pct?: number | null
}

interface TradePlan {
  id: number
  symbol: string
  name: string
  buy_logic: string
  entry_price: number | null
  stop_loss: number | null
  take_profit: number | null
  position_pct: number | null
  rr_ratio: number | null
  executable: boolean
}

interface RiskAlert {
  id: number
  alert_type: string
  symbol: string | null
  name: string | null
  level: string
  reason: string
}

interface PickCandidate {
  id: number
  symbol: string
  name: string
  engine: string
  engines?: string[]
  trade_date: string | null
  env_state?: string | null
  quality_score: number | null
  advice: string | null
  horizon: string | null
  buy_zone: string | null
  stop_loss: number | null
  industry: string | null
  signal_score: number | null
  resonance_star: number | null
  confidence: number | null
  rr_ratio: number | null
  bt_win_rate: number | null
  bt_samples: number | null
}

interface PickBatch {
  engine: string
  batch_id: number
  trade_date: string | null
  env_state: string | null
  status: string | null
  candidate_cnt: number
  empty_reason: string | null
}

interface PicksData {
  ok: boolean
  error?: string | null
  latest_date: string | null
  engine_count: number
  batch_count: number
  raw_candidate_count: number
  candidate_count: number
  batches: PickBatch[]
  candidates: PickCandidate[]
}

interface ForecastData {
  ok: boolean
  available: boolean
  error?: string | null
  base_date?: string | null
  target_date?: string | null
  benchmark_code?: string | null
  benchmark_name?: string | null
  base_close?: number | null
  prob_up?: number | null
  prob_flat?: number | null
  prob_down?: number | null
  expected_return?: number | null
  return_p10?: number | null
  return_p90?: number | null
  confidence?: string | null
  sample_size?: number | null
  model_version?: string | null
  is_reference_only?: boolean
  predicted_label?: string | null
  actual_return?: number | null
  actual_label?: string | null
  direction_hit?: number | boolean | null
  reviewed_at?: string | null
  generated_at?: string | null
  analysis_summary?: string
  evidence?: string[]
}

interface JudgmentData {
  ok: boolean
  available: boolean
  error?: string | null
  id?: number
  trade_date?: string | null
  provider?: string | null
  pick_target?: string
  pick_logic?: string
  risk_tips?: string
  is_reference_only?: boolean
  is_simulated?: boolean
  update_time?: string | null
}

interface StrategyHealthEnv {
  env_state: string
  rolling10_win: number | null
  gap_vs_all: number | null
  status: string
  check_date: string | null
}

interface StrategyHealthItem {
  strategy: string
  env_count: number
  avg_win: number | null
  worst_gap: number | null
  normal_count: number
  invalid_count: number
  envs: StrategyHealthEnv[]
}

interface StrategyHealthData {
  ok: boolean
  error?: string | null
  strategy_count: number
  env_rows: number
  normal_count: number
  invalid_count: number
  avg_rolling10_win: number | null
  items: StrategyHealthItem[]
  skill?: {
    available: boolean
    enabled_count?: number
    state_counts?: Record<string, number>
    avg_win_rate_3d?: number | null
  }
}

interface NewsItem {
  id?: number
  title: string
  summary?: string
  source?: string
  url?: string
  published_at?: string | null
  tags?: string[]
  stock_code?: string | null
  stock_name?: string | null
}

interface NewsFeedData {
  ok: boolean
  error?: string | null
  news: NewsItem[]
  announcements: NewsItem[]
  news_count: number
  announcement_count: number
}

interface StockMonitor extends SourceStatus {
  demo_mode: boolean
  cash_remark: string
  cash: number | null
  cash_note: string
  total_equity: number | null
  equity_date: string | null
  daily_pnl_pct: number | null
  max_drawdown_pct: number | null
  equity_reset_suspected: boolean
  risk_level: string
  risk_alert_count: number
  risk_alerts: RiskAlert[]
  open_positions: Position[]
  open_position_count: number
  positions_note: string
  trade_plans: TradePlan[]
  trade_plan_count: number
  picks?: PicksData
  forecast?: ForecastData
  judgment?: JudgmentData
  strategy_health?: StrategyHealthData
  news_feed?: NewsFeedData
}

interface BacktestStats {
  total_return: number | null
  annual_return: number | null
  max_drawdown: number | null
  sharpe: number | null
  win_rate: number | null
  profit_factor: number | null
  n_trades: number | null
  final_equity: number | null
  initial_capital: number | null
}

interface BacktestRun {
  run_id: string
  strategy_id: string
  strategy_name: string
  display_name?: string
  regime_label?: string | null
  regime_states?: string[]
  start: string
  end: string
  created_at: string
  stats: BacktestStats
  data: { symbols: number | null; rows: number | null }
}

interface BacktestBenchmark {
  symbols: number
  start: string
  end: string
  avg_return: number | null
  median_return: number | null
  csi300_return: number | null
  sse_return: number | null
  note: string
}

interface WalkForwardFold {
  fold: number
  test_start: string
  test_end: string
  selected_vol_max: number | null
  return: number | null
  max_drawdown: number | null
  sharpe: number | null
  n_trades: number | null
  win_rate: number | null
  benchmark: number | null
}

interface WalkForwardData {
  folds: number
  valid: number
  positive: number
  beat_pool: number
  compounded_return: number | null
  benchmark_compounded: number | null
  selected_values: (number | null)[]
  details: WalkForwardFold[]
  verdict: string
}

interface ExpandedData {
  ok: boolean
  symbols: number
  run_id: string
  start: string
  end: string
  stats: BacktestStats
  benchmark: {
    symbols?: number
    avg_return?: number | null
    median_return?: number | null
    positive?: number
  }
  walkforward?: WalkForwardData | null
}

interface PitSplit {
  name: string
  start: string
  end: string
  run_id: string
  stats: BacktestStats
  benchmark: {
    symbols?: number
    avg_return?: number | null
    median_return?: number | null
    positive?: number
    ended_early?: number
    csi300_return?: number | null
  }
}

interface PitData {
  ok: boolean
  pool: string
  symbols: number
  run_id: string
  stats: BacktestStats
  benchmark: PitSplit['benchmark']
  splits: PitSplit[]
  walkforward?: WalkForwardData | null
  note?: string
}

interface PitDynamicData extends PitData {
  excluded_splits?: {
    name: string
    reason: string
    market_matrix_shape?: number[]
  }[]
  notes?: string[]
}

interface BacktestData extends SourceStatus {
  strategy_count: number
  run_count: number
  full_run_count?: number
  latest: BacktestRun | null
  featured?: BacktestRun | null
  comparison?: BacktestRun[]
  benchmark: BacktestBenchmark | null
  rolling?: {
    windows: number
    valid: number
    positive: number
    beat_pool: number
    median_return: number | null
    mean_return: number | null
  } | null
  walkforward?: WalkForwardData | null
  expanded?: ExpandedData | null
  pit?: PitData | null
  pit_dynamic?: PitDynamicData | null
}

interface RegimeDistribution {
  state: string
  label: string
  count: number
  pct: number
}

interface RegimeData extends SourceStatus {
  days: number
  start: string
  end: string
  latest: {
    date: string
    state: string
    label: string
    score: number | null
    phase?: string | null
  }
  distribution: RegimeDistribution[]
  strong_pct: number
  strong_only_allowed: boolean
  strong_or_lean_allowed: boolean
}

interface Overview {
  generated_at: string
  source: string
  real_market: RealMarket
  research: Research
  stock_monitor: StockMonitor
  regime: RegimeData
  backtest: BacktestData
  notes: string[]
}

async function loadOverview(): Promise<Overview> {
  const res = await fetch('/api/custom/stock-monitor/overview', {
    credentials: 'include',
    headers: { Accept: 'application/json' },
  })
  if (!res.ok) throw new Error(`总览接口 HTTP ${res.status}`)
  return res.json()
}

function fmtWan(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return '—'
  return `${(v / 10000).toFixed(2)} 万`
}

function fmtNum(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return '—'
  return v.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
}

function fmtDate(v: string | null | undefined): string {
  return v || '—'
}

function fmtPct(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return '—'
  return `${v.toFixed(2)}%`
}

function fmtPrice(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return '—'
  return v.toFixed(2)
}

function fmtSignedWan(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return '—'
  return `${v >= 0 ? '+' : '-'}${(Math.abs(v) / 10000).toFixed(2)} 万`
}

function fmtSignedPct(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return '—'
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`
}

function fmtRatioPct(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return '—'
  return `${(v * 100).toFixed(2)}%`
}

function fmtSignedRatioPct(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return '—'
  const pct = v * 100
  return `${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%`
}

function fmtSignedPp(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return '—'
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)} pp`
}

function fmtGenerated(v: string): string {
  const d = new Date(v)
  if (Number.isNaN(d.getTime())) return v
  return d.toLocaleString('zh-CN', { hour12: false })
}

function fmtNewsTime(v: string | null | undefined): string {
  if (!v) return '时间未知'
  return v.replace('T', ' ').slice(0, 16)
}

function returnTone(v: number | null | undefined): string {
  if (v == null || v === 0) return 'text-foreground'
  return v > 0 ? 'text-bull' : 'text-bear'
}

const RISK_META: Record<string, { label: string; tone: 'danger' | 'warn' | 'info' | 'good'; dot: string }> = {
  danger: { label: '高危', tone: 'danger', dot: 'fusion-alert-dot-danger' },
  warn: { label: '警示', tone: 'warn', dot: 'fusion-alert-dot-warn' },
  info: { label: '提示', tone: 'info', dot: 'fusion-alert-dot-info' },
  ok: { label: '正常', tone: 'good', dot: '' },
}

const REGIME_ORDER = ['strong', 'lean_strong', 'range', 'lean_weak', 'weak'] as const

const REGIME_PLAYBOOK = [
  { states: ['strong', 'lean_strong'], label: '强势 / 偏强', hint: '顺势进攻，按信号开仓', cap: '80–100%', bar: '94%', color: '#f04438' },
  { states: ['range'], label: '震荡', hint: '半仓观察，只做强势股', cap: '40–50%', bar: '50%', color: '#22d3ee' },
  { states: ['lean_weak'], label: '偏弱', hint: '降仓防守，收紧止损', cap: '10–20%', bar: '22%', color: '#38bdf8' },
  { states: ['weak'], label: '弱势', hint: '只减不加，等待修复', cap: '0–10%', bar: '8%', color: '#12b76a' },
]

const REGIME_META: Record<string, { label: string; color: string; segment: string }> = {
  strong: { label: '强势', color: '#f04438', segment: 'fusion-segment-strong' },
  lean_strong: { label: '偏强', color: '#f79009', segment: 'fusion-segment-lean_strong' },
  range: { label: '震荡', color: '#22d3ee', segment: 'fusion-segment-range' },
  lean_weak: { label: '偏弱', color: '#38bdf8', segment: 'fusion-segment-lean_weak' },
  weak: { label: '弱势', color: '#12b76a', segment: 'fusion-segment-weak' },
}

const ALERT_LABEL: Record<string, string> = {
  drawdown: '回撤预警',
  near_take_profit: '临近止盈',
  emotion_fade: '情绪退潮',
  stop_loss: '止损预警',
  position: '持仓风险',
}

const ENGINE_LABEL: Record<string, string> = {
  screener: '盘后筛选',
  morning: '早盘选股',
  tail: '尾盘选股',
  micro_dragon: '微龙',
  low_vol: '低波',
  dividend: '红利',
  value_turn: '价值反转',
  quality_growth: '质量成长',
  industry_hot: '行业热点',
  reversal: '反转',
}

const HORIZON_LABEL: Record<string, string> = {
  short: '短线',
  swing: '波段',
  long: '中长线',
}

const CONFIDENCE_LABEL: Record<string, string> = {
  low: '低',
  medium: '中',
  high: '高',
}

function Tag({
  children,
  tone = 'neutral',
  icon: Icon,
}: {
  children: ReactNode
  tone?: 'neutral' | 'accent' | 'good' | 'warn' | 'danger' | 'violet'
  icon?: LucideIcon
}) {
  return (
    <span className={clsx('fusion-tag', tone !== 'neutral' && `fusion-tag-${tone}`)}>
      {Icon && <Icon className="h-2.5 w-2.5" />}
      {children}
    </span>
  )
}

function Panel({ children, className }: { children: ReactNode; className?: string }) {
  return <section className={clsx('fusion-panel', className)}>{children}</section>
}

function PanelHead({
  icon: Icon,
  title,
  kicker,
  aside,
}: {
  icon: LucideIcon
  title: string
  kicker?: string
  aside?: ReactNode
}) {
  return (
    <div className="fusion-panel-head">
      <div>
        <div className="fusion-panel-title">
          <Icon className="h-4 w-4" />
          <h2>{title}</h2>
          {kicker && <span className="fusion-kicker">{kicker}</span>}
        </div>
      </div>
      {aside && <div className="fusion-panel-aside">{aside}</div>}
    </div>
  )
}

function MetaLine({ items }: { items: { label: string; value: ReactNode }[] }) {
  return (
    <div className="fusion-meta">
      {items.map((item) => (
        <span key={item.label} className="fusion-meta-item">
          <i />
          <span className="fusion-meta-label">{item.label}</span>
          <b>{item.value}</b>
        </span>
      ))}
    </div>
  )
}

function KpiCard({
  label,
  value,
  unit,
  hint,
  icon: Icon,
  tone,
}: {
  label: string
  value: string
  unit?: string
  hint: ReactNode
  icon: LucideIcon
  tone?: string
}) {
  return (
    <div className="fusion-kpi">
      <div className="fusion-kpi-top">
        <span className="fusion-kpi-label">{label}</span>
        <span className="fusion-kpi-icon"><Icon className="h-3.5 w-3.5" /></span>
      </div>
      <div className={clsx('fusion-kpi-value fusion-num', tone)}>
        {value}
        {unit && <span className="fusion-kpi-unit">{unit}</span>}
      </div>
      <div className="fusion-kpi-hint">{hint}</div>
    </div>
  )
}

function SourceCard({
  name,
  ok,
  meta,
  note,
}: {
  name: string
  ok: boolean
  meta: { label: string; value: string }[]
  note: string
}) {
  return (
    <div className="fusion-source">
      <div className="fusion-source-head">
        <span className="fusion-source-name">
          <Database className="h-3.5 w-3.5 text-cyan-400" />
          {name}
        </span>
        <span className={clsx('fusion-source-state', !ok && 'text-amber-400')}>
          <CheckCircle2 className="h-3 w-3" /> {ok ? '可读' : '异常'}
        </span>
      </div>
      <div className="fusion-source-bar"><div style={{ width: ok ? '100%' : '12%' }} /></div>
      <div className="fusion-source-meta">
        {meta.map((item) => (
          <span key={item.label}>{item.label} <b>{item.value}</b></span>
        ))}
      </div>
      <div className="fusion-detail-copy">{note}</div>
    </div>
  )
}

function ScoreRing({ score, label, color }: { score: number | null; label: string; color: string }) {
  const safe = Math.max(0, Math.min(100, score ?? 0))
  const angle = safe * 3.6
  return (
    <div
      className="fusion-ring"
      style={{ background: `conic-gradient(${color} ${angle}deg, hsl(var(--border) / 0.45) 0deg)` }}
      role="img"
      aria-label={`${label}，环境评分 ${score ?? '未知'} / 100`}
    >
      <div className="fusion-ring-inner">
        <div className="fusion-ring-value">{score ?? '—'}</div>
        <div className="fusion-ring-label">环境评分 / 100</div>
      </div>
    </div>
  )
}

function PoolCard({
  tone,
  name,
  sub,
  tag,
  value,
  bench,
  delta,
  checks,
  foot,
}: {
  tone: '296' | 'fixed' | 'dynamic'
  name: string
  sub: string
  tag: ReactNode
  value: string
  bench: string
  delta: string
  checks: { label: string; value: string; tone: 'good' | 'warn' | 'muted' }[]
  foot: string
}) {
  return (
    <div className={`fusion-pool fusion-pool-${tone}`}>
      <div className="fusion-pool-top">
        <div>
          <div className="fusion-pool-name">{name}</div>
          <div className="fusion-pool-sub">{sub}</div>
        </div>
        {tag}
      </div>
      <div className="fusion-pool-value">
        {value}
        <small>全周期</small>
      </div>
      <div className="fusion-pool-bench">
        <span>等权 <strong>{bench}</strong></span>
        <span>超额 <strong>{delta}</strong></span>
      </div>
      <div className="fusion-pool-checks">
        {checks.map((check) => (
          <span key={check.label} className={clsx('fusion-pool-check', `is-${check.tone}`)}>
            <i />
            {check.label}
            <b>{check.value}</b>
          </span>
        ))}
      </div>
      <div className="fusion-pool-foot">{foot}</div>
    </div>
  )
}

function ReturnChart({
  rows,
}: {
  rows: { label: string; color: string; strategy: number | null; bench: number | null }[]
}) {
  const max = Math.max(
    0.1,
    ...rows.flatMap((row) => [row.strategy ?? 0, row.bench ?? 0]),
  )
  return (
    <div className="fusion-chart">
      <div className="fusion-chart-title">
        <span>全周期收益对比</span>
        <span className="fusion-chart-hint">上条 = 策略 · 下条 = 同期等权</span>
      </div>
      {rows.map((row) => {
        const strategyWidth = Math.max(1.5, Math.min(100, ((row.strategy ?? 0) / max) * 100))
        const benchWidth = Math.max(1.5, Math.min(100, ((row.bench ?? 0) / max) * 100))
        const delta = row.strategy != null && row.bench != null
          ? (row.strategy - row.bench) * 100
          : null
        return (
          <div className="fusion-chart-row" key={row.label}>
            <div className="fusion-chart-row-head">
              <span>{row.label}</span>
              <em>{fmtSignedPp(delta)}</em>
            </div>
            <div className="fusion-chart-track">
              <div className="fusion-chart-fill" style={{ width: `${strategyWidth}%`, background: row.color }} />
            </div>
            <div className="fusion-chart-track" style={{ height: 4, marginTop: 3 }}>
              <div className="fusion-chart-fill fusion-chart-fill-bench" style={{ width: `${benchWidth}%` }} />
            </div>
            <div className="fusion-chart-values">
              <span>策略 <b>{fmtSignedRatioPct(row.strategy)}</b></span>
              <span>等权 <b>{fmtSignedRatioPct(row.bench)}</b></span>
            </div>
          </div>
        )
      })}
    </div>
  )
}

function Insight({
  icon: Icon,
  title,
  children,
}: {
  icon: LucideIcon
  title: string
  children: ReactNode
}) {
  return (
    <div className="fusion-insight">
      <span className="fusion-insight-icon"><Icon className="h-3 w-3" /></span>
      <div className="fusion-insight-body">
        <div className="fusion-insight-title">{title}</div>
        <div className="fusion-insight-text">{children}</div>
      </div>
    </div>
  )
}

function PlanLevel({ plan }: { plan: TradePlan }) {
  const values = [plan.stop_loss, plan.entry_price, plan.take_profit].filter(
    (v): v is number => v != null,
  )
  if (values.length < 2) return null
  const lo = Math.min(...values)
  const hi = Math.max(...values)
  const span = hi - lo || 1
  const pos = (v: number | null) => {
    if (v == null) return 50
    return Math.max(5, Math.min(95, ((v - lo) / span) * 100))
  }
  const markers = [
    { key: 'stop', label: '止损', value: plan.stop_loss, cls: 'fusion-level-marker-stop' },
    { key: 'entry', label: '入场', value: plan.entry_price, cls: '' },
    { key: 'target', label: '目标', value: plan.take_profit, cls: 'fusion-level-marker-target' },
  ].filter((m) => m.value != null)

  return (
    <div className="fusion-level">
      <div className="fusion-level-track">
        {markers.map((marker) => (
          <span
            key={marker.key}
            className={clsx('fusion-level-marker', marker.cls)}
            style={{ left: `${pos(marker.value)}%` } as CSSProperties}
          />
        ))}
      </div>
      <div className="fusion-level-labels">
        {markers.map((marker) => (
          <span
            key={marker.key}
            className="fusion-level-label"
            style={{ left: `${pos(marker.value)}%` } as CSSProperties}
          >
            <span>{marker.label}</span>
            <strong>{marker.value?.toFixed(2)}</strong>
          </span>
        ))}
      </div>
    </div>
  )
}

export function FusionPage() {
  const { data, isLoading, isFetching, error, refetch } = useQuery<Overview>({
    queryKey: ['stock-monitor-fusion-overview'],
    queryFn: loadOverview,
    staleTime: 30_000,
    refetchOnWindowFocus: false,
  })
  const [syncing, setSyncing] = useState(false)
  const [backfilling, setBackfilling] = useState(false)
  const [syncMsg, setSyncMsg] = useState<string | null>(null)

  // 行情管道与补长历史都返回 job_id，轮询契约相同，抽成同一段跟进逻辑。
  async function followJob(jobId: string, label: string) {
    setSyncMsg(`管道 ${jobId} 已启动，等待完成…`)
    for (let i = 0; i < 150; i += 1) {
      await new Promise((resolve) => setTimeout(resolve, 2000))
      const poll = await fetch(`/api/pipeline/jobs/${jobId}`, { credentials: 'include' })
      const state = await poll.json()
      if (state.status === 'succeeded') {
        setSyncMsg(`${label} ${jobId} 完成，已刷新融合数据`)
        await refetch()
        return
      }
      if (state.status === 'failed' || state.status === 'cancelled') {
        throw new Error(state.error || state.message || state.status)
      }
      setSyncMsg(`管道 ${jobId}：${state.stage || '运行中'} ${state.progress ?? 0}%`)
    }
    setSyncMsg(`${label} ${jobId} 仍在运行，可稍后刷新查看`)
  }

  async function syncMarket() {
    if (syncing || backfilling) return
    setSyncing(true)
    setSyncMsg('正在启动 TSP 行情管道…')
    try {
      const res = await fetch('/api/pipeline/run', { method: 'POST', credentials: 'include' })
      const job = await res.json()
      if (!res.ok) throw new Error(job?.detail || `HTTP ${res.status}`)
      await followJob(job.job_id, '管道')
    } catch (err) {
      setSyncMsg(`同步失败：${String(err)}`)
    } finally {
      setSyncing(false)
    }
  }

  async function backfillHistory() {
    if (syncing || backfilling) return
    setBackfilling(true)
    setSyncMsg('正在提交补长历史（research_long → TSP 日线，从 2021-01-04 起）…')
    try {
      const res = await fetch('/api/custom/stock-monitor/backfill', {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ start: '2021-01-04' }),
      })
      const job = await res.json()
      if (!res.ok) throw new Error(job?.detail || `HTTP ${res.status}`)
      await followJob(job.job_id, '补历史')
    } catch (err) {
      setSyncMsg(`补历史失败：${String(err)}`)
    } finally {
      setBackfilling(false)
    }
  }

  if (isLoading) {
    return (
      <div className="fusion-page">
        <div className="fusion-state">
          <div className="fusion-state-card">
            <div className="fusion-state-icon"><RefreshCw className="h-5 w-5 animate-spin" /></div>
            <div className="fusion-state-title">正在读取融合数据</div>
            <div className="fusion-state-text">连接 TSP 本地统一数据库与工作台台账…</div>
          </div>
        </div>
      </div>
    )
  }

  if (error || !data) {
    return (
      <div className="fusion-page">
        <div className="fusion-state">
          <div className="fusion-state-card">
            <div className="fusion-state-icon"><CircleAlert className="h-5 w-5 text-danger" /></div>
            <div className="fusion-state-title">融合数据加载失败</div>
            <div className="fusion-state-text">{String(error || '未知错误')}</div>
            <button type="button" onClick={() => refetch()} className="fusion-btn fusion-btn-primary">
              <RefreshCw className="h-3.5 w-3.5" /> 重试
            </button>
          </div>
        </div>
      </div>
    )
  }

  const rm = data.real_market ?? ({} as RealMarket)
  const rs = data.research ?? ({} as Research)
  const sm = data.stock_monitor ?? ({} as StockMonitor)
  const rg = data.regime ?? ({} as RegimeData)
  const bt = data.backtest ?? ({} as BacktestData)
  const sourceErrors = [
    !rm.ok ? `TSP 行情：${rm.error || '不可读'}` : '',
    !rs.ok ? `研究库：${rs.error || '不可读'}` : '',
    !sm.ok ? `工作台台账：${sm.error || '不可读'}` : '',
    !rg.ok ? `市场环境：${rg.error || '不可读'}` : '',
    !bt.ok ? `回测：${bt.error || '不可读'}` : '',
  ].filter(Boolean)
  const latestBt = bt.featured ?? bt.latest
  const comparison = bt.comparison ?? []
  const combinedUniverse = rm.combined_universe ?? rm.universe
  const sourceDailyRows = (rs.kline_rows || 0) + (rm.kline_rows || 0)
  const riskMeta = RISK_META[sm.risk_level] || RISK_META.info
  const regimeMeta = REGIME_META[rg.latest?.state] || REGIME_META.range
  const plan = sm.trade_plans?.[0]

  const pool296 = bt.expanded?.ok ? bt.expanded : null
  const pool296Return = pool296?.stats.total_return ?? latestBt?.stats.total_return ?? null
  const pool296Bench = pool296?.benchmark.avg_return ?? bt.benchmark?.avg_return ?? null
  const pool296Symbols = pool296?.symbols ?? latestBt?.data.symbols ?? 0
  const pool296Delta = pool296Return != null && pool296Bench != null
    ? (pool296Return - pool296Bench) * 100
    : null

  const fixed = bt.pit?.ok ? bt.pit : null
  const fixedReturn = fixed?.stats.total_return ?? null
  const fixedBench = fixed?.benchmark.avg_return ?? null
  const fixedDelta = fixedReturn != null && fixedBench != null
    ? (fixedReturn - fixedBench) * 100
    : null
  const fixed2024 = fixed?.splits.find((s) => s.name === '2024_2026')
  const fixed2021 = fixed?.splits.find((s) => s.name === '2021_2023')

  const dynamic = bt.pit_dynamic?.ok ? bt.pit_dynamic : null
  const dynamicReturn = dynamic?.stats.total_return ?? null
  const dynamicBench = dynamic?.benchmark.avg_return ?? null
  const dynamicDelta = dynamicReturn != null && dynamicBench != null
    ? (dynamicReturn - dynamicBench) * 100
    : null
  const dynamic2024 = dynamic?.splits.find((s) => s.name === '2024_2026')
  const dynamicExcluded = dynamic?.excluded_splits?.[0]

  const regimeDistribution = [...(rg.distribution ?? [])].sort(
    (a, b) => REGIME_ORDER.indexOf(a.state as typeof REGIME_ORDER[number])
      - REGIME_ORDER.indexOf(b.state as typeof REGIME_ORDER[number]),
  )
  const strongShare = regimeDistribution
    .filter((d) => d.state === 'strong' || d.state === 'lean_strong')
    .reduce((sum, d) => sum + d.pct, 0)

  const playbookRow = REGIME_PLAYBOOK.find((item) => item.states.includes(rg.latest?.state || ''))
  const regimeCap = rg.ok ? (playbookRow?.cap ?? '—') : '—'
  const alertItems = (sm.risk_alerts || []).slice(0, 3)
  // 源库现金与权益不一致时，后端会给出 cash_note；真实账户必须把这条口径提示带到界面。
  const showCashNote = !sm.demo_mode && !!sm.cash_note && (
    sm.equity_reset_suspected || /待校准|未回补|缺失|疑似|未找到|不一致|差额|无法核对/.test(sm.cash_note)
  )
  // 权益快照已包含持仓市值；现金占比按现金/总权益计算，不能写死 100%。
  const cashRatio = sm.cash != null && sm.total_equity != null && sm.total_equity > 0
    ? Math.max(0, Math.min(100, (sm.cash / sm.total_equity) * 100))
    : null
  const positionValue = sm.cash != null && sm.total_equity != null
    ? Math.max(0, sm.total_equity - sm.cash)
    : null
  const positionRatio = cashRatio != null ? 100 - cashRatio : null
  const openPositions = sm.open_positions ?? []
  const positionsPnl = openPositions.length > 0
    && openPositions.every((position) => position.unrealized_pnl != null)
    ? openPositions.reduce((sum, position) => sum + (position.unrealized_pnl ?? 0), 0)
    : null
  const picks = sm.picks
  const forecast = sm.forecast
  const judgment = sm.judgment
  const strategyHealth = sm.strategy_health
  const pickCandidates = picks?.candidates ?? []
  const pickBatches = picks?.batches ?? []
  const strategyItems = strategyHealth?.items ?? []
  const newsFeed = sm.news_feed
  const newsItems = newsFeed?.news ?? []
  const announcementItems = newsFeed?.announcements ?? []
  const forecastAvailable = !!forecast?.ok && !!forecast?.available
  const judgmentAvailable = !!judgment?.ok && !!judgment?.available
  const forecastProbs = [
    { label: '上涨', value: forecast?.prob_up ?? null, tone: 'up' },
    { label: '平盘', value: forecast?.prob_flat ?? null, tone: 'flat' },
    { label: '下跌', value: forecast?.prob_down ?? null, tone: 'down' },
  ]

  return (
    <div className="fusion-page">
      <div className="fusion-shell">
        <header className="fusion-hero">
          <div className="fusion-hero-inner">
            <div>
              <div className="fusion-eyebrow">
                <span className="fusion-eyebrow-mark"><LayoutDashboard className="h-3 w-3" /> TSP 量化工作台</span>
                <span className="fusion-eyebrow-sep" />
                <span>UNIFIED QUANT WORKBENCH / LOCAL DATA</span>
              </div>
              <h1 className="fusion-title">
                工作台总览
                <span className="fusion-title-en">COMMAND DESK</span>
              </h1>
              <p className="fusion-subtitle">
                行情、选股、回测、账户、交易计划与风险预警已整合进同一个 TSP 量化工作台。
                <span className="text-secondary">
                  {sm.demo_mode
                    ? ' 当前为演示台账，页面不会把演示数字包装成真实账户。'
                    : ' 当前读取本地只读台账；页面展示快照，不代替券商实盘。'}
                </span>
              </p>
            </div>
            <div className="fusion-hero-actions">
              <div className="fusion-updated">
                <Clock3 className="h-3 w-3" />
                更新于 {fmtGenerated(data.generated_at)}
              </div>
              <div className="fusion-action-row">
                <button
                  type="button"
                  onClick={syncMarket}
                  disabled={syncing || backfilling}
                  className="fusion-btn fusion-btn-primary"
                >
                  {syncing ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Zap className="h-3.5 w-3.5" />}
                  {syncing ? '同步中' : '同步行情'}
                </button>
                <button
                  type="button"
                  onClick={backfillHistory}
                  disabled={syncing || backfilling}
                  className="fusion-btn"
                  title="把 research_long.db 的研究池长历史补进 TSP 日线管道（默认从 2021-01-04 起，单次最多 300 只）"
                >
                  {backfilling ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <History className="h-3.5 w-3.5" />}
                  {backfilling ? '补历史中' : '补长历史'}
                </button>
                <button type="button" onClick={() => refetch()} className="fusion-btn">
                  <RefreshCw className={clsx('h-3.5 w-3.5', isFetching && 'animate-spin')} />
                  刷新
                </button>
              </div>
              {syncMsg && <div className="fusion-sync-note">{syncMsg}</div>}
            </div>
          </div>
        </header>

        <div className="fusion-statusbar">
          <span className="fusion-status-item"><i className="fusion-dot fusion-dot-ok" /> TSP 后端已连接</span>
          <span className="fusion-status-item"><i className="fusion-dot" /> 数据截止 <strong>{fmtDate(rm.latest_date)}</strong></span>
          <span className="fusion-status-item"><i className={clsx('fusion-dot', sm.demo_mode ? 'fusion-dot-warn' : 'fusion-dot-ok')} /> 账户口径 <strong>{sm.demo_mode ? '演示台账 · 非实盘' : '本地账户'}</strong></span>
          <span className="fusion-status-item"><i className="fusion-dot" /> 研究库 <strong>{fmtNum(rs.symbols)} 只 / {fmtNum(rs.kline_rows)} 行</strong></span>
          <span className="fusion-status-item"><i className="fusion-dot" /> 策略库 <strong>{bt.strategy_count} 个 / {bt.full_run_count ?? 0} 组全周期</strong></span>
        </div>

        <div className="fusion-kpis">
          <KpiCard
            label="总权益"
            value={fmtWan(sm.total_equity).replace(' 万', '')}
            unit="万"
            hint={<><strong>{sm.demo_mode ? '演示账户' : '本地账户'}</strong> · 快照 {fmtDate(sm.equity_date)}</>}
            icon={Wallet}
          />
          <KpiCard
            label="当日盈亏"
            value={fmtPct(sm.daily_pnl_pct)}
            hint={<>权益快照日 <strong>{fmtDate(sm.equity_date)}</strong> · 非盘中实时</>}
            icon={TrendingUp}
            tone={returnTone(sm.daily_pnl_pct)}
          />
          <KpiCard
            label="风险级别"
            value={riskMeta.label}
            hint={<><strong>{sm.risk_alert_count} 条预警</strong> · {sm.demo_mode ? '演示风险' : '权益 + 预警综合'}</>}
            icon={ShieldAlert}
            tone={riskMeta.tone === 'danger' ? 'text-danger' : riskMeta.tone === 'warn' ? 'text-warning' : 'text-foreground'}
          />
          <KpiCard
            label="市场环境"
            value={rg.ok ? (rg.latest?.label ?? '未计算') : '未计算'}
            hint={rg.ok ? <>评分 <strong>{rg.latest?.score ?? '—'} / 100</strong> · {rg.strong_only_allowed ? '允许开新仓' : '暂停开新仓'}</> : '请先运行数据管道'}
            icon={Gauge}
            tone={rg.ok ? (rg.latest?.state === 'strong' || rg.latest?.state === 'lean_strong' ? 'text-bull' : rg.latest?.state === 'weak' ? 'text-bear' : 'text-foreground') : 'text-muted'}
          />
        </div>

        <div className="fusion-actionbar">
          <div className="fusion-action">
            <span className="fusion-action-label">今日开新仓</span>
            <strong className={clsx('fusion-action-value', rg.ok ? (rg.strong_only_allowed ? 'text-bull' : 'text-warning') : 'text-muted')}>
              {rg.ok ? (rg.strong_only_allowed ? '允许' : '暂停') : '未计算'}
            </strong>
            <span className="fusion-action-note">{rg.ok ? `环境 ${rg.latest.label} · 按 T-1 收盘判定` : '请先运行数据管道'}</span>
          </div>
          <div className="fusion-action">
            <span className="fusion-action-label">仓位上限</span>
            <strong className="fusion-action-value fusion-num">{regimeCap}</strong>
            <span className="fusion-action-note">只约束新开仓，不替代个股止损</span>
          </div>
          <div className="fusion-action">
            <span className="fusion-action-label">当前计划</span>
            <strong className="fusion-action-value">{plan ? plan.name : '空'}</strong>
            <span className="fusion-action-note">{plan ? `等回踩 ${plan.entry_price?.toFixed(2) ?? '—'} · 止损 ${plan.stop_loss?.toFixed(2) ?? '—'}` : '暂无交易计划'}</span>
          </div>
          <div className="fusion-action">
            <span className="fusion-action-label">账户口径</span>
            <strong className="fusion-action-value">{sm.demo_mode ? '演示台账' : '本地账户'}</strong>
            <span className="fusion-action-note">快照 {fmtDate(sm.equity_date)} · {sm.demo_mode ? '非实盘' : '本地只读'}</span>
          </div>
        </div>

        {sourceErrors.length > 0 && (
          <div className="fusion-callout fusion-callout-warn" role="alert">
            <CircleAlert className="mt-0.5 h-3.5 w-3.5 flex-none" />
            <div className="min-w-0">
              <strong>部分数据源不可读</strong>
              <span> {sourceErrors.join('；')}。页面其余区块仍可查看，但相关数字不能视为完整快照。</span>
            </div>
          </div>
        )}

        <div className="fusion-main-grid">
          <Panel className="fusion-span-7">
            <PanelHead
              icon={ShieldCheck}
              title="账户与风控"
              kicker="TSP · LEDGER & RISK"
              aside={(
                <>
                  {sm.demo_mode && <Tag tone="warn">演示台账</Tag>}
                  <Tag tone={riskMeta.tone === 'danger' ? 'danger' : 'neutral'}>{riskMeta.label}</Tag>
                </>
              )}
            />
            <MetaLine
              items={[
                { label: '源库', value: data.source },
                { label: '权益快照', value: fmtDate(sm.equity_date) },
                { label: '未平仓', value: `${fmtNum(sm.open_position_count)} 笔` },
                { label: '交易计划', value: `${fmtNum(sm.trade_plan_count)} 个` },
              ]}
            />
            <div className="fusion-account-hero">
              <div>
                <div className="fusion-equity-label">总权益 · TOTAL EQUITY</div>
                <div className="fusion-equity-value fusion-num">
                  {fmtWan(sm.total_equity).replace(' 万', '')}
                  <span className="fusion-equity-unit">万元</span>
                </div>
                <div className="fusion-equity-meta">
                  <span>{sm.demo_mode ? '演示账户' : '本地账户'}</span>
                  <span>·</span>
                  <span>快照 {fmtDate(sm.equity_date)}</span>
                  <span>·</span>
                  <span>快照回撤 {fmtPct(sm.max_drawdown_pct)}</span>
                </div>
              </div>
              <div className="flex flex-col items-end gap-1.5">
                <Tag tone={sm.open_position_count ? 'warn' : 'good'}>
                  {sm.open_position_count ? `${sm.open_position_count} 笔持仓` : '当前空仓'}
                </Tag>
                <span className="text-[9px] text-muted">
                  现金占比 {cashRatio != null ? `${cashRatio.toFixed(1)}%` : '—'}
                </span>
              </div>
            </div>

            <div className="fusion-split" aria-label="现金与持仓占比">
              <div className="fusion-split-cash" style={{ width: `${cashRatio ?? 0}%` }} />
              <div className="fusion-split-pos" style={{ width: `${positionRatio ?? 0}%` }} />
            </div>
            <div className="mt-1.5 flex justify-between text-[8px] text-muted">
              <span>现金 {fmtWan(sm.cash)}{cashRatio != null ? ` · ${cashRatio.toFixed(1)}%` : ''}</span>
              <span title="按总权益减现金推算">
                持仓市值≈ {fmtWan(positionValue)}
                {positionRatio != null ? ` · ${positionRatio.toFixed(1)}%` : ''}
              </span>
            </div>

            {(sm.open_positions?.length ?? 0) > 0 && (
              <div className="fusion-positions">
                <div className="fusion-positions-head">
                  <span>持仓明细 · OPEN POSITIONS</span>
                  <span className={positionsPnl == null ? undefined : positionsPnl >= 0 ? 'text-bull' : 'text-bear'}>
                    {sm.open_position_count} 笔{positionsPnl != null ? ` · 浮盈 ${fmtSignedWan(positionsPnl)}` : ''}
                  </span>
                </div>
                {openPositions.map((position) => (
                  <div className="fusion-position-row" key={position.id}>
                    <div className="fusion-position-id">
                      <strong>{position.name}</strong>
                      <span>{position.symbol}</span>
                    </div>
                    <div className="fusion-position-metrics">
                      <span>数量 <b>{fmtNum(position.shares)}</b></span>
                      <span>成本 <b>{fmtPrice(position.cost_price)}</b></span>
                      <span>现价 <b>{fmtPrice(position.market_price)}</b></span>
                      <span>市值 <b>{fmtWan(position.market_value)}</b></span>
                      <span>浮盈 <b className={position.unrealized_pnl == null ? 'text-muted' : position.unrealized_pnl >= 0 ? 'text-bull' : 'text-bear'}>{fmtSignedWan(position.unrealized_pnl)}</b></span>
                      <span>收益率 <b className={position.unrealized_pnl_pct == null ? 'text-muted' : position.unrealized_pnl_pct >= 0 ? 'text-bull' : 'text-bear'}>{fmtSignedPct(position.unrealized_pnl_pct)}</b></span>
                      <span>止损 <b className="text-bear">{fmtPrice(position.stop_loss)}</b></span>
                      <span>止盈 <b className="text-bull">{fmtPrice(position.take_profit)}</b></span>
                      <span>开仓 <b>{fmtDate(position.opened_date)}</b></span>
                      {position.market_date && <span>行情日 <b>{position.market_date}</b></span>}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {openPositions.length === 0 && sm.positions_note && (
              <div className="fusion-empty-note">{sm.positions_note}</div>
            )}

            {showCashNote && (
              <div className="fusion-callout fusion-callout-warn">
                <CircleAlert className="mt-0.5 h-3.5 w-3.5 flex-none" />
                <span>{sm.cash_note}</span>
              </div>
            )}

            <div className="fusion-mini-grid">
              <div className="fusion-mini">
                <div className="fusion-mini-label">现金</div>
                <div className="fusion-mini-value">{fmtWan(sm.cash).replace(' 万', '')}<small> 万</small></div>
              </div>
              <div className="fusion-mini">
                <div className="fusion-mini-label">Open 持仓</div>
                <div className="fusion-mini-value">{fmtNum(sm.open_position_count)}<small> 笔</small></div>
              </div>
              <div className="fusion-mini">
                <div className="fusion-mini-label">交易计划</div>
                <div className="fusion-mini-value">{fmtNum(sm.trade_plan_count)}<small> 个</small></div>
              </div>
              <div className="fusion-mini">
                <div className="fusion-mini-label">风险预警</div>
                <div className="fusion-mini-value">{fmtNum(sm.risk_alert_count)}<small> 条</small></div>
              </div>
            </div>

            <div className="fusion-alert-list">
              {alertItems.length ? alertItems.map((alert, index) => {
                const meta = RISK_META[alert.level] || RISK_META.info
                return (
                  <div className="fusion-alert" key={alert.id}>
                    <span className={clsx('fusion-alert-index', `is-${meta.tone}`)}>{index + 1}</span>
                    <div className="fusion-alert-body">
                      <div className="fusion-alert-title">
                        <span>{ALERT_LABEL[alert.alert_type] || alert.alert_type}</span>
                        {alert.name && <span className="text-muted">· {alert.name}</span>}
                        <Tag tone={meta.tone === 'good' ? 'good' : meta.tone === 'info' ? 'accent' : meta.tone}>{meta.label}</Tag>
                      </div>
                      <div className="fusion-alert-reason">{alert.reason}</div>
                    </div>
                  </div>
                )
              }) : (
                <div className="fusion-callout fusion-callout-good">
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 flex-none" />
                  <span>当前没有未处理的风险预警。</span>
                </div>
              )}
              {sm.risk_alert_count > alertItems.length && (
                <div className="fusion-alert-more">
                  另有 {sm.risk_alert_count - alertItems.length} 条预警未列出，完整清单见本地风险台账。
                </div>
              )}
            </div>

            {sm.demo_mode && (
              <div className="fusion-callout fusion-callout-danger">
                <CircleAlert className="mt-0.5 h-3.5 w-3.5 flex-none" />
                <span><strong>当前是演示账户。</strong> 权益、持仓、交易计划和预警仅用于联调，不是真实账户；历史备份中的 149.65 万和 5 笔持仓同样是演示数据。</span>
              </div>
            )}
          </Panel>

          <Panel className="fusion-span-5">
            <PanelHead
              icon={Gauge}
              title="市场环境"
              kicker="REGIME · T-1"
              aside={<Tag tone={rg.ok ? (rg.strong_only_allowed ? 'good' : 'warn') : 'neutral'}>{rg.ok ? (rg.strong_only_allowed ? '允许开仓' : '暂停开仓') : '未计算'}</Tag>}
            />
            <MetaLine
              items={[
                { label: '源', value: 'regime_history' },
                { label: '数据日', value: rg.ok ? rg.latest.date : '—' },
                { label: '样本', value: rg.ok ? `${rg.start} ~ ${rg.end}` : '—' },
                { label: '强势 / 偏强', value: rg.ok ? `${strongShare.toFixed(1)}%` : '—' },
              ]}
            />
            {rg.ok ? (
              <>
                <div className="fusion-regime-layout">
                  <div className="fusion-ring-wrap">
                    <ScoreRing score={rg.latest.score} label={rg.latest.label} color={regimeMeta.color} />
                  </div>
                  <div>
                    <div className="fusion-regime-state">
                      <span className="fusion-regime-label">{rg.latest.label}</span>
                      <Tag tone={rg.strong_only_allowed ? 'good' : 'warn'}>{rg.strong_only_allowed ? '可开新仓' : '暂停开新仓'}</Tag>
                    </div>
                    <div className="fusion-regime-meta">
                      最新 {rg.latest.date} · 情绪阶段 {rg.latest.phase || '—'}<br />
                      昨日环境决定今日是否允许新开仓。
                    </div>
                    <div className="fusion-vitals">
                      <div className="fusion-vital">
                        <span>强势 / 偏强</span>
                        <strong>{rg.strong_pct.toFixed(1)}%</strong>
                      </div>
                      <div className="fusion-vital">
                        <span>弱势占比</span>
                        <strong>{fmtPct(regimeDistribution.find((d) => d.state === 'weak')?.pct)}</strong>
                      </div>
                      <div className="fusion-vital">
                        <span>有效样本</span>
                        <strong>{fmtNum(rg.days)} 天</strong>
                      </div>
                      <div className="fusion-vital">
                        <span>情绪阶段</span>
                        <strong>{rg.latest.phase || '—'}</strong>
                      </div>
                    </div>
                    <div className="fusion-vitals-foot">
                      <span>数据日 {rg.latest.date}</span>
                      <span>昨日收盘定今日仓位</span>
                    </div>
                  </div>
                </div>

                <div className="fusion-segmented" aria-label="市场环境分布">
                  {regimeDistribution.map((item) => (
                    <div
                      key={item.state}
                      className={`fusion-segment ${REGIME_META[item.state]?.segment || 'fusion-segment-range'}`}
                      style={{ width: `${item.pct}%` }}
                      title={`${item.label} ${item.pct}%`}
                    />
                  ))}
                </div>
                <div className="fusion-legend">
                  {regimeDistribution.map((item) => (
                    <span className="fusion-legend-item" key={item.state}>
                      <i className="fusion-legend-dot" style={{ background: REGIME_META[item.state]?.color }} />
                      {item.label} {item.pct}%
                    </span>
                  ))}
                </div>

                <div className="fusion-callout fusion-callout-warn">
                  <CircleAlert className="mt-0.5 h-3.5 w-3.5 flex-none" />
                  <span>
                    <strong>仅强势策略：{rg.strong_only_allowed ? '允许开新仓' : '暂停开新仓'}。</strong>{' '}
                    {rg.strong_only_allowed
                      ? '开仓仍需按个股信号、仓位上限和止损执行。'
                      : `最新环境为${rg.latest.label}，低于“仅强势”门槛；已持仓按个股止损/MA20 退出，不开新仓。`}
                  </span>
                </div>
                <div className="fusion-playbook">
                  <div className="fusion-playbook-head">
                    <span>环境 → 仓位上限</span>
                    <span>按 T-1 收盘判定</span>
                  </div>
                  <div className="fusion-playbook-rows">
                    {REGIME_PLAYBOOK.map((item) => {
                      const active = item.states.includes(rg.latest.state || '')
                      return (
                        <div key={item.label} className={clsx('fusion-playbook-row', active && 'is-active')}>
                          <i className="fusion-playbook-dot" style={{ background: item.color }} />
                          <div className="fusion-playbook-copy">
                            <strong>
                              {item.label}
                              {active && <em>当前</em>}
                            </strong>
                            <span>{item.hint}</span>
                          </div>
                          <div className="fusion-playbook-cap">
                            <span className="fusion-playbook-bar">
                              <i style={{ width: item.bar, background: item.color }} />
                            </span>
                            <b>{item.cap}</b>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </div>
                <p className="fusion-playbook-note">
                  仓位上限只由昨日环境决定，用于控制新开仓；不替代个股止损与单笔风险约束。
                </p>
              </>
            ) : (
              <div className="fusion-callout">
                <CircleAlert className="mt-0.5 h-3.5 w-3.5 flex-none" />
                <span>市场环境未计算：{rg.error || '请先运行数据管道。'}</span>
              </div>
            )}
          </Panel>
        </div>

        <Panel className="fusion-research">
          <PanelHead
            icon={Layers3}
            title="策略与回测"
            kicker="TSP · LOCAL BACKTEST"
            aside={(
              <>
                <Tag tone="accent">{bt.strategy_count} 个策略</Tag>
                <Tag>{bt.full_run_count ?? 0} 组全周期</Tag>
                <Tag tone="warn"><Sparkles className="h-2.5 w-2.5" /> 无稳定超额</Tag>
              </>
            )}
          />
          <div className="fusion-research-headline">
            <div className="fusion-research-copy">
              把“当前仍上市”的展示池换成历史时点池后，全周期收益从
              <span className="fusion-num text-warning"> {fmtSignedRatioPct(pool296Return)} </span>
              回到
              <span className="fusion-num text-foreground"> {fmtSignedRatioPct(fixedReturn)} </span>
              和
              <span className="fusion-num text-foreground"> {fmtSignedRatioPct(dynamicReturn)} </span>
              。点池消除了明显的生存者偏差，但 2024-2026 仍跑输生效成员等权，不能视为可复现优势。
            </div>
            <span className="fusion-verdict"><ShieldAlert className="h-3 w-3" /> RESEARCH VERDICT · NO STABLE EDGE</span>
          </div>

          {rg.ok && !rg.strong_only_allowed && (
            <div className="fusion-research-gate">
              <ShieldAlert className="h-3.5 w-3.5 flex-none" />
              <span>
                <strong>当前环境 {rg.latest.label}，仅强势策略暂停开新仓。</strong>
                下列点池结论只用于研究复核，不可据此建仓；开仓条件以环境转强与个股信号同时满足为准。
              </span>
            </div>
          )}
          <div className="fusion-pool-grid">
            <PoolCard
              tone="296"
              name="研究池扩展"
              sub={`当前上市 · ${fmtNum(pool296Symbols)} 只 · 2021-01-05 ~ 2026-12-04`}
              tag={<Tag tone="warn">生存者偏差</Tag>}
              value={fmtSignedRatioPct(pool296Return)}
              bench={fmtSignedRatioPct(pool296Bench)}
              delta={fmtSignedPp(pool296Delta)}
              checks={[
                { label: '全周期超额', value: fmtSignedPp(pool296Delta), tone: pool296Delta != null && pool296Delta > 0 ? 'good' : 'warn' },
                { label: 'Walk-forward', value: `${pool296?.walkforward?.positive ?? '—'}/${pool296?.walkforward?.valid ?? '—'} 折`, tone: 'warn' },
                { label: '样本口径', value: '当前上市池', tone: 'muted' },
              ]}
              foot={`最大回撤 ${fmtRatioPct(pool296?.stats.max_drawdown ?? latestBt?.stats.max_drawdown)}，${fmtNum(pool296?.stats.n_trades ?? latestBt?.stats.n_trades)} 笔；walk-forward 2/8 折正收益，测试段 +1.73% vs 等权 +30.74%。`}
            />
            <PoolCard
              tone="fixed"
              name="点池复核 · 固定 2021"
              sub={`HS300 2021-01-04 · ${fmtNum(fixed?.symbols ?? 300)} 只 · 含区间内退市`}
              tag={<Tag tone="accent">历史时点</Tag>}
              value={fmtSignedRatioPct(fixedReturn)}
              bench={fmtSignedRatioPct(fixedBench)}
              delta={fmtSignedPp(fixedDelta)}
              checks={[
                { label: '全周期超额', value: fmtSignedPp(fixedDelta), tone: fixedDelta != null && fixedDelta > 0 ? 'good' : 'warn' },
                { label: '2024-2026', value: `${fmtSignedRatioPct(fixed2024?.stats.total_return)} vs 等权`, tone: 'warn' },
                { label: 'Walk-forward', value: `${fixed?.walkforward?.positive ?? '—'}/${fixed?.walkforward?.valid ?? '—'} 折正收益`, tone: 'muted' },
              ]}
              foot={`2021-2023 ${fmtSignedRatioPct(fixed2021?.stats.total_return)}（等权 ${fmtSignedRatioPct(fixed2021?.benchmark.avg_return)}）；2024-2026 ${fmtSignedRatioPct(fixed2024?.stats.total_return)}（等权 ${fmtSignedRatioPct(fixed2024?.benchmark.avg_return)}）。`}
            />
            <PoolCard
              tone="dynamic"
              name="动态成员复核"
              sub={`HS300 2021/2023/2026 动态成员 · ${fmtNum(dynamic?.symbols ?? 440)} 只 · 三期并集`}
              tag={<Tag tone="violet">三期快照</Tag>}
              value={fmtSignedRatioPct(dynamicReturn)}
              bench={fmtSignedRatioPct(dynamicBench)}
              delta={fmtSignedPp(dynamicDelta)}
              checks={[
                { label: '全周期超额', value: fmtSignedPp(dynamicDelta), tone: dynamicDelta != null && dynamicDelta > 0 ? 'good' : 'warn' },
                { label: '2024-2026', value: `${fmtSignedRatioPct(dynamic2024?.stats.total_return)} vs 等权`, tone: 'warn' },
                { label: '2021-2023', value: dynamicExcluded ? '覆盖不足 · 未纳入' : '已纳入', tone: 'muted' },
              ]}
              foot={`2024-2026 ${fmtSignedRatioPct(dynamic2024?.stats.total_return)}（等权 ${fmtSignedRatioPct(dynamic2024?.benchmark.avg_return)}）；${dynamicExcluded ? '2021-2023 分半因历史行情覆盖不足未纳入。' : ''}`}
            />
          </div>

          <div className="fusion-research-body">
            <ReturnChart
              rows={[
                { label: `展示池 · ${fmtNum(pool296Symbols)} 只`, color: 'hsl(var(--warning))', strategy: pool296Return, bench: pool296Bench },
                { label: `固定点池 · ${fmtNum(fixed?.symbols ?? 300)} 只`, color: 'hsl(199 89% 58%)', strategy: fixedReturn, bench: fixedBench },
                { label: `动态点池 · ${fmtNum(dynamic?.symbols ?? 440)} 只`, color: 'hsl(262 83% 68%)', strategy: dynamicReturn, bench: dynamicBench },
              ]}
            />
            <div className="fusion-insights">
              <Insight icon={Database} title="生存者偏差被打回">
                固定 2021 点池把全周期从 <b>{fmtSignedRatioPct(pool296Return)}</b> 打到 <b>{fmtSignedRatioPct(fixedReturn)}</b>，
                收益差约 <b>{fmtSignedPp(pool296Return != null && fixedReturn != null ? (pool296Return - fixedReturn) * 100 : null)}</b>。
                296 只“当前上市”池不能当作历史可交易池。
              </Insight>
              <Insight icon={Layers3} title="动态换成员只多 0.37pp">
                固定点池 <b>{fmtSignedRatioPct(fixedReturn)}</b> → 动态点池 <b>{fmtSignedRatioPct(dynamicReturn)}</b>，
                改善有限；2024-2026 <b>{fmtSignedRatioPct(dynamic2024?.stats.total_return)}</b>
                仍远低于同期等权 <b>{fmtSignedRatioPct(dynamic2024?.benchmark.avg_return)}</b>。
              </Insight>
              <Insight icon={ShieldAlert} title="样本外没有稳定优势">
                固定点池 walk-forward 4/8 折正收益、4/8 折跑赢等权，测试段复利
                <b> {fmtSignedRatioPct(fixed?.walkforward?.compounded_return)} </b>
                vs 等权 <b> {fmtSignedRatioPct(fixed?.walkforward?.benchmark_compounded)} </b>；
                动态池 8 折 walk-forward 尚未补跑。
              </Insight>
              <Insight icon={Target} title="结论用于研究，不用于实盘">
                历史回测不是收益承诺；当前工作台台账为{sm.demo_mode ? '演示账户' : '本地只读账户'}，交易计划与权益数据仅用于本地复核。
              </Insight>
            </div>
          </div>

          <details className="fusion-details">
            <summary>
              <span>回测明细 · 分半、walk-forward 与策略对比</span>
              <ChevronDown className="h-3.5 w-3.5" />
            </summary>
            <div className="fusion-details-body">
              <div className="fusion-table-wrap">
                <table role="table" className="fusion-table fusion-table-summary" aria-label="点池全周期对比">
                  <thead role="rowgroup">
                    <tr role="row">
                      <th scope="col" role="columnheader">口径 / 区间</th>
                      <th scope="col" role="columnheader">策略</th>
                      <th scope="col" role="columnheader">等权</th>
                      <th scope="col" role="columnheader">超额</th>
                      <th scope="col" role="columnheader">最大回撤</th>
                      <th scope="col" role="columnheader">笔数</th>
                      <th scope="col" role="columnheader">Sharpe</th>
                    </tr>
                  </thead>
                  <tbody role="rowgroup">
                    <tr role="row">
                      <td role="cell">展示池 296 只 · 全周期</td>
                      <td role="cell" className={returnTone(pool296Return)}>{fmtSignedRatioPct(pool296Return)}</td>
                      <td role="cell">{fmtSignedRatioPct(pool296Bench)}</td>
                      <td role="cell">{fmtSignedPp(pool296Delta)}</td>
                      <td role="cell" className="text-danger">{fmtRatioPct(pool296?.stats.max_drawdown)}</td>
                      <td role="cell">{fmtNum(pool296?.stats.n_trades)}</td>
                      <td role="cell">{pool296?.stats.sharpe?.toFixed(2) ?? '—'}</td>
                    </tr>
                    <tr role="row">
                      <td role="cell">固定点池 300 只 · 全周期</td>
                      <td role="cell" className={returnTone(fixedReturn)}>{fmtSignedRatioPct(fixedReturn)}</td>
                      <td role="cell">{fmtSignedRatioPct(fixedBench)}</td>
                      <td role="cell">{fmtSignedPp(fixedDelta)}</td>
                      <td role="cell" className="text-danger">{fmtRatioPct(fixed?.stats.max_drawdown)}</td>
                      <td role="cell">{fmtNum(fixed?.stats.n_trades)}</td>
                      <td role="cell">{fixed?.stats.sharpe?.toFixed(2) ?? '—'}</td>
                    </tr>
                    <tr role="row">
                      <td role="cell">固定点池 · 2021-2023</td>
                      <td role="cell" className={returnTone(fixed2021?.stats.total_return)}>{fmtSignedRatioPct(fixed2021?.stats.total_return)}</td>
                      <td role="cell">{fmtSignedRatioPct(fixed2021?.benchmark.avg_return)}</td>
                      <td role="cell">{fmtSignedPp(fixed2021?.stats.total_return != null && fixed2021?.benchmark.avg_return != null ? (fixed2021.stats.total_return - fixed2021.benchmark.avg_return) * 100 : null)}</td>
                      <td role="cell" className="text-danger">{fmtRatioPct(fixed2021?.stats.max_drawdown)}</td>
                      <td role="cell">{fmtNum(fixed2021?.stats.n_trades)}</td>
                      <td role="cell">{fixed2021?.stats.sharpe?.toFixed(2) ?? '—'}</td>
                    </tr>
                    <tr role="row">
                      <td role="cell">固定点池 · 2024-2026</td>
                      <td role="cell" className={returnTone(fixed2024?.stats.total_return)}>{fmtSignedRatioPct(fixed2024?.stats.total_return)}</td>
                      <td role="cell">{fmtSignedRatioPct(fixed2024?.benchmark.avg_return)}</td>
                      <td role="cell">{fmtSignedPp(fixed2024?.stats.total_return != null && fixed2024?.benchmark.avg_return != null ? (fixed2024.stats.total_return - fixed2024.benchmark.avg_return) * 100 : null)}</td>
                      <td role="cell" className="text-danger">{fmtRatioPct(fixed2024?.stats.max_drawdown)}</td>
                      <td role="cell">{fmtNum(fixed2024?.stats.n_trades)}</td>
                      <td role="cell">{fixed2024?.stats.sharpe?.toFixed(2) ?? '—'}</td>
                    </tr>
                    <tr role="row">
                      <td role="cell">动态点池 440 只 · 全周期</td>
                      <td role="cell" className={returnTone(dynamicReturn)}>{fmtSignedRatioPct(dynamicReturn)}</td>
                      <td role="cell">{fmtSignedRatioPct(dynamicBench)}</td>
                      <td role="cell">{fmtSignedPp(dynamicDelta)}</td>
                      <td role="cell" className="text-danger">{fmtRatioPct(dynamic?.stats.max_drawdown)}</td>
                      <td role="cell">{fmtNum(dynamic?.stats.n_trades)}</td>
                      <td role="cell">{dynamic?.stats.sharpe?.toFixed(2) ?? '—'}</td>
                    </tr>
                    <tr role="row">
                      <td role="cell">动态点池 · 2024-2026</td>
                      <td role="cell" className={returnTone(dynamic2024?.stats.total_return)}>{fmtSignedRatioPct(dynamic2024?.stats.total_return)}</td>
                      <td role="cell">{fmtSignedRatioPct(dynamic2024?.benchmark.avg_return)}</td>
                      <td role="cell">{fmtSignedPp(dynamic2024?.stats.total_return != null && dynamic2024?.benchmark.avg_return != null ? (dynamic2024.stats.total_return - dynamic2024.benchmark.avg_return) * 100 : null)}</td>
                      <td role="cell" className="text-danger">{fmtRatioPct(dynamic2024?.stats.max_drawdown)}</td>
                      <td role="cell">{fmtNum(dynamic2024?.stats.n_trades)}</td>
                      <td role="cell">{dynamic2024?.stats.sharpe?.toFixed(2) ?? '—'}</td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <div className="fusion-detail-copy">
                固定点池 walk-forward：{fixed?.walkforward?.positive ?? '—'}/{fixed?.walkforward?.valid ?? '—'} 折正收益，
                {fixed?.walkforward?.beat_pool ?? '—'}/{fixed?.walkforward?.valid ?? '—'} 折跑赢等权；
                测试段复利 {fmtSignedRatioPct(fixed?.walkforward?.compounded_return)}，同期等权 {fmtSignedRatioPct(fixed?.walkforward?.benchmark_compounded)}。
                展示池 walk-forward：{pool296?.walkforward?.positive ?? '—'}/{pool296?.walkforward?.valid ?? '—'} 折正收益，
                {pool296?.walkforward?.beat_pool ?? '—'}/{pool296?.walkforward?.valid ?? '—'} 折跑赢等权。
                {dynamicExcluded && ` 动态池 2021-2023：${dynamicExcluded.reason}。`}
              </div>

              {fixed?.walkforward?.details?.length ? (
                <div className="fusion-table-wrap">
                  <table role="table" className="fusion-table fusion-table-folds" aria-label="固定点池 walk-forward 分折明细">
                    <thead role="rowgroup">
                      <tr role="row">
                        <th scope="col" role="columnheader">固定点池 · 折</th>
                        <th scope="col" role="columnheader">测试区间</th>
                        <th scope="col" role="columnheader">vol_max</th>
                        <th scope="col" role="columnheader">策略</th>
                        <th scope="col" role="columnheader">等权</th>
                        <th scope="col" role="columnheader">回撤</th>
                      </tr>
                    </thead>
                    <tbody role="rowgroup">
                      {fixed.walkforward.details.map((fold) => (
                        <tr role="row"
                          key={fold.fold}
                          className={clsx('fusion-fold-row', fold.return != null && fold.return >= 0 ? 'is-up' : 'is-down')}
                        >
                          <td role="cell">{fold.fold}</td>
                          <td role="cell">{fold.test_start} ~ {fold.test_end}</td>
                          <td role="cell">{fold.selected_vol_max?.toFixed(2) ?? '—'}</td>
                          <td role="cell" className={returnTone(fold.return)}>{fmtSignedRatioPct(fold.return)}</td>
                          <td role="cell">{fmtSignedRatioPct(fold.benchmark)}</td>
                          <td role="cell" className="text-danger">{fmtRatioPct(fold.max_drawdown)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <div className="fusion-fold-note">绿行＝该折正收益，红行＝该折亏损；按时间顺序，不排名。</div>
                </div>
              ) : null}

              {comparison.length > 1 && (
                <div className="fusion-table-wrap">
                  <table role="table" className="fusion-table fusion-table-runs" aria-label="全周期策略对比">
                    <thead role="rowgroup">
                      <tr role="row">
                        <th scope="col" role="columnheader">全周期策略对比 · 原始 100 只研究池</th>
                        <th scope="col" role="columnheader">总收益</th>
                        <th scope="col" role="columnheader">最大回撤</th>
                        <th scope="col" role="columnheader">胜率</th>
                        <th scope="col" role="columnheader">笔数</th>
                      </tr>
                    </thead>
                    <tbody role="rowgroup">
                      {comparison.map((row) => (
                        <tr role="row" key={row.run_id}>
                          <td role="cell">
                            {row.display_name || row.strategy_name}
                            {row.run_id === latestBt?.run_id ? ' · 代表' : ''}
                          </td>
                          <td role="cell" className={returnTone(row.stats.total_return)}>{fmtSignedRatioPct(row.stats.total_return)}</td>
                          <td role="cell" className="text-danger">{fmtRatioPct(row.stats.max_drawdown)}</td>
                          <td role="cell">{fmtRatioPct(row.stats.win_rate)}</td>
                          <td role="cell">{fmtNum(row.stats.n_trades)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </details>
        </Panel>

        <Panel className="fusion-picks">
          <PanelHead
            icon={Sparkles}
            title="选股与研判"
            kicker="LOCAL PICKS & FORECAST"
            aside={(
              <>
                <Tag tone="accent">{picks?.candidate_count ?? 0} 只候选</Tag>
                {picks?.latest_date && <Tag>{picks.latest_date}</Tag>}
                {picks?.engine_count ? <Tag>{picks.engine_count} 个引擎</Tag> : null}
                {strategyHealth?.ok && (
                  <Tag tone={strategyHealth.normal_count >= strategyHealth.env_rows ? 'good' : 'warn'}>
                    策略正常 {strategyHealth.normal_count}/{strategyHealth.env_rows}
                  </Tag>
                )}
              </>
            )}
          />
          <div className="fusion-picks-top">
            <div className="fusion-forecast">
              <div className="fusion-subhead">
                <span>次日市场研判</span>
                <Tag tone="warn">{forecast?.is_reference_only ? '参考模型' : '模型输出'}</Tag>
              </div>
              {forecastAvailable ? (
                <>
                  <div className="fusion-forecast-title">
                    <strong>{forecast?.benchmark_name || forecast?.benchmark_code || '基准'}</strong>
                    <span>{fmtDate(forecast?.base_date)} → {fmtDate(forecast?.target_date)}</span>
                  </div>
                  <div className="fusion-prob-row">
                    {forecastProbs.map((item) => (
                      <div className={`fusion-prob fusion-prob-${item.tone}`} key={item.label}>
                        <span>{item.label}</span>
                        <strong>{fmtPct(item.value)}</strong>
                        <div className="fusion-prob-track">
                          <i style={{ width: `${Math.max(0, Math.min(100, item.value ?? 0))}%` }} />
                        </div>
                      </div>
                    ))}
                  </div>
                  <div className="fusion-forecast-meta">
                    <span>预期收益 <strong className={returnTone(forecast?.expected_return)}>{fmtSignedPct(forecast?.expected_return)}</strong></span>
                    <span>区间 <strong>{fmtSignedPct(forecast?.return_p10)} ~ {fmtSignedPct(forecast?.return_p90)}</strong></span>
                    <span>置信度 <strong>{CONFIDENCE_LABEL[forecast?.confidence || ''] || forecast?.confidence || '—'}</strong></span>
                    <span>相似样本 <strong>{fmtNum(forecast?.sample_size)}</strong></span>
                  </div>
                  {forecast?.analysis_summary && (
                    <p className="fusion-forecast-summary">{forecast.analysis_summary}</p>
                  )}
                  <div className="fusion-forecast-review">
                    {forecast?.direction_hit != null
                      ? `目标日已复盘 · ${Number(forecast.direction_hit) ? '方向命中' : '方向未命中'}（实际 ${fmtSignedPct(forecast?.actual_return)}）`
                      : '目标日尚未复盘；概率与预期收益均为模型参考输出。'}
                  </div>
                </>
              ) : (
                <div className="fusion-empty-note">
                  暂无市场研判记录{forecast?.error ? `：${forecast.error}` : '。'}
                </div>
              )}
            </div>
            <div className="fusion-judgment">
              <div className="fusion-subhead">
                <span>模型研判</span>
                <Tag tone={judgment?.is_simulated ? 'warn' : 'accent'}>
                  {judgment?.is_simulated ? '离线模拟' : '参考输出'}
                </Tag>
              </div>
              {judgmentAvailable ? (
                <>
                  <div className="fusion-judgment-head">
                    <strong>{judgment?.provider || '模型'}</strong>
                    <span>{fmtDate(judgment?.trade_date)}</span>
                  </div>
                  <div className="fusion-judgment-row">
                    <span>关注方向</span>
                    <p>{judgment?.pick_target || '—'}</p>
                  </div>
                  <div className="fusion-judgment-row">
                    <span>执行逻辑</span>
                    <p>{judgment?.pick_logic || '—'}</p>
                  </div>
                  <div className="fusion-judgment-row">
                    <span>风险提示</span>
                    <p>{judgment?.risk_tips || '—'}</p>
                  </div>
                </>
              ) : (
                <div className="fusion-empty-note">
                  暂无模型研判记录{judgment?.error ? `：${judgment.error}` : '。'}
                </div>
              )}
            </div>
          </div>

          {pickCandidates.length > 0 ? (
            <>
              <div className="fusion-table-wrap">
                <table role="table" className="fusion-table fusion-picks-table" aria-label="本地选股候选">
                  <thead role="rowgroup">
                    <tr role="row">
                      <th scope="col" role="columnheader">标的 / 行业</th>
                      <th scope="col" role="columnheader">引擎 / 周期</th>
                      <th scope="col" role="columnheader">质量分</th>
                      <th scope="col" role="columnheader">建议</th>
                      <th scope="col" role="columnheader">买入区间</th>
                      <th scope="col" role="columnheader">止损</th>
                      <th scope="col" role="columnheader">信号 / 共振</th>
                      <th scope="col" role="columnheader">历史胜率 / 样本</th>
                    </tr>
                  </thead>
                  <tbody role="rowgroup">
                    {pickCandidates.map((item) => (
                      <tr role="row" key={item.id}>
                        <td role="cell">
                          <strong>{item.name}</strong>
                          <span className="fusion-cell-sub">{item.symbol}{item.industry ? ` · ${item.industry}` : ''}</span>
                        </td>
                        <td role="cell">
                          {(item.engines && item.engines.length > 0 ? item.engines : [item.engine])
                            .map((engine) => ENGINE_LABEL[engine] || engine)
                            .join(' / ')}
                          {item.horizon ? <span className="fusion-cell-sub">{HORIZON_LABEL[item.horizon] || item.horizon}</span> : null}
                        </td>
                        <td role="cell"><strong>{item.quality_score?.toFixed(1) ?? '—'}</strong></td>
                        <td role="cell">{item.advice || '—'}</td>
                        <td role="cell">{item.buy_zone || '—'}</td>
                        <td role="cell">{fmtPrice(item.stop_loss)}</td>
                        <td role="cell">
                          {item.signal_score?.toFixed(1) ?? '—'}
                          <span className="fusion-cell-sub">
                            {item.resonance_star != null ? `${item.resonance_star}★` : '—'}
                            {item.confidence != null ? ` · 置信 ${(item.confidence * 100).toFixed(0)}%` : ''}
                          </span>
                        </td>
                        <td role="cell">
                          {item.bt_win_rate != null ? `${item.bt_win_rate.toFixed(1)}%` : '—'}
                          <span className="fusion-cell-sub">{item.bt_samples != null ? `${item.bt_samples} 样本` : '—'}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="fusion-picks-foot">
                <span>
                  最新批次 {fmtDate(picks?.latest_date)} · {pickBatches.length} 个引擎 · 原始 {fmtNum(picks?.raw_candidate_count)} 条 → 去重 {fmtNum(picks?.candidate_count)} 只
                </span>
                <span>候选来自内置本地选股引擎，未经过 TSP 样本外验证。</span>
              </div>
            </>
          ) : (
            <div className="fusion-empty-note">
              {picks?.ok ? '最新批次暂无候选。' : `选股数据不可用${picks?.error ? `：${picks.error}` : ''}。`}
            </div>
          )}

          {strategyHealth?.ok && strategyItems.length > 0 && (
            <div className="fusion-health">
              <div className="fusion-health-head">
                <span>策略健康度 · 滚动 10 日胜率</span>
                <span>
                  {strategyHealth.strategy_count} 个策略 · 均值 {fmtPct(strategyHealth.avg_rolling10_win)}
                  {strategyHealth.skill?.available && strategyHealth.skill.state_counts
                    ? ` · 技能强化 ${strategyHealth.skill.state_counts['强化'] ?? 0} / 淘汰 ${strategyHealth.skill.state_counts['淘汰'] ?? 0}`
                    : ''}
                </span>
              </div>
              <div className="fusion-health-grid">
                {strategyItems.map((item) => (
                  <div className="fusion-health-item" key={item.strategy}>
                    <div className="fusion-health-top">
                      <strong>{ENGINE_LABEL[item.strategy] || item.strategy}</strong>
                      <span>{fmtPct(item.avg_win)}</span>
                    </div>
                    <div className="fusion-health-bar">
                      <i style={{ width: `${Math.max(4, Math.min(100, item.avg_win ?? 0))}%` }} />
                    </div>
                    <span className="fusion-health-note">
                      {item.normal_count}/{item.env_count} 环境正常
                      {item.worst_gap != null ? ` · 最差差 ${fmtSignedPp(item.worst_gap)}` : ''}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="fusion-callout fusion-callout-warn">
            <CircleAlert className="mt-0.5 h-3.5 w-3.5 flex-none" />
            <span>
              <strong>选股与研判只作研究候选：</strong>
              {rg.ok && !rg.strong_only_allowed
                ? `当前环境 ${rg.latest?.label || '—'}，仅强势策略暂停开新仓，候选先观察。`
                : '即使环境允许，也要结合 TSP 回测结论与止损纪律复核。'}
              {judgment?.is_simulated ? ' 模型研判为离线模拟输出，不代表真实模型结论。' : ''}
              {forecast?.is_reference_only ? ' 市场研判为参考模型输出，不构成涨跌预测。' : ''}
            </span>
          </div>
        </Panel>

        <Panel className="fusion-news-panel">
          <PanelHead
            icon={Newspaper}
            title="本地资讯与公告"
            kicker="LOCAL NEWSROOM"
            aside={(
              <>
                <Tag tone={newsItems.length ? 'accent' : 'neutral'}>{newsItems.length} 条快讯</Tag>
                <Tag tone={announcementItems.length ? 'accent' : 'neutral'}>{announcementItems.length} 条公告</Tag>
                {newsFeed && !newsFeed.ok && <Tag tone="warn">本地缓存不可读</Tag>}
              </>
            )}
          />
          {newsItems.length > 0 || announcementItems.length > 0 ? (
            <div className="fusion-news-grid">
              <section className="fusion-news-col" aria-label="市场快讯">
                <div className="fusion-news-col-head">
                  <strong>市场快讯</strong>
                  <span>缓存共 {fmtNum(rm.news)} 条 · 展示最新 {newsItems.length} 条</span>
                </div>
                <div className="fusion-news-list">
                  {newsItems.map((item, index) => (
                    <article className="fusion-news-item" key={`news-${item.id ?? index}`}>
                      {item.url ? (
                        <a href={item.url} target="_blank" rel="noreferrer" className="fusion-news-title">
                          {item.title}
                        </a>
                      ) : (
                        <span className="fusion-news-title">{item.title}</span>
                      )}
                      <div className="fusion-news-meta">
                        <span>{fmtNewsTime(item.published_at)}</span>
                        <span>·</span>
                        <span>{item.source || '本地快讯'}</span>
                        {(item.tags ?? []).map((tag) => <Tag key={tag}>{tag}</Tag>)}
                      </div>
                      {item.summary && <p className="fusion-news-summary">{item.summary}</p>}
                    </article>
                  ))}
                </div>
              </section>
              <section className="fusion-news-col" aria-label="公司公告">
                <div className="fusion-news-col-head">
                  <strong>公司公告</strong>
                  <span>缓存共 {fmtNum(rm.announcements)} 条 · 展示最新 {announcementItems.length} 条</span>
                </div>
                <div className="fusion-news-list">
                  {announcementItems.map((item, index) => (
                    <article className="fusion-news-item" key={`ann-${item.id ?? index}`}>
                      {item.url ? (
                        <a href={item.url} target="_blank" rel="noreferrer" className="fusion-news-title">
                          {item.title}
                        </a>
                      ) : (
                        <span className="fusion-news-title">{item.title}</span>
                      )}
                      <div className="fusion-news-meta">
                        <span>{fmtNewsTime(item.published_at)}</span>
                        <span>·</span>
                        <span>{item.source || '本地公告'}</span>
                        {(item.stock_name || item.stock_code) && (
                          <Tag>{item.stock_name || item.stock_code}</Tag>
                        )}
                      </div>
                    </article>
                  ))}
                </div>
              </section>
            </div>
          ) : (
            <div className="fusion-empty-note">
              {newsFeed?.error ? `资讯缓存不可读：${newsFeed.error}` : '本地 real_market.db 暂无资讯或公告缓存。'}
            </div>
          )}
          <div className="fusion-news-foot">
            <CircleAlert className="h-3 w-3" />
            <span>仅展示本地缓存的最新条目，标题与摘要按原文截断，不构成投资建议；点击标题跳转原始来源。</span>
          </div>
        </Panel>

        <div className="fusion-main-grid">
          <Panel className="fusion-span-5">
            <PanelHead
              icon={Landmark}
              title="当前交易计划"
              kicker="TRADE PLAN"
              aside={plan ? <Tag tone={plan.executable && rg.strong_only_allowed ? 'good' : 'neutral'}>{plan.executable && rg.strong_only_allowed ? '可执行' : '观察'}</Tag> : <Tag>空</Tag>}
            />
            {plan ? (
              <>
                <div className="fusion-plan-head">
                  <div className="fusion-plan-name">
                    {plan.name}
                    <span className="fusion-plan-symbol">{plan.symbol}</span>
                  </div>
                  <span className="text-[9px] text-muted">来自本地交易计划台账</span>
                </div>
                <div className="fusion-plan-verdict">
                  <div className="fusion-plan-verdict-row">
                    <span>结论</span>
                    <strong className={plan.executable && rg.strong_only_allowed ? 'text-bull' : 'text-warning'}>
                      {!plan.executable
                        ? '观察 · 暂不入场'
                        : rg.strong_only_allowed
                          ? '可执行 · 等回踩再动手'
                          : '观察 · 环境不允开新仓'}
                    </strong>
                  </div>
                  <div className="fusion-plan-verdict-row">
                    <span>入场理由</span>
                    <em>{plan.buy_logic || '—'}</em>
                  </div>
                  <div className="fusion-plan-verdict-row">
                    <span>失效条件</span>
                    <em>
                      跌破止损 {plan.stop_loss?.toFixed(2) ?? '—'} 即离场；
                      {rg.strong_only_allowed
                        ? '环境允许开新仓，但需按仓位上限执行。'
                        : `当前环境 ${rg.latest.label}，仅强势策略暂停开新仓，本计划只观察。`}
                    </em>
                  </div>
                </div>
                <PlanLevel plan={plan} />
                <div className="fusion-plan-metrics">
                  <div className="fusion-plan-metric">
                    <span>入场</span>
                    <strong>{plan.entry_price?.toFixed(2) ?? '—'}</strong>
                  </div>
                  <div className="fusion-plan-metric">
                    <span>止损</span>
                    <strong className="text-bear">{plan.stop_loss?.toFixed(2) ?? '—'}</strong>
                  </div>
                  <div className="fusion-plan-metric">
                    <span>目标</span>
                    <strong className="text-bull">{plan.take_profit?.toFixed(2) ?? '—'}</strong>
                  </div>
                  <div className="fusion-plan-metric">
                    <span>仓位</span>
                    <strong>{plan.position_pct != null ? `${plan.position_pct}%` : '—'}</strong>
                  </div>
                  <div className="fusion-plan-metric">
                    <span>盈亏比</span>
                    <strong>{plan.rr_ratio?.toFixed(2) ?? '—'}</strong>
                  </div>
                </div>
                <div className="fusion-plan-actions">
                  <Link to="/screener" className="fusion-btn">打开选股 <ArrowUpRight className="h-3 w-3" /></Link>
                  <Link to="/backtest" className="fusion-btn">打开回测 <ArrowUpRight className="h-3 w-3" /></Link>
                  <Link to="/watchlist" className="fusion-btn">打开自选 <ArrowUpRight className="h-3 w-3" /></Link>
                </div>
                <div className="fusion-plan-steps">
                  <div className="fusion-plan-step">
                    <b>1</b>
                    <div>
                      <strong>等回踩 {plan.entry_price?.toFixed(2) ?? '—'} 再动手</strong>
                      <span>不追高；未回到入场价前只观察，不提前建仓。</span>
                    </div>
                  </div>
                  <div className="fusion-plan-step">
                    <b>2</b>
                    <div>
                      <strong>触发后按 {plan.position_pct != null ? `${plan.position_pct}%` : '—'} 仓位建仓</strong>
                      <span>先用止损距离算单笔风险，再决定手数。</span>
                    </div>
                  </div>
                  <div className="fusion-plan-step">
                    <b>3</b>
                    <div>
                      <strong>跌破 {plan.stop_loss?.toFixed(2) ?? '—'} 离场，触及 {plan.take_profit?.toFixed(2) ?? '—'} 止盈</strong>
                      <span>先执行止损，再谈目标价；不为浮亏找理由。</span>
                    </div>
                  </div>
                </div>
                {sm.trade_plan_count > 1 && (
                  <div className="fusion-callout">
                    <CircleAlert className="mt-0.5 h-3.5 w-3.5 flex-none" />
                    <span>
                      当前只展示最新一条计划；另有 {sm.trade_plan_count - 1} 条未列出，完整清单见交易计划台账。
                    </span>
                  </div>
                )}
                {sm.demo_mode && (
                  <div className="fusion-callout fusion-callout-warn">
                    <CircleAlert className="mt-0.5 h-3.5 w-3.5 flex-none" />
                    <span>交易计划来自演示台账，仅用于联调；不要据此下单。</span>
                  </div>
                )}
              </>
            ) : (
              <div className="fusion-callout">
                <CircleAlert className="mt-0.5 h-3.5 w-3.5 flex-none" />
                <span>暂无交易计划。可先到选股页生成候选，再到回测页验证。</span>
              </div>
            )}
          </Panel>

          <Panel className="fusion-span-7">
            <PanelHead
              icon={Database}
              title="数据底座"
              kicker="HEALTH CHECK"
              aside={<Tag tone="accent"><CheckCircle2 className="h-2.5 w-2.5" /> 只读体检</Tag>}
            />
            <div className="fusion-source-list">
              <SourceCard
                name="real_market.db"
                ok={rm.ok}
                meta={[
                  { label: '标的', value: fmtNum(rm.universe) },
                  { label: '日线', value: fmtNum(rm.kline_rows) },
                  { label: '估值', value: fmtNum(rm.valuation_rows) },
                  { label: '公告/新闻', value: `${fmtNum(rm.announcements)}/${fmtNum(rm.news)}` },
                ]}
                note={`最近交易日 ${fmtDate(rm.latest_date)}；快照池覆盖 ${fmtNum(rm.universe)} 只，组合口径 ${fmtNum(combinedUniverse)} 只。`}
              />
              <SourceCard
                name="research_long.db"
                ok={rs.ok}
                meta={[
                  { label: '标的', value: fmtNum(rs.symbols) },
                  { label: '日线', value: fmtNum(rs.kline_rows) },
                  { label: '指数行', value: fmtNum(rs.index_rows) },
                  { label: '区间', value: `${fmtDate(rs.start)} ~ ${fmtDate(rs.end)}` },
                ]}
                note="296 只当前上市研究池；点池复核在回测区单独列示，不混入展示池口径。"
              />
              <SourceCard
                name="regime_history"
                ok={rg.ok}
                meta={[
                  { label: '天数', value: fmtNum(rg.days) },
                  { label: '最新', value: rg.ok ? `${rg.latest.label} · ${rg.latest.score ?? '—'} 分` : '未计算' },
                  { label: '强势/偏强', value: rg.ok ? `${rg.strong_pct}%` : '—' },
                ]}
                note="T-1 环境，避免未来函数；2021-2023 早期有效样本以研究池为主。"
              />
            </div>
            <div className="fusion-data-foot">
              <span>日线源行数 {fmtNum(sourceDailyRows)} · 研究库 {fmtNum(rs.kline_rows)} 行</span>
              <span>{sm.demo_mode ? '行情来自真实库；权益/持仓为演示。' : '工作台共用同一套本地真实库。'}</span>
            </div>
          </Panel>
        </div>

        <details className="fusion-footer">
          <summary>
            <span>口径说明 · 数据边界与已知限制</span>
            <ChevronDown className="h-3.5 w-3.5" />
          </summary>
          <div className="fusion-footer-body">
            <ul>
              {data.notes.map((note) => <li key={note}>{note}</li>)}
            </ul>
            <div className="mt-2 text-[8px] text-muted">
              工作台总览接口 custom/stock-monitor/overview · {data.source} · 生成 {fmtGenerated(data.generated_at)}
            </div>
          </div>
        </details>
      </div>
    </div>
  )
}
