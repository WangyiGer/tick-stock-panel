# Tick Stock Panel 架构说明：本地 A 股研究、回测与监控工作台

> 版本 0.3.37 · 更新于 2026-12-12 · 维护 WangyiGer
> 本文与飞书在线版同源；仓库版用于随代码审阅，图在 `docs/` 下。
> 在线版：https://vcnzq5h60hsw.feishu.cn/docx/Yr4DdVkaboOTMYx4HTEcdsjOnGg

> **一句话**：Tick Stock Panel（简称 TSP，版本 0.3.37）是一个跑在本机的 A 股研究工作台。后端用 FastAPI 提供行情、选股、回测、监控等接口，前端用 React 单页应用组织四十多个页面，数据全部落在本地目录，不依赖云服务。

这份文档写给接手项目的人：它回答三个问题——系统由哪些部分组成、一次请求或一次回测怎么走完、要新增一个页面或数据源该动哪里。文中的路径都相对 tick-stock-panel/。

![图 1 TSP 五层架构：从前端到本地存储](./architecture-layers.png)

## 1. 系统边界与运行形态

TSP 的默认形态是「单机自托管」：一个 Python 进程持有全部数据与计算，一个前端进程负责界面，浏览器通过 HTTP 访问。它没有多租户、没有任务队列集群，也不需要外部数据库；代价是同一时刻只适合一台机器、少量用户使用。

| 形态 | 进程与入口 | 说明 |
| --- | --- | --- |
| 开发模式 | FastAPI 127.0.0.1:3018 + Vite 127.0.0.1:3011 | 前端热更新，接口跨端口访问，CORS 放开所有来源 |
| 生产模式 | FastAPI 单端口 | 挂载 frontend/dist；/assets 与版本化路径 /_static/{version}/assets 并存，根级未匹配路径回退 index.html |
| 桌面版 | pywebview 窗口 | 打包后用户数据放在可执行文件旁的 data/（macOS 放 App Support），升级覆盖不丢数据 |
| 容器 | Docker | 要求 DATA_DIR 挂到持久卷；检测到非持久挂载会告警 |

## 2. 技术栈与选型

| 层 | 技术 | 版本 | 承担的工作 |
| --- | --- | --- | --- |
| Web 框架 | FastAPI + Starlette + uvicorn | 0.115 / 0.30+ | 路由、依赖注入、SSE、生命周期钩子 |
| 配置与校验 | pydantic / pydantic-settings | 2.7+ | 环境变量、路径解析、请求模型 |
| 列式计算 | Polars | 1.44，锁定 <1.45 | 行情读取、指标计算、矩阵构建；升级需重跑并发压测 |
| 查询与文件 | DuckDB + PyArrow | 1.0+ / 16+ | Parquet 上的即席查询、跨源拼表 |
| 加速计算 | numba / llvmlite | 0.65.1+ | 回测矩阵内核；macOS Intel 走纯 Python 回退 |
| 边界计算 | pandas | 2.2+ | 只在 BacktestService 边界使用，不进入主数据流 |
| 调度 | APScheduler | 3.10+ | 每日管道、扩展表拉取、财务同步 |
| 数据源 | tickflow SDK、tdxaidata | 0.1.23 / 1.2.2 | 基准行情与通达信原生 TCP 客户端 |
| 前端框架 | React + TypeScript | 18.3 / 5.9 | 页面与组件，全部路由 lazy 加载 |
| 构建 | Vite + pnpm | 5.4 / 9.10 | tsc -b && vite build，产物给 FastAPI 挂载 |
| 样式 | Tailwind CSS | 3.4 | 原子类 + HSL 主题变量（html.dark 一套 token） |
| 路由与请求 | React Router + TanStack Query | 7.18 / 5.104 | 路由分割；查询缓存持久化、5 秒 staleTime、401 统一跳登录 |
| 图表 | ECharts + lightweight-charts | 6.1 / 5.2.1 | 面板块图与 K 线；ECharts 按需注册（core + 实际用到的图表/组件），配合路由 lazy 控制体积 |
| 交互 | dnd-kit、react-grid-layout、framer-motion | 6.3 / 2.2 / 11.5 | 看板拖拽、悬浮球、过渡动画 |
| 桌面与打包 | pywebview、PyInstaller | 可选 extra | Windows / macOS 安装包 |

## 3. 后端分层

后端按「接口薄、服务厚、计算独立」拆开。路由层只做参数解析和响应组装，业务编排集中在 services，策略与回测作为可独立测试的计算内核，存储访问统一收口到 DataStore 与 KlineRepository。

| 目录 | 职责 | 典型内容 |
| --- | --- | --- |
| app/api/ | HTTP 接口层，约 40 个模块 | kline.py、screener.py、backtest.py、pipeline.py、auth.py |
| app/services/ | 业务编排、调度、锁、通知、同步 | quote_service.py、mining_manager.py、daily_health.py、heavy_job_limiter.py |
| app/strategy/ | 策略加载与信号体系 | 扫描 research/、strategies/custom、ai、composite 四类目录；内置 20+ 信号种子 |
| app/backtest/ | 回测与参数搜索 | engine.py、matrix.py、walkforward.py、worker.py、optimizer.py |
| app/data_providers/ | 数据源抽象与能力路由 | provider 注册表、能力探测、自定义源加载器、分钟数据归一化 |
| app/tickflow/ | 行情仓储与适配 | repository.py（DataStore / KlineRepository）、client.py、scheduler.py |
| app/extensions/、app/custom/ | 二次开发扩展 | 后端扩展 registrar（API v1）、融合页扩展、辅助助手、模拟执行 |

### 3.1 启动与请求链路

入口是 app/main.py。进程启动时先抢挖掘进程锁，抢不到就以「降级模式」启动，挖掘入口返回 409，其余功能照常；随后按顺序初始化存储、种子信号、挖掘与守护任务、行情服务、调度器、策略引擎、监控规则引擎，最后加载扩展包。

1. lifespan 获取 MiningProcessLock，记录是否降级；退出时按 lock.acquired 释放，支持强制接管。
2. DataStore 做旧目录迁移并创建子目录；KlineRepository 同步加载标的与指数，指标缓存放到后台线程，算完置 indicators_ready。
3. 种子迁移：缺信号补 20 个默认定义，缺内置策略补文件；加载失败的策略文件归档出扫描目录。
4. 启动 QuoteService、StrategyMonitorService、DepthService、每日管道、扩展表拉取、财务同步与分钟刷新。
5. StrategyEngine 扫描四类策略目录；MonitorRuleEngine 载入监控规则，并把模拟盘绑定的策略注入评估循环。
6. 扩展包冻结快照完成后再启动行情与监控线程，避免首批判定读到未完成的注册表。

请求进入后依次经过三层中间件：CORS（放开来源但关闭 credentials，因为认证走 header 与 cookie 两套通道）、workload 计时（只统计 screener / kline / overview / watchlist / backtest 五组路径）、认证。认证有三种状态：未设密码且来自本机或内网则放行；未设密码且来自公网返回 403；已设密码则校验会话 cookie，无效返回 401。异常统一映射：任务繁忙 503、能力缺失 403、数据完整性问题 409、数据源请求失败 502。

![图 2 一次启动的顺序与一次请求的链路](./architecture-lifecycle.png)

### 3.2 数据层与口径

DataStore 是唯一存储入口，数据目录按资产类型分区，全部是 Parquet 文件，没有中心数据库。指标不是每次查询现算，而是发布一份「生成版本」：计算写入 .staging，完成后切换发布标记，读方永远只看到完整版本；进程重启会回收上次中断留下的 publishing 标记。

- 行情分区：kline_daily、kline_daily_enriched、kline_index_daily、kline_etf_daily、kline_minute、kline_etf_minute。
- 辅助数据：adj_factor、financials、instruments（个股 / 指数 / ETF / 扩展）、regime_history、pools、strategies、backtest_results、job_store、user_data、logs。
- 口径约定：源数据已是前复权，adj_factor 数据集对融合源显式返回空，避免二次复权；成交量按 TSP 契约统一为「手」；价格不插值、不重采样、不生成演示行。
- 查询侧：Polars 做列式计算，DuckDB 承担 Parquet 上的即席 SQL；pandas 只出现在回测服务边界，防止两种 DataFrame 语义混用。

### 3.3 计算与任务控制

回测、挖掘、守护复验都吃全市场矩阵，必须限制并发，否则一台机器会被自己压死。系统用三层闸门：shared_heavy_job_limiter 提供独占槽位，同一时刻只允许一个重任务；挖掘另有进程锁与 run store，支持中断恢复；watchdog 监测 Polars 闸与写锁，僵死时退出交给 supervisor 拉起。

回测内核把「策略信号 → 持仓矩阵 → 收益统计」拆成独立模块，matrix.py 负责把信号铺成日期 × 标的的矩阵，numba 内核做逐日撮合与费用扣减；walkforward.py 按训练段选参、测试段只跑一次，输出每折收益、基准与选中参数。参数搜索与稳健优化各自独立，避免把「样本内最优」当成结论。

## 4. 前端架构

前端是单页应用，入口 frontend/src/main.tsx：建立 QueryClient、注册全局 401 跳转、初始化扩展、挂载路由。所有页面走 lazy()，Layout、登录、引导页同步加载，其余按需拉取，避免首屏把 ECharts、lightweight-charts、framer-motion 一起打进包。ECharts 统一在 frontend/src/lib/echarts.ts 按需注册，新增图表类型必须同步登记（有回归测试护栏）。前端质量门禁是 `pnpm lint`（ESLint 10 + typescript-eslint 8；保留 react-hooks/rules-of-hooks 与 exhaustive-deps，存量 any 和 React Compiler 实验规则先以基线关闭）、`tsc -b` 和 vitest 全量。

| 模块 | 位置 | 作用 |
| --- | --- | --- |
| 路由 | src/router.tsx | 核心路由表 + 扩展路由合并；旧链接重定向（/mining → /factors?tab=mining） |
| 外壳 | src/components/Layout.tsx | 侧栏、导航、主题、页面缩放、助手悬浮球 |
| 业务页面 | src/pages/ | 看板、自选、选股、回测、因子、数据、环境、设置等 |
| 扩展页面 | src/custom/* | 每个目录一个 extension.tsx，声明路由与导航；示例：fusion（工作台总览） |
| 跨页能力 | src/extensions/ | 扩展注册、运行时桥、错误边界、页面 SDK |
| 数据层 | src/lib/ | api.ts 统一请求与 401 静默、queryKeys.ts、查询持久化、刷新策略 |

主题只有一套深色 token（--base、--surface、--elevated、--border、三级前景色，加涨红跌绿与警示色），组件全部用 HSL 变量取色；字体用 @fontsource 自托管，内网与离线环境不会因为外链字体阻塞首屏。

## 5. 融合页链路（stock-monitor.fusion）

融合页是本仓库里唯一一条「读取另一个项目数据库」的链路，也是最能说明扩展机制的例子。它由三段组成：数据源插件、后端扩展、前端扩展页面。

第一段是 backend/app/plugins/stock_monitor/provider.py：把 stock-monitor 的 SQLite 当作 TSP 的数据源，提供 daily、adj_factor、realtime 三个数据集，直接读 research_long.db 与 real_market.db，只读打开、不复制不改写。第二段是 backend/app/custom/stock_monitor_fusion.py，通过 setup(registrar) 注册 /api/custom/stock-monitor 下的接口，核心是 GET /overview：把权益、持仓、交易计划、风险预警、选股候选（picks）、市场研判（forecast）、模型研判（judgment）、策略健康度（strategy_health）、市场环境、点池回测、数据体检汇总成一份 JSON；选股只取每个引擎最新交易日批次并按标的去重，模型研判与市场研判显式标注参考/离线模拟口径，缺失信号表时对应子块降级而不拖垮账户主数据。第三段是前端 src/custom/fusion/：extension.tsx 声明 /fusion 路由，主导航将「工作台总览」置顶，Page.tsx 负责把 overview 映射成界面；本地资讯与公告面板读取 real_market.db 缓存的 market_news / market_announcement 最新条目并保留原文链接。桌面版 backend/app/desktop.py 在冻结模式下统一工作目录与 `STOCK_MONITOR_DIR`，随主程序拉起智能监控服务并默认打开 `/fusion`，关闭窗口时回收子进程。

![图 3 融合页：只读 SQLite，经插件、扩展路由到扩展页面](./architecture-fusion.png)

页面按「研究驾驶舱」组织：顶部是身份与数据日，下面是四个 KPI、今日开新仓的决策条、账户与市场环境双栏、策略与回测结论区、选股与研判区（次日市场研判概率条、模型研判、去重候选表、策略健康度条）、交易计划卡、数据底座。每一块都标自己的数据来源与数据日；风险预警改成 1/2/3 编号卡并注明「另有 N 条未列出」；交易计划只展示最新一条，多于一条时同样提示剩余数量；点池三张卡用左侧色条区分口径，数字等权不排名；walk-forward 折行按正负着色并注明「按时间顺序，不排名」。演示台账一律标「演示台账 · 非实盘」。账户面板同时展示 `open_positions` 明细（数量、成本、现价、市值、浮盈、收益率、止损、止盈、开仓日），并在持仓头部汇总总浮盈；空仓时显示源库 `positions_note`，演示账户会明确写着“不是真实持仓”。现价、市值与浮盈来自 real_market 最新日线，兼容 `sh600519` 与 `600519.SH` 两种代码口径。现金占比与持仓市值按「现金 / 总权益」计算，持仓市值标注为按权益减现金推算；真实台账出现现金与权益不一致时，后端 `cash_note` 会进入页面警示，避免把待校准权益当成真实账户。

这条链路有独立回归：后端 tests/test_custom_stock_monitor_fusion.py 用临时 SQLite 覆盖两个真实库的汇总、演示账户口径、风险升级、选股去重/研判/策略健康度聚合、信号表缺失降级和缺库降级；前端 frontend/src/custom/fusion/Page.test.tsx 覆盖首屏加载、成功渲染、接口失败、同步失败恢复、持仓与现金占比、真实现金口径警告、多计划提示、选股与研判区标注，以及单个数据源不可读时的降级。任一源 `ok=false` 时页面顶部显示「部分数据源不可读」，其余区块继续展示但明确标注不能视为完整快照。裸股票代码统一补交易所后缀（600519 → 600519.SH），避免交易计划名称匹配不到 real_market 的标的。

![融合页桌面整页（1440×2636，真实渲染，非设计稿）](./fusion-desk-v2.png)

## 6. 质量、运维与扩展

启动过程用 startup_diagnostics 给每个阶段计时，慢在哪一步直接写日志；后端日志滚动到 data/logs/backend.log，桌面版另写 desktop.log。健康检查走 /health 与 /api/health，不经过认证。数据侧有完整性自检、停机缺口修复、每日健康校验；升级侧有 upgrade_guard 备份用户改过的程序文件，config_backup 导出配置。CI 守四道门：后端 pytest 全量、前端 ESLint 静态检查、前端 vitest 全量、构建产物体积预算（最大 chunk / 首屏入口 / JS 总量）。前端生产依赖另做安全审计：`pnpm audit --prod --registry=https://registry.npmjs.org` 当前无已知漏洞；ECharts 升到 6.1.0 修复图表 XSS，React Router 升到 7.18.7 修复 ReDoS 与开放重定向。

### 6.1 三个常用扩展点

- 加数据源：在 app/data_providers/ 实现 provider，注册能力（日线 / 分钟 / 财务等），再在 custom 目录放配置；能力探测会把新源的路由落点打进启动日志。
- 加策略：把策略文件放进 strategies/custom（或 ai、composite），引擎重启扫描即可；信号用 DSL 或 Python 表达式定义，缺依赖会单独隔离，不影响其他策略。
- 加页面：前端在 src/custom/ 新建目录，写 extension.tsx 声明路由与导航；需要后端接口时，在 app/custom/ 写 setup(registrar) 注册路由，版本号用 BACKEND_EXTENSION_API_VERSION，不要覆盖核心路径。

## 7. 关键设计取舍

这些选择不是「最优解」，而是在「单机、可离线、一个人维护」约束下的解。看清放弃了什么，比记住用了什么更重要。

| 决策 | 实际选择 | 没选的方案 | 代价与边界 |
| --- | --- | --- | --- |
| 进程模型 | 单 FastAPI 进程 + 本地文件 | 微服务、消息队列、独立计算集群 | 没有水平扩展；重任务只能在单机排队。换机器要整目录迁移，不能只迁数据库。 |
| 存储 | Parquet 分区 + DataStore 生成版本 | SQLite / PostgreSQL 单库 | 没有事务与多写者；靠 staging、发布标记和单写者约定保证读一致。好处是全量可备份、可直接用 DuckDB 查。 |
| 计算引擎 | Polars 为主，pandas 只在回测边界 | 全 pandas，或全 DuckDB SQL | 两套 DataFrame 语义增加心智负担；Polars 锁 1.44，升级要重跑并发压测。换来的是全市场矩阵的内存与速度。 |
| 扩展方式 | 后端 registrar + 前端构建期扩展表 | 直接 fork 核心，或运行期动态插件 | 扩展不能覆盖核心路径，前端加页面要重新构建；换来核心可升级、二开代码可独立维护。 |
| 并发控制 | 全局 heavy 单槽 + 挖掘子进程锁 | 无限制并发，或外部任务队列 | 重任务排队，忙时直接 503 并给 Retry-After；换来一台机器不会被回测和挖掘同时压垮。 |
| 认证 | Cookie 会话 + Bearer Token 双通道 | 只做浏览器会话，或只做 Token | CORS 不能开 credentials，要同时维护两套判定；换来浏览器与脚本、自动化调用各自顺手。 |
| 调度 | 进程内 APScheduler + run store 恢复 | 外部 cron、独立调度服务 | 重启会丢内存中的待执行任务，靠 run store 与启动恢复兜底；换来零外部依赖。 |

如果未来要走出单机，最先该动的是存储与任务层：把 DataStore 换成对象存储、把 heavy 槽换成真正的队列，接口层与计算内核可以不动。这是当前分层留下的余地。

## 8. 接手后的阅读顺序

第一次读这个仓库，不要从页面开始。按下面七步走一遍，半天能建立起「启动—请求—数据—计算—界面—扩展」的完整心智模型。

1. **app/main.py**：先看 lifespan 的初始化顺序与三层中间件，知道进程起来时发生了什么、请求被谁拦住。
2. **app/config.py**：看清 data_dir 的三种解析（打包、Docker、桌面），本地数据到底落在哪。
3. **app/api/kline.py、screener.py**：挑两个薄路由，确认「路由只解析参数、不写业务」这条边界。
4. **app/tickflow/repository.py**：读 DataStore 的目录约定与 KlineRepository 的缓存、enriched 发布逻辑。
5. **app/backtest/matrix.py、engine.py**：理解信号如何铺成矩阵、numba 内核如何逐日撮合。
6. **frontend/src/main.tsx、router.tsx**：看 QueryClient、扩展初始化与核心路由表如何拼起来。
7. **frontend/src/custom/fusion/ 与 app/custom/stock_monitor_fusion.py**：沿着一个真实扩展，把插件、路由、页面三段串起来。

## 9. 已知限制

- 单机定位。没有多用户权限模型，认证只有「一个访问密码 + API Token」，适合个人或小团队内网使用。
- stock-monitor 的账户数据是演示台账（权益 60 万、快照 2026-12-04），不是实盘；融合页只做联调展示，接真实台账需要另接账户与持仓库。
- Polars 锁在 1.44 以下，升级要重跑并发压测；numba 在 macOS Intel 上退化为纯 Python，速度会明显下降。
- 融合页依赖的 E: 盘是一块老 5400 转机械盘，随机读写会拖慢首屏与截图，建议把项目迁到 SSD。
- 前端扩展页面在构建期合并，新增页面需要重新 vite build；运行期只能加载已打包的扩展。

## 10. 附录：API 模块地图

路由文件按业务域归类，共 40 个模块（routes.py 只做聚合）。具体端点、参数与响应以 `/docs` 或 `/api/openapi.json` 为准；Token 通道只应依赖 `tier=a` 暴露的契约。

| 业务域 | 模块 | 负责什么 |
| --- | --- | --- |
| 行情与标的 | kline、intraday、indices、rps、sector_rotation、watchlist | 日线与分钟 K、指数、RPS、板块轮动、自选列表 |
| 研究选股 | screener、factors、definitions、analysis、stock_analysis、market_recap、regime、abnormal | 条件选股、因子、信号定义、大盘与个股分析、市场环境、异动 |
| 策略与回测 | backtest、strategy、strategy_pool、signals、lab、mining、guardian | 回测、策略库、信号、参数实验、挖掘与守护复验 |
| 交易与监控 | paper、lots、position_policies、monitor_rules、alerts | 模拟盘、批次、仓位规则、监控规则、预警 |
| 数据与集成 | data、ext_data、ext_pages、financials、import_center、task_registry、events | 数据管理、扩展数据与页面、财务、导入、任务登记、SSE 事件 |
| 系统与治理 | auth、settings、upgrade_guard、config_backup、pages_admin、overview、pipeline | 登录、设置、升级保护、配置备份、页面管理、总览、日管道 |
| 聚合 | routes | 汇总子路由；扩展路由必须最后挂载 |