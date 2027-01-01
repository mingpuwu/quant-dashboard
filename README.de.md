# Daten-Dashboard · Lokales Quant-Monitoring-Board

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
    <a href="README.md">简体中文</a> · <a href="README.en.md">English</a> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <b>Deutsch</b> · <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.ar.md">العربية</a> · <a href="README.hi.md">हिन्दी</a> · <a href="README.it.md">Italiano</a>
  </div>
</div>

Ein Aktien-Dashboard, das auf deinem eigenen Rechner läuft. Öffne den Browser, um Kurse, Marktstimmung, Bestände des „National Teams“, Makrodaten, Small-Cap-Anomalien, Faktor-Checks und Backtest-Ergebnisse zu sehen. Du kannst sogar direkt auf der Webseite Python-Strategien schreiben und backtesten.

Alle Daten werden lokal gespeichert. Es ist keine Registrierung und kein Cloud-Dienst nötig.

> Dieses Projekt dient nur zu persönlichem Lernen und Research und ist keine Anlageberatung.

## Inhalt

- [Screenshots](#screenshots)
- [Funktionen](#funktionen)
- [Seitenübersicht](#seitenübersicht)
- [Schnellstart](#schnellstart)
- [Daten-Synchronisierung](#daten-synchronisierung)
- [Faktor-Check](#faktor-check)
- [Quant-Backtest](#quant-backtest)
- [Strategie-Backtest (JoinQuant-Stil)](#strategie-backtest-joinquant-stil)
- [Demo-Portfolio](#demo-portfolio)
- [FAQ](#faq)
- [Technik & Datenschutz](#technik-datenschutz)
- [Haftungsausschluss](#haftungsausschluss)

## Screenshots

Die Kurse und Backtest-Ergebnisse in den Screenshots sind nur Beispiele. Die tatsächlichen Daten hängen von deinem lokalen Sync ab.

### Marktübersicht
CSI-1000-Tageskerzen, Vergleich mit CSI 300 / CSI 500 und Kapitalflüsse von Style-ETFs.

![Marktübersicht](docs/screenshots/01-home.png)

### Small-Cap-Anomalien
Filtert Small-Cap-Aktien und zeigt modellbasierte Anomalie-Kandidaten mit Details.

![Small-Cap-Anomalien](docs/screenshots/02-smallcap.png)

### Faktor-Check
Technische Prüfung jeder Kandidatenaktie sowie optional eine KI-Zusammenfassung.

![Faktor-Check](docs/screenshots/03-factor.png)

### Quant-Backtest
Zeigt Backtest-Ergebnisse und Equity-Kurven für Small-Cap-Strategien unter verschiedenen Regeln und Monaten.

![Quant-Backtest](docs/screenshots/04-backtest.png)

### Strategie-Backtest (JoinQuant-Stil)
Schreibe links eine Python-Strategie, klicke auf „Starten“ und sieh rechts Kennzahlen, Equity-Kurve, Drawdown, Trades und Logs.

![Strategie-Backtest](docs/screenshots/05-strategy.png)

### Handy-Ansicht
Die Seiten passen sich schmalen Smartphone-Displays an. Im gleichen WLAN kannst du das Dashboard auch am Handy öffnen.

<img src="docs/screenshots/06-mobile.png" width="280" alt="Handy-Ansicht" />

## Funktionen

- CSI-1000-Tageskerzen, CSI 300 / CSI 500 sowie Kapitalflüsse von Style-ETFs
- Marktstimmung, Bestände des National Teams, China-/US-Blasenindikatoren, globale Zinsen und Inflation
- Small-Cap-Anomalie-Universum und Kandidaten-Details
- 7-dimensionale technische Prüfung für Kandidaten, optional mit LLM-KI-Zusammenfassung
- Aggregierte Backtest-Ergebnisse für Small-Cap-Anomalie-Strategien
- Python-Strategien im Browser schreiben und mit lokalen Daten backtesten
- Lokales Demo-Portfolio (bearbeit- und speicherbar)

## Seitenübersicht

| Seite | URL | Inhalt |
|-------|-----|--------|
| Markt | `/` | CSI-1000-Tageskerzen, gleitende Durchschnitte, Style-Kapital (ETF-Proxy) |
| Stimmung | `/sentiment.html` | Limit up/down, Umsatz, Margin-Trading u. a. |
| National Team | `/national.html` | Veränderung der ETF-Bestände des National Teams |
| Globale Indizes | `/global.html` | CSI 1000 / CSI 300 / CSI 500 / Hang Seng / Nasdaq |
| Blase | `/bubble.html` | China-/US-Blasenindikatoren |
| Zinsen & Inflation | `/macro.html` | Globale Makro-Zins- und Inflationsindikatoren |
| Small-Cap-Anomalien | `/smallcap.html` | Small-Cap-Anomalien und Kandidatensignale |
| Faktor-Check | `/factor.html` | 7-dimensionale technische Prüfung + KI-Zusammenfassung |
| Quant-Backtest | `/backtest.html` | Vergleich mehrerer Small-Cap-Strategien |
| Strategie-Backtest | `/strategy.html` | JoinQuant-ähnlicher Python-Editor und lokaler Backtest |
| Portfolio | `/portfolio.html` | Multi-Channel-Demo-Portfolio (lokales JSON, bearbeitbar) |

## Schnellstart

Voraussetzung: Python 3.7+ (der Faktor-Check-Kernel benötigt Python 3.10+).

```bash
python -m pip install -r backend/requirements.txt
python backend/app.py
```

Unter Windows kannst du auch `start.bat` doppelklicken. Im Browser öffnen:

- Startseite: <http://127.0.0.1:8765/>
- Strategie-Backtest: <http://127.0.0.1:8765/strategy.html>

> Öffne die HTML-Dateien nicht direkt per `file://`, sondern über den lokalen Server.

Für das Handy: mit demselben WLAN verbinden und die im Startlog angezeigte LAN-Adresse im Browser öffnen. Beim ersten Start fragt die Windows-Firewall möglicherweise nach Zugriff – „Privates Netzwerk“ erlauben.

## Daten-Synchronisierung

Klicke oben rechts auf jeder Seite auf „Daten synchronisieren“, um das gesamte Dashboard zu aktualisieren. Aktualisiert werden Markt-Tagesdaten, Style-Kapital, Stimmung, National Team, globale Indizes, Blase, Zinsen & Inflation, Small-Cap-Anomalien und Faktor-Checks. Fällt eine Datenquelle aus, bleiben andere Module funktionsfähig und behalten ihre letzten Daten.

> Einige Datenquellen benötigen lokal laufendes Futu OpenD (Standard `127.0.0.1:11111`). Ohne OpenD melden diese Module einen Fehler, andere Daten bleiben aber normal nutzbar.

Einzelne Skripte:

```bash
python backend/fetch_csi2000.py      # Index-Tageskerzen
python backend/fetch_style_flow.py   # Style-ETF-Kapitalflüsse
```

## Faktor-Check

Seite: <http://127.0.0.1:8765/factor.html>

Prüft jede Kandidatenaktie aus den Small-Cap-Anomalien in sieben technischen Dimensionen: Trendstruktur, Volatilitätskontraktion, Trendstärke, überkauft/überverkauft, Volumen-Preis-Verhältnis, Positionsrisiko und Volatilitätsbreite. Der Berechnungskernel stammt von [daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis).

Der Drittanbieter-Kernel muss eine Ebene über dem Dashboard unter `vendor/daily_stock_analysis` liegen:

```bash
git clone https://github.com/ZhuLinsen/daily_stock_analysis.git ../vendor/daily_stock_analysis
```

Der Kernel benötigt wegen `pydantic v2` Python 3.10+. Manuell festlegen:

```bash
set FACTOR_PYTHON=C:\path\to\python.exe
```

Daten erzeugen:

```bash
python fetch_factor_panel.py                # standardmäßig Top 20 Kandidaten
python fetch_factor_panel.py --top 5        # Anzahl festlegen
python fetch_factor_panel.py --no-refresh   # nur lokalen Cache nutzen
```

KI-Zusammenfassung: Im Seitenkopf unter „AI配置“ Base URL / Model / API Key eintragen. Die Konfiguration wird in `backend/ai_config.json` gespeichert (gitignored, wird nicht hochgeladen). KI-Ergebnisse werden in `backend/data/factor_ai_review.json` zwischengespeichert.

## Quant-Backtest

Seite: <http://127.0.0.1:8765/backtest.html>

Aggregiert lokal erzeugte Backtest-Ergebnisse für Small-Cap-Anomalie-Strategien: Oktober-Livetest mit mehreren Regeln, monatliches Rolling-Out-of-Sample, Regime-Gate-Grid und Cross-Market-Moving-Average-Timing. Die Backtest-Skripte sind zeitaufwendig und laufen nicht bei der automatischen Synchronisierung.

Gebührenannahmen: Provision 0,025 % (min. 5 CNY), Stempelsteuer beim Verkauf 0,05 %, Übertragungsgebühr 0,001 % beidseitig, Slippage 0,05 % beidseitig; T+1, kein Kauf bei einteiligem Limit-up, kein Verkauf bei Limit-down.

## Strategie-Backtest (JoinQuant-Stil)

Seite: <http://127.0.0.1:8765/strategy.html>

Python-Strategien im Browser schreiben und mit lokalen Tagesdaten backtesten (`backend/strategy_engine.py` + `backend/strategy_runner.py`, eigener Subprozess pro Lauf, Timeout 120 s).

- Callbacks: `initialize`, `before_trading_start`, `handle_data`, `after_trading_end`
- Orders: `order` / `order_value` / `order_target` / `order_target_value` / `order_target_percent`
- Daten: `attribute_history`, `get_history`, `get_price`, `get_all_securities`, `set_benchmark`
- Regeln: 100-Aktien-Lots, T+1, kein Fill bei Limit-up/down oder Handelssperre; Orders nach Börsenschluss werden am nächsten Eröffnungskurs gefüllt (inkl. Slippage)
- Ausführungsverlauf in `backend/data/strategy_runs.json` (gitignored)
- Strategiecode läuft direkt in einem lokalen Python-Subprozess (keine Sandbox) – nur vertrauenswürdigen Code ausführen

## Demo-Portfolio

Die Portfolio-Seite liest `backend/data/portfolio_demo.json`. Das sind Demo-Daten, keine echten Bestände. Datei bearbeiten oder in der Seite ändern und speichern.

## FAQ

- **Synchronisierung schlägt fehl?** Meist läuft Futu OpenD nicht. Andere Module werden trotzdem aktualisiert; nach Start von OpenD erneut synchronisieren.
- **Warum braucht der Faktor-Check Python 3.10+?** Der Kernel hängt von `pydantic v2` ab. Einen 3.10+-Interpreter angeben.
- **Werden API Key und Backtest-Historie hochgeladen?** Nein. `ai_config.json`, `factor_ai_review.json`, `strategy_runs.json` stehen in `.gitignore`.
- **HTML direkt öffnen?** Nein, zuerst den lokalen Server starten.

## Technik & Datenschutz

- Backend: Python + FastAPI + Uvicorn; Datenskripte nutzen pandas / numpy / requests
- Frontend: HTML5 + CSS3 + Vanilla JavaScript + ECharts
- Nur lokal (nicht hochgeladen): `backend/ai_config.json`, `backend/data/factor_ai_review.json`, `backend/data/strategy_runs.json`, `backend/Kronos/`, `backend/data/factor_research/`

## Haftungsausschluss

Dieses Projekt dient ausschließlich persönlichem Lernen, Research und lokaler Datenanzeige. Alle Kursdaten, Backtests und KI-Ausgaben basieren auf historischen Daten oder simulierten Annahmen und sind keine Anlageberatung. Die Nutzung erfolgt auf eigene Verantwortung.
