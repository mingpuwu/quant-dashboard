# 数据看板 · 本地量化监控大屏

深色监控大屏风格的本地量化看板：FastAPI 提供本地 JSON 接口，前端为原生 HTML / CSS / JavaScript + ECharts，无构建步骤。行情、情绪、宏观、因子体检、策略回测等数据全部落盘到本地文件，浏览器只请求 JSON，不直接读取 CSV。

## 页面一览

| 页面 | 地址 | 说明 |
|------|------|------|
| 市场 | `/` | 中证1000 日 K、均线、风格资金（ETF 代理） |
| 情绪 | `/sentiment.html` | 市场情绪指标（涨跌停、成交额、两融等） |
| 国家队 | `/national.html` | 国家队 ETF 持仓变化追踪 |
| 全球指数 | `/global.html` | 中证1000 / 沪深300 / 中证500 / 恒生 / 纳指 |
| 泡沫 | `/bubble.html` | A 股 / 美股泡沫指标面板 |
| 利率通胀 | `/macro.html` | 全球宏观利率与通胀指标 |
| 小盘异动 | `/smallcap.html` | 小盘股池异动与候选信号 |
| 因子体检 | `/factor.html` | 候选股七维技术面体检 + AI 总评 |
| 量化回测 | `/backtest.html` | 小市值异动策略多方案回测对比 |
| 策略回测 | `/strategy.html` | 类聚宽 Python 策略编辑器与本地回测 |
| 持仓 | `/portfolio.html` | 多渠道持仓展示（本地 demo 数据，可编辑） |

## 技术栈与目录

- 后端：Python + FastAPI + Uvicorn（数据抓取脚本使用 pandas / numpy / requests）
- 前端：HTML5 + CSS3 + 原生 JavaScript + ECharts（本地打包）
- 数据：本地 CSV / JSON 文件，可选接入本机 Futu OpenD

```text
数据看板/
├─ backend/
│  ├─ app.py                 FastAPI 服务与全部接口
│  ├─ fetch_*.py             各模块数据抓取脚本
│  ├─ backtest_*.py          小市值策略回测脚本
│  ├─ research_*.py          因子 / 择时研究脚本
│  ├─ strategy_engine.py     简化聚宽风格回测引擎
│  ├─ strategy_runner.py     策略代码子进程执行器
│  ├─ requirements.txt
│  └─ data/                  本地 CSV / JSON 数据
├─ frontend/
│  ├─ *.html                 11 个页面
│  ├─ css/dashboard.css      统一深色看板样式
│  └─ js/*.js                页面逻辑、ECharts 图表、移动端适配
├─ README.md
└─ start.bat                 Windows 一键启动
```

## 快速开始

环境要求：Python 3.7+（运行因子体检内核需要 Python 3.10+，见下文）。

```bash
python -m pip install -r backend/requirements.txt
python backend/app.py
```

Windows 也可直接双击 `start.bat`。浏览器访问：

- <http://127.0.0.1:8765/>
- <http://127.0.0.1:8765/strategy.html>

> 不要用 `file://` 直接打开页面，请通过本地服务访问。

### 手机访问

服务监听本机所有网卡（`0.0.0.0`），手机与电脑连接同一个 Wi-Fi 后，用手机浏览器打开启动日志里打印的局域网地址（`http://<本机局域网IP>:8765/`）。

- 首次启动时 Windows 防火墙可能弹窗，请勾选「专用网络」并允许访问；若手机打不开，检查防火墙是否放行了 Python / 8765 端口。
- 页面已适配手机窄屏：顶部导航可横向滑动，卡片与图表自适应宽度，宽表格在卡片内左右滑动查看，因子体检点击行改为就近浮窗展示蜡烛图。
- 手机与电脑访问同一份本地数据，页面上的「同步数据」操作同步到同一后台任务。

## 数据同步

日常使用时，点击任意页面右上角的「同步数据」即可更新全站。以下命令用于单独调试数据源：

```bash
python backend/fetch_csi2000.py      # 指数日 K → backend/data/SH.000852_daily.csv
python backend/fetch_style_flow.py   # 风格 ETF 资金 → backend/data/style_etf_flow_daily.csv
```

指数 K 线自 `2018-01-01` 起可往前补齐，日常只增量更新。风格资金代理：

| 桶 | ETF |
|----|-----|
| 大盘 | `SH.510300` |
| 中盘 | `SH.510500` |
| 小盘 | `SH.512100` |
| 微盘 | `SZ.159902` |
| 科创 | `SH.588000` |

指标：日频落盘 `main_in_flow`（主力）、`in_flow`（全口径）、`mid_in_flow`（中单）、`sml_in_flow`（小单）；页面共用时间窗切换 **近一日 / 近5日 / 近一月(20日) / 近半年(120日)** 合计（亿元）。**非成分股加总。**

服务启动后自动同步一次，之后每小时检查中证1000、风格资金和全球指数，有新数据时再次同步。手动和自动同步使用同一任务，同步期间按钮显示「同步中…」且不可点击，切换页面不影响进度。浏览器通过 `POST /api/sync` 启动或加入任务，通过 `GET /api/sync/status` 查询状态。

同步会更新市场日线、风格资金、情绪、国家队、全球指数、泡沫、利率通胀、小盘异动和因子体检；持仓为本地 demo，同步后会重新读取已保存的数据，未保存的编辑会保留。个别来源失败时，相关模块保留上次数据，其余模块继续更新。点击页面「上次全站同步」时间旁的失败项数可查看原因。OpenD 未启动时，仍会尝试更新其他来源。

> 部分数据源依赖本机运行的 Futu OpenD（默认 `127.0.0.1:11111`）；如仅查看已有本地数据，可以不启动 OpenD。

## 持仓 demo

编辑 `backend/data/portfolio_demo.json` 后刷新持仓页即可，或在页面里改完点「保存持仓」。摘要字段：`total_assets` / `total_return_pct` / `day_pnl` 等；持仓字段：`name` / `code` / `channel` / `qty` / `cost` / `price`。仓库内为演示数据，非真实持仓。

## 因子体检页

页面：<http://127.0.0.1:8765/factor.html>

对「小盘异动」候选池逐只做技术面七维体检，默认会增量拉取候选股最新前复权日 K 并回写本地缓存，**不调 LLM**。计算内核 vendored 自 [daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis)。

七维结论：趋势结构 / 波动收敛 / 趋势强度 / 超买超卖 / 量价配合 / 位置风险 / 波动幅度。
另附趋势打分（0–100）、支撑压力位、K 线形态，以及 BOLL / ATR / VCP / KDJ / ADX / OBV / MFI / ROC / Sharpe 因子快照。

### 准备第三方内核

`vendor/` 不入库，需要单独放置到看板目录的上一级 `vendor/daily_stock_analysis`：

```bash
git clone https://github.com/ZhuLinsen/daily_stock_analysis.git ../vendor/daily_stock_analysis
```

### 解释器要求

DSA 内核依赖 `pydantic v2` 与 `typing.Literal`，**必须 Python 3.10+**，不能用看板默认的 3.7 环境。程序会自动探测本机 Python 3.10+ 解释器，也可以显式指定：

```bash
set FACTOR_PYTHON=C:\path\to\python.exe
```

### 生成数据

```bash
# 用 3.10+ 解释器（在 backend 目录执行）
python fetch_factor_panel.py                # 默认候选池 Top 20（自动增量刷新最新日 K）
python fetch_factor_panel.py --top 5        # 指定数量
python fetch_factor_panel.py --no-refresh   # 仅用本地缓存（离线模式）
```

产物为 `backend/data/factor_panel.json`。全站同步时先更新小盘候选池，再运行因子体检。若小盘异动任务失败，本轮跳过体检并显示失败原因。前置依赖：`smallcap_anomaly_panel.json` 与 `smallcap_kline_cache.json` 已存在（先跑 `fetch_smallcap_anomaly.py`）。

### AI 体检总评

因子体检页右上角的「AI体检」按钮可对当前候选股池生成一份大模型总评（整体总评 / 重点关注 / 主要风险 / 操作节奏），结果在弹窗展示并支持复制。

首次使用点击页头「AI配置」（或弹窗里的「接口配置」）填写 **Base URL / Model / API Key** 并保存，配置写入 `backend/ai_config.json`（已 gitignore，不会入库）；未配置时点「AI体检」也会自动弹出配置框，保存后自动开始生成。也可以直接手动编辑该文件：

```json
{
  "base_url": "https://api.deepseek.com/v1",
  "api_key": "sk-...",
  "model": "deepseek-chat"
}
```

`base_url` 也可换成通义千问、Kimi、OpenAI 等兼容 `/chat/completions` 的地址。页面不会回传完整 API Key，只显示掩码尾部；修改配置后留空 API Key 即保持原值。结果按体检面板版本与模型/接口地址缓存在 `backend/data/factor_ai_review.json`（已 gitignore），面板更新或模型变更后自动失效，也可在弹窗里点「重新生成」强制刷新。

## 量化回测页

页面：<http://127.0.0.1:8765/backtest.html>

汇总本地已生成的小市值异动策略回测结果（接口 `GET /api/backtest`，不参与全站自动同步，重跑下方脚本后刷新页面即可）：

| 模块 | 产物 | 生成脚本 |
|------|------|----------|
| 10 月实测 · 六套规则对比（净值曲线 / 逐笔交易） | `smallcap_backtest_202610.json` | `backtest_smallcap_strategy.py` |
| 逐月滚动样本外（2026-03 ~ 2026-10） | `smallcap_backtest_monthly.json` | `backtest_smallcap_monthly.py` |
| 小盘风格门控 · 绝对温度网格（15 个月） | `smallcap_regime_grid.json` | `backtest_regime_grid.py` |
| 小盘风格门控 · 相对分位（15 个月） | `smallcap_regime_relative.json` | `backtest_regime_relative.py` |
| 跨市场均线择时（买入持有 / MA60 / MA200） | `research_strategy_clean.json` | `research_strategy_clean.py` |

- 中证1000 基准曲线由 `SH.000852_daily.csv` 按模拟窗口收盘价归一化生成，与方案净值同口径（初始 10 万）。
- 回测脚本较耗时（逐月训练 GBDT），不在「同步数据」里自动执行；对应 JSON 缺失时页面会在该模块给出提示。
- 费用与成交假设：佣金 0.025%（最低 5 元）+ 印花税 0.05%（卖出）+ 过户费 0.001% 双边 + 滑点 0.05% 双边；T+1、一字涨停买不到、跌停卖不出。

## 策略回测页（聚宽风格）

页面：<http://127.0.0.1:8765/strategy.html>

在页面里直接编写 Python 策略并在本地行情上回测，参考聚宽的回调与下单接口做了简化（`backend/strategy_engine.py` + `backend/strategy_runner.py`，每次运行起独立子进程、120 秒超时）。

- 页面：左侧代码编辑器（行号、Tab 缩进、Ctrl+Enter 运行，草稿存浏览器 localStorage），右侧 KPI、净值 / 回撤曲线、交易明细 / 期末持仓 / 运行日志；内置「双均线择时」「小盘动量轮动」「小盘反转」「空白模板」四个模板。
- 接口：`POST /api/strategy/run`（代码、起止日期、初始资金、基准）→ 子进程回测并返回结果；`GET /api/strategy/runs` 返回最近 12 次运行与本地数据概况。运行历史存 `backend/data/strategy_runs.json`（本地文件，不参与同步、已加入 .gitignore）。
- 数据范围：本地 `smallcap_kline_cache.json` 的小盘股日线（约 2024-09 起）为可交易股票池；基准可选本地指数 CSV：中证1000 / 沪深300 / 中证500 / 恒生 / 纳指（指数仅作基准，不可直接下单）。
- 回调：`initialize(context)`、`before_trading_start(context)`、`handle_data(context, data)`（每交易日收盘后调用，`data[代码]` 为当日日线）、`after_trading_end(context)`。
- 下单：`order` / `order_value` / `order_target` / `order_target_value` / `order_target_percent`；收盘后下的委托在次日开盘价撮合（滑点 0.05%），因此 `handle_data` 里只能看到当日及以前的数据，不存在未来函数。
- 数据接口：`attribute_history(代码, count, fields=...)`、`get_history(count, '1d', field, security_list)`、`get_price(...)`、`get_all_securities()`、`set_benchmark(指数)`；代码支持 `600399.XSHG`、`SH.600399`、`sh600399` 三种写法，`context.portfolio.positions` 取值时也会自动归一化。
- 交易规则：100 股整数倍、T+1、一字涨跌停不成交、停牌无行情不成交；佣金 0.025%（最低 5 元）+ 卖出印花税 0.05% + 过户费 0.001% 双边 + 滑点 0.05% 双边。未处理分红送转 / 复权、新股退市，涨跌停按 10% 近似。
- 策略代码直接在本机 Python 子进程执行（非沙箱），请只运行自己信任的代码。

## 配置与隐私

以下内容仅保留在本地，已在 `.gitignore` 中排除，不会提交到仓库：

- `backend/ai_config.json`：AI 接口配置（含 API Key）
- `backend/data/factor_ai_review.json`：AI 总评缓存
- `backend/data/strategy_runs.json`：个人策略回测运行历史
- `backend/Kronos/`、`backend/data/factor_research/`：大体积模型权重与研究缓存

## 免责声明

本项目仅用于个人学习、研究与本地数据展示。所有行情、回测与 AI 输出均基于历史数据或模拟假设，不构成任何投资建议。使用本项目产生的任何后果由使用者自行承担。
