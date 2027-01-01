# データダッシュボード · ローカル量化モニタリングボード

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
    <a href="README.md">简体中文</a> · <a href="README.en.md">English</a> · <a href="README.zh-TW.md">繁體中文</a> · <b>日本語</b> · <a href="README.ko.md">한국어</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.ar.md">العربية</a> · <a href="README.hi.md">हिन्दी</a> · <a href="README.it.md">Italiano</a>
  </div>
</div>

自分の PC 上で動く株式データダッシュボードです。ブラウザを開くだけで、相場、市場センチメント、国家隊の保有状況、マクロ指標、小型株の異動、ファクターチェック、バックテスト結果などを確認でき、Web ページ上で Python 戦略を書いてバックテストすることもできます。

データはすべてローカルファイルに保存され、アカウント登録やクラウドサービスは不要です。

> 本プロジェクトは個人の学習・研究用であり、投資助言ではありません。

## 目次

- [画面イメージ](#画面イメージ)
- [主な機能](#主な機能)
- [ページ一覧](#ページ一覧)
- [クイックスタート](#クイックスタート)
- [データ同期](#データ同期)
- [ファクターチェック](#ファクターチェック)
- [量化バックテスト](#量化バックテスト)
- [戦略バックテスト（JoinQuant 風）](#戦略バックテストjoinquant-風)
- [デモポートフォリオ](#デモポートフォリオ)
- [FAQ](#faq)
- [技術スタックとプライバシー](#技術スタックとプライバシー)
- [免責事項](#免責事項)

## 画面イメージ

スクリーンショット内の相場・バックテスト結果はサンプルです。実際のデータはローカルでの同期結果に依存します。

### 市場概要
中証1000 の日足、滬深300 / 中証500 との比較、スタイル ETF の資金流。

![市場概要](docs/screenshots/01-home.png)

### 小型株異動
小型株をスクリーニングし、モデルが予測した異動候補と詳細を表示します。

![小型株異動](docs/screenshots/02-smallcap.png)

### ファクターチェック
候補銘柄ごとにテクニカル面をチェックし、AI による総評も生成できます。

![ファクターチェック](docs/screenshots/03-factor.png)

### 量化バックテスト
小型株戦略のルール別・月別バックテスト結果と資産曲線を表示します。

![量化バックテスト](docs/screenshots/04-backtest.png)

### 戦略バックテスト（JoinQuant 風）
左側で Python 戦略を書き、実行すると右側にリターン指標、資産曲線、ドローダウン、約定明細、ログが表示されます。

![戦略バックテスト](docs/screenshots/05-strategy.png)

### スマートフォン表示
スマートフォンの狭い画面にも対応しています。同じ Wi-Fi 内ならスマートフォンのブラウザから開けます。

<img src="docs/screenshots/06-mobile.png" width="280" alt="スマートフォン表示" />

## 主な機能

- 中証1000 日足、滬深300 / 中証500、スタイル ETF 資金流の表示
- 市場センチメント、国家隊 ETF 保有、中国 / 米国バブル指標、世界の金利・インフレ
- 小型株異動ユニバースと候補銘柄の詳細
- 候補銘柄の 7 次元テクニカルチェック、任意で LLM による AI 総評
- 小型株異動戦略の複数バックテスト結果
- ブラウザ上で Python 戦略を書いてローカルデータでバックテスト
- ローカルのデモポートフォリオ（編集・保存可能）

## ページ一覧

| ページ | URL | 内容 |
|--------|-----|------|
| 市場 | `/` | 中証1000 日足、移動平均、スタイル資金（ETF 代理） |
| センチメント | `/sentiment.html` | ストップ高/安、売買代金、信用取引など |
| 国家隊 | `/national.html` | 国家隊 ETF 保有の変化 |
| 世界指数 | `/global.html` | 中証1000 / 滬深300 / 中証500 / ハンセン / ナスダック |
| バブル | `/bubble.html` | 中国 / 米国バブル指標 |
| 金利・インフレ | `/macro.html` | 世界のマクロ金利・インフレ指標 |
| 小型株異動 | `/smallcap.html` | 小型株の異動と候補シグナル |
| ファクターチェック | `/factor.html` | 7 次元テクニカルチェック + AI 総評 |
| 量化バックテスト | `/backtest.html` | 小型株異動戦略の複数案比較 |
| 戦略バックテスト | `/strategy.html` | JoinQuant 風 Python エディタとローカル回測 |
| ポートフォリオ | `/portfolio.html` | 複数チャネルのデモ保有（ローカル JSON、編集可） |

## クイックスタート

必要環境：Python 3.7 以上（ファクターチェックのカーネルは Python 3.10 以上が必要）。

```bash
python -m pip install -r backend/requirements.txt
python backend/app.py
```

Windows では `start.bat` をダブルクリックしても起動できます。ブラウザでアクセス：

- ホーム：<http://127.0.0.1:8765/>
- 戦略バックテスト：<http://127.0.0.1:8765/strategy.html>

> HTML を `file://` で直接開かず、必ずローカルサーバー経由でアクセスしてください。

スマートフォンは同じ Wi-Fi に接続し、起動ログに表示される LAN アドレスをブラウザで開きます。初回起動時に Windows ファイアウォールの確認が出たら「プライベートネットワーク」を許可してください。

## データ同期

各ページ右上の「同期データ」ボタンで全体を更新できます。市場日足、スタイル資金、センチメント、国家隊、世界指数、バブル、金利・インフレ、小型株異動、ファクターチェックが対象です。一部のデータソースが失敗しても他のモジュールは更新されます。

> 一部のデータはローカルの Futu OpenD（既定 `127.0.0.1:11111`）が必要です。未起動の場合、該当モジュールは失敗を表示しますが、他のデータは引き続き閲覧できます。

個別スクリプト：

```bash
python backend/fetch_csi2000.py      # 指数日足
python backend/fetch_style_flow.py   # スタイル ETF 資金
```

## ファクターチェック

ページ：<http://127.0.0.1:8765/factor.html>

小型株異動の候補銘柄ごとに、トレンド構造 / ボラティリティ収束 / トレンド強度 / 買われ過ぎ・売られ過ぎ / 出来高価格 / 位置リスク / 変動幅の 7 次元でテクニカルチェックを行います。計算カーネルは [daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis) を利用しています。

サードパーティカーネルはダッシュボードの 1 つ上の階層 `vendor/daily_stock_analysis` に配置してください：

```bash
git clone https://github.com/ZhuLinsen/daily_stock_analysis.git ../vendor/daily_stock_analysis
```

カーネルは `pydantic v2` に依存するため Python 3.10 以上が必要です。手動指定：

```bash
set FACTOR_PYTHON=C:\path\to\python.exe
```

データ生成：

```bash
python fetch_factor_panel.py                # 既定の候補上位 20 銘柄
python fetch_factor_panel.py --top 5        # 件数指定
python fetch_factor_panel.py --no-refresh   # ローカルキャッシュのみ
```

AI 総評：ページヘッダーの「AI配置」で Base URL / Model / API Key を入力します。設定は `backend/ai_config.json` に保存され、gitignore 対象でアップロードされません。AI 結果は `backend/data/factor_ai_review.json` にキャッシュされます。

## 量化バックテスト

ページ：<http://127.0.0.1:8765/backtest.html>

ローカルで生成済みの小型株異動戦略のバックテスト結果を集約表示します。10 月実測の複数案比較、月次ローリングのアウトオブサンプル、レジームゲートのグリッド、クロスマーケットの移動平均タイミングなどを含みます。回測スクリプトは時間がかかるため自動同期には含まれません。

手数料前提：手数料 0.025%（最低 5 元）、売却時印紙税 0.05%、名義変更料 0.001% 両側、スリッページ 0.05% 両側。T+1、ストップ高の一字板では買えず、ストップ安では売れません。

## 戦略バックテスト（JoinQuant 風）

ページ：<http://127.0.0.1:8765/strategy.html>

ブラウザで Python 戦略を書き、ローカル日足データでバックテストします（`backend/strategy_engine.py` + `backend/strategy_runner.py`、実行ごとに独立サブプロセス、タイムアウト 120 秒）。

- コールバック：`initialize`、`before_trading_start`、`handle_data`、`after_trading_end`
- 注文：`order` / `order_value` / `order_target` / `order_target_value` / `order_target_percent`
- データ：`attribute_history`、`get_history`、`get_price`、`get_all_securities`、`set_benchmark`
- ルール：100 株単位、T+1、ストップ高/安・停牌時は約定しない。引け後の注文は翌営業日寄付で約定（スリッページ込み）
- 実行履歴は `backend/data/strategy_runs.json`（gitignore 対象）
- 戦略コードはローカルの Python サブプロセスで直接実行されます（サンドボックスではありません）。信頼できるコードのみ実行してください

## デモポートフォリオ

ポートフォリオページは `backend/data/portfolio_demo.json` を読み込みます。実データではなくデモです。ファイルを編集するか、ページ上で編集して保存できます。

## FAQ

- **同期に失敗する？** 多くは Futu OpenD が起動していないためです。他のモジュールは更新されるので、OpenD 起動後に再同期してください。
- **ファクターチェックに Python 3.10+ が必要？** カーネルが `pydantic v2` に依存するためです。3.10+ のインタープリタを指定してください。
- **API Key や実行履歴はアップロードされる？** いいえ。`ai_config.json`、`factor_ai_review.json`、`strategy_runs.json` はすべて gitignore 対象です。
- **HTML を直接開ける？** いいえ。先にローカルサーバーを起動してください。

## 技術スタックとプライバシー

- バックエンド：Python + FastAPI + Uvicorn、データスクリプトは pandas / numpy / requests
- フロントエンド：HTML5 + CSS3 + バニラ JavaScript + ECharts
- ローカルのみ（アップロード対象外）：`backend/ai_config.json`、`backend/data/factor_ai_review.json`、`backend/data/strategy_runs.json`、`backend/Kronos/`、`backend/data/factor_research/`

## 免責事項

本プロジェクトは個人の学習・研究およびローカルでのデータ表示のみを目的としています。相場、バックテスト、AI 出力はすべて過去データまたはシミュレーションに基づくもので、投資助言ではありません。本プロジェクトの利用により生じるいかなる結果も利用者の責任となります。
