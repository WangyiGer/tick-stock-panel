// @vitest-environment jsdom
import { act } from 'react'
import { createRoot } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, expect, it, vi } from 'vitest'
import { FusionPage } from './Page'

const overview = {
  generated_at: '2026-12-12 14:30:00',
  source: 'stock-monitor SQLite（只读）',
  real_market: {
    ok: true,
    universe: 800,
    combined_universe: 1024,
    kline_rows: 4030,
    valuation_rows: 5581,
    announcements: 150,
    news: 1123,
    latest_date: '2026-12-04',
  },
  research: {
    ok: true,
    symbols: 296,
    kline_rows: 410219,
    index_rows: 8610,
    start: '2021-01-04',
    end: '2026-12-04',
  },
  stock_monitor: {
    ok: true,
    demo_mode: true,
    cash_remark: '演示账户现金',
    cash: 600000,
    cash_note: '当前 stock_monitor.db 为演示账户。',
    total_equity: 600000,
    equity_date: '2026-12-04',
    daily_pnl_pct: 1.25,
    max_drawdown_pct: -59.91,
    equity_reset_suspected: false,
    risk_level: 'info',
    risk_alert_count: 0,
    risk_alerts: [],
    open_positions: [],
    open_position_count: 0,
    positions_note: '当前为演示账户，open 持仓 0 笔，不是真实持仓。',
    trade_plans: [],
    trade_plan_count: 0,
    news_feed: {
      ok: true,
      error: null,
      news_count: 1,
      announcement_count: 1,
      news: [{
        id: 1,
        title: '银行板块午后走强',
        summary: '本地缓存快讯摘要',
        source: 'sina_7x24',
        url: 'https://example.com/n1',
        published_at: '2026-12-04 15:10:00',
        tags: ['平安银行'],
      }],
      announcements: [{
        id: 1,
        stock_code: '000001.SZ',
        stock_name: '平安银行',
        title: '平安银行:关于2026年中期分红的公告',
        source: 'eastmoney',
        url: 'https://example.com/a1',
        published_at: '2026-12-04',
      }],
    },
  },
  regime: {
    ok: true,
    days: 1435,
    start: '2021-01-04',
    end: '2026-12-04',
    latest: { date: '2026-12-04', state: 'weak', label: '弱势', score: 5, phase: '退潮' },
    distribution: [
      { state: 'strong', label: '强势', count: 100, pct: 7 },
      { state: 'lean_strong', label: '偏强', count: 462, pct: 32.2 },
      { state: 'range', label: '震荡', count: 420, pct: 29.3 },
      { state: 'lean_weak', label: '偏弱', count: 300, pct: 20.9 },
      { state: 'weak', label: '弱势', count: 153, pct: 10.6 },
    ],
    strong_pct: 39.2,
    strong_only_allowed: false,
    strong_or_lean_allowed: false,
  },
  backtest: {
    ok: true,
    strategy_count: 5,
    run_count: 0,
    full_run_count: 0,
    latest: null,
    featured: null,
    comparison: [],
    benchmark: null,
    rolling: null,
    walkforward: null,
    expanded: null,
    pit: null,
    pit_dynamic: null,
  },
  notes: ['价格为前复权；TSP 复权因子显式为空，避免二次复权。'],
}

const jsonResponse = (body: unknown, ok = true, status = 200) => ({
  ok,
  status,
  json: async () => body,
} as Response)

let cleanup = async () => {}
afterEach(async () => {
  await cleanup()
  cleanup = async () => {}
  vi.unstubAllGlobals()
})

async function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const host = document.createElement('div')
  const root = createRoot(host)
  cleanup = async () => { await act(async () => root.unmount()) }
  await act(async () => {
    root.render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <FusionPage />
        </MemoryRouter>
      </QueryClientProvider>,
    )
  })
  return host
}

async function waitForText(host: HTMLElement, text: string) {
  await vi.waitFor(() => expect(host.textContent).toContain(text))
  await act(async () => {})
}

it('首屏显示读取状态，不把未返回的数据当成空账户', async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true })
  vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(() => {})))

  const host = await renderPage()

  expect(host.textContent).toContain('正在读取融合数据')
  expect(host.textContent).not.toContain('演示台账 · 非实盘')
})

it('真实接口返回后展示账户口径、风险标签与同步失败恢复路径', async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true })
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const url = String(input)
    if (url.includes('/api/custom/stock-monitor/overview')) {
      return Promise.resolve(jsonResponse(overview))
    }
    if (url.includes('/api/pipeline/run')) {
      return Promise.resolve(jsonResponse({ detail: '管道故障' }, false, 500))
    }
    return Promise.reject(new Error(`unexpected fetch: ${url}`))
  })
  vi.stubGlobal('fetch', fetchMock)

  const host = await renderPage()
  await waitForText(host, '工作台总览')

  expect(host.textContent).toContain('工作台总览')
  expect(host.textContent).toContain('TSP 量化工作台')
  expect(host.textContent).toContain('演示台账 · 非实盘')
  expect(host.textContent).not.toContain('原工作台')
  expect(host.textContent).toContain('不是真实持仓')
  expect(host.textContent).toContain('60.00')
  expect(host.textContent).toContain('弱势')
  expect(fetchMock).toHaveBeenCalledWith(
    '/api/custom/stock-monitor/overview',
    expect.objectContaining({ credentials: 'include' }),
  )

  const syncButton = [...host.querySelectorAll('button')]
    .find((button) => button.textContent?.includes('同步行情'))
  expect(syncButton).toBeTruthy()

  await act(async () => {
    syncButton!.dispatchEvent(new MouseEvent('click', { bubbles: true }))
  })
  await waitForText(host, '同步失败：Error: 管道故障')
})

it('接口失败时展示可重试的错误状态', async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true })
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse({}, false, 500))))

  const host = await renderPage()
  await waitForText(host, '融合数据加载失败')

  expect(host.textContent).toContain('总览接口 HTTP 500')
  expect([...host.querySelectorAll('button')].some((button) => button.textContent?.includes('重试'))).toBe(true)
})

it('现金与持仓占比按当前权益计算，不写死 100%', async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true })
  const mixedOverview = {
    ...overview,
    stock_monitor: {
      ...overview.stock_monitor,
      cash: 300000,
      open_position_count: 1,
      open_positions: [{
        id: 1,
        symbol: '600519.SH',
        name: '贵州茅台',
        shares: 100,
        cost_price: 1500,
        stop_loss: 1400,
        take_profit: 1800,
        opened_date: '2026-11-01',
        market_price: 1600,
        market_value: 160000,
        market_date: '2026-12-04',
        unrealized_pnl: 10000,
        unrealized_pnl_pct: 6.6667,
      }],
    },
  }
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(mixedOverview))))

  const host = await renderPage()
  await waitForText(host, '现金占比 50.0%')

  expect(host.textContent).toContain('持仓市值≈ 30.00 万')
  expect(host.textContent).toContain('50.0%')
  expect(host.textContent).toContain('持仓明细 · OPEN POSITIONS')
  expect(host.textContent).toContain('1 笔 · 浮盈 +1.00 万')
  expect(host.textContent).toContain('贵州茅台')
  expect(host.textContent).toContain('600519.SH')
  expect(host.textContent).toContain('1500.00')
  expect(host.textContent).toContain('现价 1600.00')
  expect(host.textContent).toContain('16.00 万')
  expect(host.textContent).toContain('浮盈 +1.00 万')
  expect(host.textContent).toContain('收益率 +6.67%')

  const cashBar = host.querySelector<HTMLElement>('.fusion-split-cash')
  const posBar = host.querySelector<HTMLElement>('.fusion-split-pos')
  expect(cashBar?.style.width).toBe('50%')
  expect(posBar?.style.width).toBe('50%')
})

it('真实台账现金与权益不一致时，把后端口径提示带到界面', async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true })
  const mismatchOverview = {
    ...overview,
    stock_monitor: {
      ...overview.stock_monitor,
      demo_mode: false,
      cash: 600000,
      total_equity: 1496500,
      max_drawdown_pct: -59.91,
      cash_note: '源库 cash 为 600,000.00，权益快照为 1,496,500.00，差额 896,500.00 未回补。',
    },
  }
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(mismatchOverview))))

  const host = await renderPage()
  await waitForText(host, '差额 896,500.00 未回补')

  expect(host.textContent).not.toContain('演示台账 · 非实盘')
  expect(host.textContent).toContain('差额 896,500.00 未回补')
  expect(host.textContent).toContain('当前读取本地只读台账')
  expect(host.textContent).toContain('本地只读')
})

it('多交易计划时提示只展示最新一条', async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true })
  const multiPlanOverview = {
    ...overview,
    stock_monitor: {
      ...overview.stock_monitor,
      trade_plans: [{
        id: 1,
        symbol: '600519.SH',
        name: '贵州茅台',
        buy_logic: '回踩均线',
        entry_price: 1500,
        stop_loss: 1450,
        take_profit: 1600,
        position_pct: 10,
        rr_ratio: 2.5,
        executable: true,
      }],
      trade_plan_count: 3,
    },
  }
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(multiPlanOverview))))

  const host = await renderPage()
  await waitForText(host, '另有 2 条未列出')

  expect(host.textContent).toContain('当前只展示最新一条计划')
})

it('补长历史按钮向融合接口提交 2021-01-04 起点，失败时给出提示', async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true })
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input)
    if (url.includes('/api/custom/stock-monitor/overview')) {
      return Promise.resolve(jsonResponse(overview))
    }
    if (url.includes('/api/custom/stock-monitor/backfill')) {
      expect(init?.method).toBe('POST')
      expect(JSON.parse(String(init?.body))).toEqual({ start: '2021-01-04' })
      return Promise.resolve(jsonResponse({ detail: '单次最多补 300 只，避免全市场重拉' }, false, 400))
    }
    return Promise.reject(new Error(`unexpected fetch: ${url}`))
  })
  vi.stubGlobal('fetch', fetchMock)

  const host = await renderPage()
  await waitForText(host, '工作台总览')

  const backfillButton = [...host.querySelectorAll('button')]
    .find((button) => button.textContent?.includes('补长历史'))
  expect(backfillButton).toBeTruthy()

  await act(async () => {
    backfillButton!.dispatchEvent(new MouseEvent('click', { bubbles: true }))
  })
  await waitForText(host, '补历史失败：Error: 单次最多补 300 只，避免全市场重拉')
  expect(fetchMock).toHaveBeenCalledWith(
    '/api/custom/stock-monitor/backfill',
    expect.objectContaining({ method: 'POST', credentials: 'include' }),
  )
})

it('展示选股与研判融合区，并标注模拟输出与研究口径', async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true })
  const signalOverview = {
    ...overview,
    stock_monitor: {
      ...overview.stock_monitor,
      picks: {
        ok: true,
        error: null,
        latest_date: '2026-12-04',
        engine_count: 2,
        batch_count: 2,
        raw_candidate_count: 4,
        candidate_count: 3,
        batches: [{ engine: 'screener', batch_id: 1, trade_date: '2026-12-04', env_state: 'bull', status: 'locked', candidate_cnt: 2, empty_reason: null }],
        candidates: [{
          id: 1,
          symbol: '688102.SH',
          name: '斯瑞新材',
          engine: 'tail',
          engines: ['morning', 'tail'],
          trade_date: '2026-12-04',
          env_state: 'bull',
          quality_score: 87.4,
          advice: '建议建仓',
          horizon: 'swing',
          buy_zone: '19.68-20.07',
          stop_loss: 18.697,
          industry: '铜',
          signal_score: 84.2,
          resonance_star: 5,
          confidence: 0.94,
          rr_ratio: 1.1,
          bt_win_rate: 53.5,
          bt_samples: 157,
        }],
      },
      forecast: {
        ok: true,
        available: true,
        base_date: '2026-12-04',
        target_date: '2026-12-07',
        benchmark_name: '上证指数',
        prob_up: 38.4,
        prob_flat: 15.5,
        prob_down: 46.1,
        expected_return: -0.15,
        return_p10: -1.55,
        return_p90: 1.24,
        confidence: 'low',
        sample_size: 60,
        is_reference_only: true,
        direction_hit: null,
        analysis_summary: '次日震荡观望',
        evidence: ['指数：收盘 3295.39'],
      },
      judgment: {
        ok: true,
        available: true,
        trade_date: '2026-12-04',
        provider: 'gpt',
        pick_target: '关注银行与消费方向',
        pick_logic: '回踩企稳再介入',
        risk_tips: '控制仓位',
        is_reference_only: true,
        is_simulated: true,
      },
      strategy_health: {
        ok: true,
        strategy_count: 2,
        env_rows: 4,
        normal_count: 3,
        invalid_count: 1,
        avg_rolling10_win: 42.5,
        skill: { available: true, enabled_count: 3, state_counts: { 强化: 1, 稳定: 1, 淘汰: 1 }, avg_win_rate_3d: 50 },
        items: [{
          strategy: 'screener',
          env_count: 2,
          avg_win: 45,
          worst_gap: -10.62,
          normal_count: 2,
          invalid_count: 0,
          envs: [{ env_state: 'bull', rolling10_win: 50, gap_vs_all: -0.62, status: 'normal', check_date: '2026-12-04' }],
        }],
      },
    },
  }
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(signalOverview))))

  const host = await renderPage()
  await waitForText(host, '选股与研判')

  expect(host.textContent).toContain('斯瑞新材')
  expect(host.textContent).toContain('688102.SH')
  expect(host.textContent).toContain('早盘选股 / 尾盘选股')
  expect(host.textContent).toContain('87.4')
  expect(host.textContent).toContain('次日震荡观望')
  expect(host.textContent).toContain('目标日尚未复盘')
  expect(host.textContent).toContain('离线模拟')
  expect(host.textContent).toContain('关注银行与消费方向')
  expect(host.textContent).toContain('策略健康度')
  expect(host.textContent).toContain('策略正常 3/4')
  expect(host.textContent).toContain('当前环境 弱势，仅强势策略暂停开新仓，候选先观察')
})

it('展示本地资讯与公告，并保留来源链接与口径提示', async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true })
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(overview))))

  const host = await renderPage()
  await waitForText(host, '本地资讯与公告')

  expect(host.textContent).toContain('1 条快讯')
  expect(host.textContent).toContain('1 条公告')
  expect(host.textContent).toContain('银行板块午后走强')
  expect(host.textContent).toContain('平安银行:关于2026年中期分红的公告')
  expect(host.textContent).toContain('2026-12-04 15:10')
  expect(host.textContent).toContain('不构成投资建议')
  const links = [...host.querySelectorAll<HTMLAnchorElement>('a.fusion-news-title')]
  expect(links.map((link) => link.href)).toEqual(['https://example.com/n1', 'https://example.com/a1'])
  expect(links.every((link) => link.target === '_blank')).toBe(true)
})

it('stock-monitor 不可读时页面不崩，并显示数据源警告', async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true })
  const brokenOverview = {
    ...overview,
    stock_monitor: { ok: false, error: 'stock_monitor.db 缺失' },
  }
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(brokenOverview))))

  const host = await renderPage()
  await waitForText(host, '部分数据源不可读')

  expect(host.textContent).toContain('stock_monitor.db 缺失')
  expect(host.textContent).toContain('账户与风控')
  expect(host.textContent).toContain('页面其余区块仍可查看')
})
