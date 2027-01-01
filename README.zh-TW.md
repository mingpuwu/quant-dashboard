# 數據看板 · 本地量化監控大屏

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
    <a href="README.md">简体中文</a> · <a href="README.en.md">English</a> · <b>繁體中文</b> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.ar.md">العربية</a> · <a href="README.hi.md">हिन्दी</a> · <a href="README.it.md">Italiano</a>
  </div>
</div>

一個運行在自己電腦上的股票數據看板。打開瀏覽器就能查看行情、市場情緒、國家隊持倉、宏觀數據、小盤異動、因子體檢、策略回測等內容，還可以在網頁裡直接編寫 Python 策略進行回測。

所有數據都保存在本地檔案中，不需要註冊帳號，也不依賴雲端服務。

> 本專案僅供個人學習與研究，不構成任何投資建議。

## 目錄

- [介面預覽](#介面預覽)
- [主要功能](#主要功能)
- [頁面一覽](#頁面一覽)
- [快速開始](#快速開始)
- [數據同步](#數據同步)
- [因子體檢](#因子體檢)
- [量化回測](#量化回測)
- [策略回測（類聚寬）](#策略回測類聚寬)
- [持倉 demo](#持倉-demo)
- [常見問題](#常見問題)
- [技術棧與隱私](#技術棧與隱私)
- [免責聲明](#免責聲明)

## 介面預覽

截圖中的行情與回測結果僅作示例，實際數據以本地同步結果為準。

### 市場概覽
中證1000 走勢、滬深300 / 中證500 對比，以及風格 ETF 資金流向。

![市場概覽](docs/screenshots/01-home.png)

### 小盤異動
篩選小市值股票，展示模型預測的異動候選股與明細。

![小盤異動](docs/screenshots/02-smallcap.png)

### 因子體檢
對候選股票逐隻做技術面檢查，並可用 AI 生成總評。

![因子體檢](docs/screenshots/03-factor.png)

### 量化回測
查看小市值策略在不同規則、不同月份下的回測結果與淨值曲線。

![量化回測](docs/screenshots/04-backtest.png)

### 策略回測（類聚寬）
在網頁左側編寫 Python 策略，執行後右側顯示收益指標、淨值曲線、回撤、成交明細與日誌。

![策略回測](docs/screenshots/05-strategy.png)

### 手機存取
頁面已適配手機窄屏，同一 Wi-Fi 下可用手機瀏覽器開啟。

<img src="docs/screenshots/06-mobile.png" width="280" alt="手機端介面" />

## 主要功能

- 查看中證1000 日 K、滬深300 / 中證500 及風格 ETF 資金流向
- 查看市場情緒、國家隊 ETF 持倉、A 股 / 美股泡沫指標、全球利率與通膨
- 小市值異動股票池與候選股明細
- 候選股技術面七維體檢，可選接入大模型生成 AI 總評
- 查看小市值異動策略的多方案回測結果
- 在網頁中編寫 Python 策略並用本地行情回測
- 本地 demo 持倉表，可手動編輯保存

## 頁面一覽

| 頁面 | 網址 | 主要內容 |
|------|------|----------|
| 市場 | `/` | 中證1000 日 K、均線、風格資金（ETF 代理） |
| 情緒 | `/sentiment.html` | 漲跌停、成交額、兩融等市場情緒指標 |
| 國家隊 | `/national.html` | 國家隊 ETF 持倉變化 |
| 全球指數 | `/global.html` | 中證1000 / 滬深300 / 中證500 / 恆生 / 納指 |
| 泡沫 | `/bubble.html` | A 股 / 美股泡沫指標 |
| 利率通膨 | `/macro.html` | 全球宏觀利率與通膨指標 |
| 小盤異動 | `/smallcap.html` | 小盤股池異動與候選信號 |
| 因子體檢 | `/factor.html` | 候選股七維技術面體檢 + AI 總評 |
| 量化回測 | `/backtest.html` | 小市值異動策略多方案回測對比 |
| 策略回測 | `/strategy.html` | 類聚寬 Python 策略編輯器與本地回測 |
| 持倉 | `/portfolio.html` | 多渠道持倉展示（本地 demo 數據，可編輯） |

## 快速開始

環境要求：Python 3.7+（因子體檢內核需要 Python 3.10+）。

```bash
python -m pip install -r backend/requirements.txt
python backend/app.py
```

Windows 也可直接雙擊 `start.bat`。瀏覽器訪問：

- 首頁：<http://127.0.0.1:8765/>
- 策略回測：<http://127.0.0.1:8765/strategy.html>

> 不要用 `file://` 直接打開 HTML，請通過本地服務訪問。

手機與電腦連接同一 Wi-Fi 後，打開啟動日誌裡打印的區域網地址即可。首次啟動時 Windows 防火牆可能彈窗，請允許「專用網路」存取。

## 數據同步

點擊任意頁面右上角的「同步數據」即可更新全站，包括市場日線、風格資金、情緒、國家隊、全球指數、泡沫、利率通膨、小盤異動與因子體檢。個別來源失敗不影響其他模組。

> 部分數據需要本機運行 Futu OpenD（預設 `127.0.0.1:11111`）；未啟動時相關模組會提示失敗，其他數據仍可正常查看。

也可以單獨執行腳本：

```bash
python backend/fetch_csi2000.py      # 指數日 K
python backend/fetch_style_flow.py   # 風格 ETF 資金
```

## 因子體檢

頁面：<http://127.0.0.1:8765/factor.html>

對小盤異動候選股逐隻做技術面七維體檢（趨勢結構、波動收斂、趨勢強度、超買超賣、量價配合、位置風險、波動幅度），內核來自 [daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis)。

第三方內核需放到看板上一層的 `vendor/daily_stock_analysis`：

```bash
git clone https://github.com/ZhuLinsen/daily_stock_analysis.git ../vendor/daily_stock_analysis
```

因子體檢內核需要 Python 3.10+，可手動指定：

```bash
set FACTOR_PYTHON=C:\path\to\python.exe
```

生成數據：

```bash
python fetch_factor_panel.py                # 預設候選池前 20 隻
python fetch_factor_panel.py --top 5        # 指定數量
python fetch_factor_panel.py --no-refresh   # 僅用本地快取
```

AI 總評：點擊頁頭「AI配置」填寫 Base URL / Model / API Key，配置保存在 `backend/ai_config.json`（已 gitignore，不會上傳）。AI 結果快取在 `backend/data/factor_ai_review.json`。

## 量化回測

頁面：<http://127.0.0.1:8765/backtest.html>

匯總本地已生成的小市值異動策略回測結果，包括 10 月實測多方案對比、逐月滾動樣本外、風格門控參數網格、跨市場均線擇時。回測腳本較耗時，不參與自動同步。

費用假設：佣金 0.025%（最低 5 元）、賣出印花稅 0.05%、過戶費 0.001% 雙邊、滑點 0.05% 雙邊；T+1、一字漲停買不到、跌停賣不出。

## 策略回測（類聚寬）

頁面：<http://127.0.0.1:8765/strategy.html>

在網頁中編寫 Python 策略並用本地日線回測（`backend/strategy_engine.py` + `backend/strategy_runner.py`，每次運行獨立子進程，120 秒逾時）。

- 回調：`initialize`、`before_trading_start`、`handle_data`、`after_trading_end`
- 下單：`order` / `order_value` / `order_target` / `order_target_value` / `order_target_percent`
- 數據：`attribute_history`、`get_history`、`get_price`、`get_all_securities`、`set_benchmark`
- 規則：100 股整數倍、T+1、漲跌停/停牌不成交；收盤下單次日開盤撮合（含滑點）
- 運行歷史保存在 `backend/data/strategy_runs.json`（已 gitignore）
- 策略代碼直接在本機 Python 子進程執行，非沙箱，請只運行信任的代碼

## 持倉 demo

持倉頁讀取 `backend/data/portfolio_demo.json`，為演示數據，非真實持倉；可編輯文件或在頁面修改後保存。

## 常見問題

- **同步失敗？** 多數是未啟動 Futu OpenD，其他模組仍會更新；啟動後再同步即可。
- **因子體檢要求 Python 3.10+？** 內核依賴 `pydantic v2`，需指定 3.10+ 解釋器。
- **API Key 和回測記錄會上傳嗎？** 不會，`ai_config.json`、`factor_ai_review.json`、`strategy_runs.json` 均已 gitignore。
- **能直接雙擊 HTML 嗎？** 不能，請先啟動本地服務。

## 技術棧與隱私

- 後端：Python + FastAPI + Uvicorn；數據腳本使用 pandas / numpy / requests
- 前端：HTML5 + CSS3 + 原生 JavaScript + ECharts
- 本地不上傳：`backend/ai_config.json`、`backend/data/factor_ai_review.json`、`backend/data/strategy_runs.json`、`backend/Kronos/`、`backend/data/factor_research/`

## 免責聲明

本專案僅供個人學習、研究與本地數據展示。所有行情、回測與 AI 輸出均基於歷史數據或模擬假設，不構成投資建議。使用本專案產生的任何後果由使用者自行承擔。
