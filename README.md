# 数据看板 · 本地量化监控大屏

<div align="center">
  <div>
    <img alt="Python 3.7+" src="https://img.shields.io/badge/Python-3.7%2B-blue?style=flat-square&logo=python&logoColor=white" />
    <img alt="Backend: FastAPI" src="https://img.shields.io/badge/Backend-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" />
    <img alt="Frontend: ECharts" src="https://img.shields.io/badge/Frontend-ECharts-E43961?style=flat-square" />
    <img alt="Local first" src="https://img.shields.io/badge/Local-First-brightgreen?style=flat-square" />
  </div>
  <div>
    <a href="https://github.com/mingpuwu/quant-dashboard">
      <img alt="GitHub stars" src="https://img.shields.io/github/stars/mingpuwu/quant-dashboard?style=flat-square" />
    </a>
    <a href="https://github.com/mingpuwu/quant-dashboard">
      <img alt="GitHub forks" src="https://img.shields.io/github/forks/mingpuwu/quant-dashboard?style=flat-square" />
    </a>
  </div>
  <br>
  <div>
    <img src="docs/logo.svg" width="520" alt="Quant Dashboard" />
  </div>
  <br>
  <div>
    <b>简体中文</b> · <a href="README.en.md">English</a> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.ar.md">العربية</a> · <a href="README.hi.md">हिन्दी</a> · <a href="README.it.md">Italiano</a>
  </div>
</div>

**一个运行在自己电脑上的股票数据看板**：打开浏览器，就能看到行情、市场情绪、国家队持仓、宏观数据、小盘异动、因子体检、策略回测等内容，还可以在网页里直接写 Python 策略做回测。

所有数据都保存在本地文件里，不需要注册账号，也不依赖云服务。

> 本项目仅用于个人学习、研究，不构成任何投资建议。

## 目录

- [界面预览](#界面预览)
- [它能做什么](#它能做什么)
- [页面一览](#页面一览)
- [怎么跑起来](#怎么跑起来)
- [数据从哪里来](#数据从哪里来)
- [因子体检](#因子体检)
- [量化回测](#量化回测)
- [策略回测（类聚宽）](#策略回测类聚宽)
- [持仓 demo](#持仓-demo)
- [常见问题](#常见问题)
- [目录结构](#目录结构)
- [技术栈](#技术栈)
- [隐私说明](#隐私说明)
- [免责声明](#免责声明)

## 界面预览

下面截图中的行情和回测结果仅作示例，实际数据以你本地同步结果为准。

### 市场概览

中证1000 走势、沪深300 / 中证500 对比，以及各类风格 ETF 的资金流向。

![市场概览](docs/screenshots/01-home.png)

### 小盘异动

筛选小市值股票，展示模型预测的异动候选股和明细。

![小盘异动](docs/screenshots/02-smallcap.png)

### 因子体检

对候选股票逐只做技术面检查（趋势、波动、超买超卖、量价等），还能用 AI 生成一段总评。

![因子体检](docs/screenshots/03-factor.png)

### 量化回测

查看小市值策略在不同规则、不同月份下的回测结果和净值曲线。

![量化回测](docs/screenshots/04-backtest.png)

### 策略回测（类聚宽）

在网页左边写 Python 策略，点一下运行，右边就能看到收益指标、净值曲线、回撤、成交明细和日志。

![策略回测](docs/screenshots/05-strategy.png)

### 手机访问

页面也适配了手机窄屏，同一个 Wi-Fi 下用手机浏览器就能打开。

<img src="docs/screenshots/06-mobile.png" width="280" alt="手机端界面" />

## 它能做什么

- **看行情**：中证1000 日 K 线，叠加沪深300、中证500，以及风格 ETF 的资金流向。
- **看市场冷热**：情绪指标、国家队 ETF 持仓变化、A 股 / 美股泡沫指标、全球利率通胀。
- **找小盘机会**：小市值异动股票池和候选股明细。
- **做体检**：对候选股做技术面七维扫描，支持接入大模型生成 AI 总评。
- **看回测**：汇总小市值异动策略的多种回测方案结果。
- **写策略回测**：在网页里写 Python 策略，用本地行情做回测。
- **记持仓**：本地 demo 持仓表，可手动编辑保存。

## 页面一览

| 页面 | 地址 | 主要看什么 |
|------|------|------------|
| 市场 | `/` | 中证1000 日 K、均线、风格资金（ETF 代理） |
| 情绪 | `/sentiment.html` | 涨跌停、成交额、两融等市场情绪指标 |
| 国家队 | `/national.html` | 国家队 ETF 持仓变化 |
| 全球指数 | `/global.html` | 中证1000 / 沪深300 / 中证500 / 恒生 / 纳指 |
| 泡沫 | `/bubble.html` | A 股 / 美股泡沫指标 |
| 利率通胀 | `/macro.html` | 全球宏观利率与通胀指标 |
| 小盘异动 | `/smallcap.html` | 小盘股池异动与候选信号 |
| 因子体检 | `/factor.html` | 候选股技术面七维体检 + AI 总评 |
| 量化回测 | `/backtest.html` | 小市值异动策略多方案回测对比 |
| 策略回测 | `/strategy.html` | 类聚宽 Python 策略编辑器与本地回测 |
| 持仓 | `/portfolio.html` | 多渠道持仓展示（本地 demo 数据，可编辑） |

## 怎么跑起来

环境要求：电脑上有 Python 3.7 或更高版本（跑「因子体检」需要 Python 3.10+，下面会说明）。

1. 安装依赖：

```bash
python -m pip install -r backend/requirements.txt
```

2. 启动服务：

```bash
python backend/app.py
```

Windows 也可以直接双击 `start.bat`。

3. 打开浏览器访问：

- 首页：<http://127.0.0.1:8765/>
- 策略回测：<http://127.0.0.1:8765/strategy.html>

> 不要直接双击 HTML 文件用 `file://` 打开，要通过上面的本地服务访问。

### 用手机打开

服务启动后会监听本机所有网卡（`0.0.0.0`）。手机和电脑连同一个 Wi-Fi，然后用手机浏览器打开启动日志里提示的局域网地址（类似 `http://<电脑局域网IP>:8765/`）。

- 第一次启动时 Windows 防火墙可能会弹窗，勾选「专用网络」并允许访问。
- 如果手机打不开，检查电脑防火墙是否放行了 Python 或 8765 端口。
- 页面已经适配手机窄屏：顶部导航可以左右滑动，图表会自动缩放，宽表格可以左右滑动查看。

## 数据从哪里来

页面右上角有一个「同步数据」按钮，点一下就会更新整个看板的数据。

同步会更新：市场日线、风格资金、情绪、国家队、全球指数、泡沫、利率通胀、小盘异动和因子体检。个别数据源失败时，不影响其他模块，页面会保留上次的数据。

服务启动后会自动同步一次，之后每小时检查是否有新数据。同步时按钮会显示「同步中…」，切换页面不会中断同步。

> 部分数据需要本机运行 Futu OpenD（默认地址 `127.0.0.1:11111`）。没有启动 OpenD 时，依赖它的模块会提示失败，其他数据仍可正常更新和查看。

也可以单独运行脚本更新某个模块，例如：

```bash
python backend/fetch_csi2000.py      # 指数日 K → backend/data/SH.000852_daily.csv
python backend/fetch_style_flow.py   # 风格 ETF 资金 → backend/data/style_etf_flow_daily.csv
```

风格资金用 5 只 ETF 作为不同市值风格的代理：

| 风格 | ETF |
|------|-----|
| 大盘 | `SH.510300` |
| 中盘 | `SH.510500` |
| 小盘 | `SH.512100` |
| 微盘 | `SZ.159902` |
| 科创 | `SH.588000` |

页面支持切换 **近一日 / 近5日 / 近一月(20日) / 近半年(120日)** 查看资金合计（单位：亿元），注意这些不是成分股加总数据。

## 因子体检

页面：<http://127.0.0.1:8765/factor.html>

对「小盘异动」候选股票逐只做技术面体检，默认会自动拉取最新的前复权日 K 数据，**不调用大模型**。计算内核来自开源项目 [daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis)。

体检包括七个方面：趋势结构、波动收敛、趋势强度、超买超卖、量价配合、位置风险、波动幅度。另外还会给出趋势打分（0–100）、支撑压力位、K 线形态，以及 BOLL / ATR / VCP / KDJ / ADX / OBV / MFI / ROC / Sharpe 等指标。

### 准备第三方内核

第三方内核 `vendor/` 不放进本仓库，需要单独下载到看板目录的上一级 `vendor/daily_stock_analysis`：

```bash
git clone https://github.com/ZhuLinsen/daily_stock_analysis.git ../vendor/daily_stock_analysis
```

### 为什么需要 Python 3.10+

因子体检用到的内核需要 `pydantic v2`，所以**必须用 Python 3.10 或更高版本**运行，不能用看板默认的 Python 3.7。程序会自动寻找本机可用的 3.10+ 解释器，也可以手动指定：

```bash
set FACTOR_PYTHON=C:\path\to\python.exe
```

### 生成体检数据

```bash
# 在 backend 目录下，用 Python 3.10+ 执行
python fetch_factor_panel.py                # 默认取候选池前 20 只（会自动刷新最新日 K）
python fetch_factor_panel.py --top 5        # 只体检前 5 只
python fetch_factor_panel.py --no-refresh   # 只用本地缓存，不联网
```

结果保存在 `backend/data/factor_panel.json`。运行前需要先有 `smallcap_anomaly_panel.json` 和 `smallcap_kline_cache.json`（运行 `fetch_smallcap_anomaly.py` 会生成）。

### AI 体检总评

因子体检页右上角有「AI体检」按钮，可以让大模型对当前候选股池生成一段总评（整体总评 / 重点关注 / 主要风险 / 操作节奏），结果在弹窗里展示，也可以复制。

第一次使用时，点击页头「AI配置」或弹窗里的「接口配置」，填写 **Base URL / Model / API Key** 并保存。配置会保存在 `backend/ai_config.json`（已加入 `.gitignore`，不会上传到 GitHub）。也可以手动创建这个文件：

```json
{
  "base_url": "https://api.deepseek.com/v1",
  "api_key": "sk-...",
  "model": "deepseek-chat"
}
```

`base_url` 支持任何兼容 `/chat/completions` 的接口，例如通义千问、Kimi、OpenAI 等。页面不会显示完整 API Key，只显示最后几位；修改配置时 API Key 留空表示保持原来的不变。AI 总评会缓存在 `backend/data/factor_ai_review.json`（同样不会上传到 GitHub）。

## 量化回测

页面：<http://127.0.0.1:8765/backtest.html>

这个页面汇总本地已经生成的小市值异动策略回测结果（接口 `GET /api/backtest`，不参与自动同步；重跑脚本后刷新页面即可看到）。

| 模块 | 数据文件 | 生成脚本 |
|------|----------|----------|
| 10 月实测 · 六套规则对比（净值曲线 / 逐笔交易） | `smallcap_backtest_202610.json` | `backtest_smallcap_strategy.py` |
| 逐月滚动样本外（2026-03 ~ 2026-10） | `smallcap_backtest_monthly.json` | `backtest_smallcap_monthly.py` |
| 小盘风格门控 · 绝对温度网格（15 个月） | `smallcap_regime_grid.json` | `backtest_regime_grid.py` |
| 小盘风格门控 · 相对分位（15 个月） | `smallcap_regime_relative.json` | `backtest_regime_relative.py` |
| 跨市场均线择时（买入持有 / MA60 / MA200） | `research_strategy_clean.json` | `research_strategy_clean.py` |

- 中证1000 基准曲线用 `SH.000852_daily.csv` 生成，和策略净值采用同样的口径（初始 10 万元）。
- 回测脚本比较耗时（需要逐月训练模型），不会在「同步数据」时自动运行；如果对应 JSON 文件不存在，页面会给出提示。
- 费用和成交假设：佣金 0.025%（最低 5 元）、卖出印花税 0.05%、过户费 0.001% 双边、滑点 0.05% 双边；遵守 T+1，一字涨停买不到、跌停卖不出。

## 策略回测（类聚宽）

页面：<http://127.0.0.1:8765/strategy.html>

可以直接在网页里写 Python 策略，用本地行情数据做回测。回调函数和下单接口参考了聚宽的使用习惯，并做了一些简化。后端由 `backend/strategy_engine.py` 和 `backend/strategy_runner.py` 实现，每次运行会单独启动一个子进程，超时时间为 120 秒。

- **页面布局**：左边是代码编辑器（带行号、Tab 缩进，按 Ctrl+Enter 运行，草稿保存在浏览器本地），右边是收益指标、净值 / 回撤曲线、交易明细 / 期末持仓 / 运行日志。内置「双均线择时」「小盘动量轮动」「小盘反转」「空白模板」四个模板。
- **接口**：`POST /api/strategy/run` 提交代码、起止日期、初始资金和基准并返回回测结果；`GET /api/strategy/runs` 返回最近 12 次运行记录和本地数据概况。运行历史保存在 `backend/data/strategy_runs.json`（本地文件，已加入 `.gitignore`）。
- **数据范围**：用本地 `smallcap_kline_cache.json` 中的小盘股日线（大约从 2024-09 开始）作为可交易股票池；基准可选本地指数文件：中证1000 / 沪深300 / 中证500 / 恒生 / 纳指（指数只作为基准，不能直接买卖）。
- **回调函数**：`initialize(context)`、`before_trading_start(context)`、`handle_data(context, data)`（每个交易日收盘后调用，`data[代码]` 是当日日线）、`after_trading_end(context)`。
- **下单函数**：`order`、`order_value`、`order_target`、`order_target_value`、`order_target_percent`。收盘后提交的委托会在下一个交易日开盘价成交（含 0.05% 滑点），所以 `handle_data` 里只能看到当天及以前的数据，不会用到未来数据。
- **数据接口**：`attribute_history(代码, count, fields=...)`、`get_history(count, '1d', field, security_list)`、`get_price(...)`、`get_all_securities()`、`set_benchmark(指数)`。股票代码支持 `600399.XSHG`、`SH.600399`、`sh600399` 三种写法。
- **交易规则**：100 股整数倍、T+1、一字涨跌停不成交、停牌没有行情不成交；佣金 0.025%（最低 5 元）、卖出印花税 0.05%、过户费 0.001% 双边、滑点 0.05% 双边。暂未处理分红送转 / 复权、新股退市，涨跌停按 10% 近似。
- **安全提醒**：策略代码会直接在本机 Python 子进程里执行，不是沙箱环境，请只运行自己信任的代码。

## 持仓 demo

持仓页的数据来自 `backend/data/portfolio_demo.json`，里面是演示数据，不是真实持仓。可以直接编辑这个文件后刷新页面，也可以在页面里修改后点「保存持仓」。

主要字段：摘要 `total_assets` / `total_return_pct` / `day_pnl` 等；每条持仓 `name` / `code` / `channel` / `qty` / `cost` / `price`。

## 常见问题

**Q：为什么页面上显示「同步失败」或部分数据没有更新？**
A：常见原因是本机没有启动 Futu OpenD，导致依赖它的数据源失败。其他数据源会继续更新，页面也会保留上次的数据；启动 OpenD 后再点一次「同步数据」即可。

**Q：为什么因子体检提示需要 Python 3.10+？**
A：因子体检用到的第三方内核依赖较新的 Python 特性。看板本身用 Python 3.7 也能跑，但因子体检需要额外指定一个 3.10+ 的解释器（设置环境变量 `FACTOR_PYTHON`）。

**Q：我的 API Key 和回测记录会被上传吗？**
A：不会。`backend/ai_config.json`、`backend/data/factor_ai_review.json`、`backend/data/strategy_runs.json` 都已加入 `.gitignore`，不会提交到仓库。

**Q：为什么仓库里没有 `vendor/`、`Kronos/` 这些目录？**
A：它们体积较大或属于第三方代码，需要按上文说明自行下载或生成，避免仓库变得很大。

**Q：可以直接双击 HTML 打开吗？**
A：不行。页面需要访问本地接口，请先启动 `python backend/app.py`，然后通过 `http://127.0.0.1:8765/` 访问。

## 目录结构

```text
数据看板/
├─ backend/
│  ├─ app.py                 FastAPI 服务与接口
│  ├─ fetch_*.py             各模块数据抓取脚本
│  ├─ backtest_*.py          小市值策略回测脚本
│  ├─ research_*.py          因子 / 择时研究脚本
│  ├─ strategy_engine.py     简化聚宽风格回测引擎
│  ├─ strategy_runner.py     策略子进程执行器
│  ├─ requirements.txt
│  └─ data/                  本地 CSV / JSON 数据
├─ frontend/
│  ├─ *.html                 11 个页面
│  ├─ css/dashboard.css      统一看板样式
│  └─ js/*.js                页面逻辑、ECharts 图表、移动端适配
├─ docs/screenshots/         README 界面截图
├─ README.md / README.*.md   多语言说明文档
└─ start.bat                 Windows 一键启动
```

## 技术栈

- 后端：Python + FastAPI + Uvicorn；数据脚本使用 pandas / numpy / requests
- 前端：HTML5 + CSS3 + 原生 JavaScript + ECharts（本地打包，无需构建）
- 数据：本地 CSV / JSON 文件；部分数据源可选接入本机 Futu OpenD

## 隐私说明

以下内容只保留在本地，已在 `.gitignore` 中排除，不会上传到仓库：

- `backend/ai_config.json`：AI 接口配置（含 API Key）
- `backend/data/factor_ai_review.json`：AI 总评缓存
- `backend/data/strategy_runs.json`：个人策略回测运行历史
- `backend/Kronos/`、`backend/data/factor_research/`：大体积模型权重和研究缓存

## 免责声明

本项目仅用于个人学习、研究与本地数据展示。所有行情、回测和 AI 输出都基于历史数据或模拟假设，不构成任何投资建议。使用本项目产生的任何后果由使用者自行承担。
