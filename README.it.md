# Data Dashboard · Cruscotto locale di monitoraggio quantitativo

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
    <a href="README.md">简体中文</a> · <a href="README.en.md">English</a> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.ar.md">العربية</a> · <a href="README.hi.md">हिन्दी</a> · <b>Italiano</b>
  </div>
</div>

Un cruscotto di dati azionari che gira sul tuo computer. Apri il browser per vedere quotazioni, sentiment di mercato, posizioni della “squadra nazionale”, dati macro, anomalie sulle small cap, controllo dei fattori, risultati di backtest e altro. Puoi anche scrivere strategie Python direttamente nella pagina e fare backtest.

Tutti i dati sono salvati in file locali. Non servono registrazione né servizi cloud.

> Questo progetto è solo per studio e ricerca personale e non costituisce consulenza finanziaria.

## Indice

- [Anteprima dell’interfaccia](#anteprima-dellinterfaccia)
- [Funzionalità](#funzionalità)
- [Pagine](#pagine)
- [Avvio rapido](#avvio-rapido)
- [Sincronizzazione dei dati](#sincronizzazione-dei-dati)
- [Controllo dei fattori](#controllo-dei-fattori)
- [Backtest quantitativo](#backtest-quantitativo)
- [Backtest di strategie (stile JoinQuant)](#backtest-di-strategie-stile-joinquant)
- [Portafoglio demo](#portafoglio-demo)
- [FAQ](#faq)
- [Tecnologia e privacy](#tecnologia-e-privacy)
- [Disclaimer](#disclaimer)

## Anteprima dell’interfaccia

Quotazioni e risultati di backtest nelle schermate sono solo esempi. I dati reali dipendono dalla sincronizzazione locale.

### Panoramica del mercato
K-line giornaliero del CSI 1000, confronto con CSI 300 / CSI 500 e flussi di capitale degli ETF di stile.

![Panoramica del mercato](docs/screenshots/01-home.png)

### Anomalie small cap
Filtra azioni a piccola capitalizzazione e mostra i candidati previsti dal modello con i dettagli.

![Anomalie small cap](docs/screenshots/02-smallcap.png)

### Controllo dei fattori
Verifica tecnica di ogni azione candidata, con riepilogo IA opzionale.

![Controllo dei fattori](docs/screenshots/03-factor.png)

### Backtest quantitativo
Mostra risultati e curve di capitale delle strategie small cap con diverse regole e diversi mesi.

![Backtest quantitativo](docs/screenshots/04-backtest.png)

### Backtest di strategie (stile JoinQuant)
Scrivi una strategia Python a sinistra, premi Esegui e vedi a destra metriche, curva di capitale, drawdown, operazioni e log.

![Backtest di strategie](docs/screenshots/05-strategy.png)

### Vista mobile
Le pagine si adattano agli schermi stretti. Puoi aprire il cruscotto dal browser del telefono sulla stessa rete Wi-Fi.

<img src="docs/screenshots/06-mobile.png" width="280" alt="Vista mobile" />

## Funzionalità

- K-line giornaliero del CSI 1000, CSI 300 / CSI 500 e flussi di capitale degli ETF di stile
- Sentiment di mercato, posizioni della squadra nazionale, indicatori di bolla Cina / USA, tassi e inflazione globali
- Universo delle anomalie small cap e dettaglio dei candidati
- Verifica tecnica su 7 dimensioni per i candidati, con riepilogo IA opzionale
- Risultati aggregati dei backtest delle strategie di anomalie small cap
- Scrivere strategie Python nel browser e fare backtest con dati locali
- Portafoglio demo locale (modificabile e salvabile)

## Pagine

| Pagina | URL | Contenuto |
|--------|-----|-----------|
| Mercato | `/` | K-line giornaliero CSI 1000, medie mobili, flussi di stile (proxy ETF) |
| Sentiment | `/sentiment.html` | Limiti su/giù, volume, margine, ecc. |
| Squadra nazionale | `/national.html` | Variazioni delle posizioni degli ETF della squadra nazionale |
| Indici globali | `/global.html` | CSI 1000 / CSI 300 / CSI 500 / Hang Seng / Nasdaq |
| Bolla | `/bubble.html` | Indicatori di bolla Cina / USA |
| Tassi e inflazione | `/macro.html` | Indicatori macro globali di tassi e inflazione |
| Anomalie small cap | `/smallcap.html` | Anomalie e segnali candidati sulle small cap |
| Controllo dei fattori | `/factor.html` | Verifica tecnica su 7 dimensioni + riepilogo IA |
| Backtest quantitativo | `/backtest.html` | Confronto di più strategie small cap |
| Backtest di strategie | `/strategy.html` | Editor Python stile JoinQuant e backtest locale |
| Portafoglio | `/portfolio.html` | Portafoglio demo multi-canale (JSON locale, modificabile) |

## Avvio rapido

Requisito: Python 3.7+ (il kernel del controllo dei fattori richiede Python 3.10+).

```bash
python -m pip install -r backend/requirements.txt
python backend/app.py
```

Su Windows puoi anche fare doppio clic su `start.bat`. Apri nel browser:

- Home: <http://127.0.0.1:8765/>
- Backtest di strategie: <http://127.0.0.1:8765/strategy.html>

> Non aprire i file HTML direttamente con `file://`; accedi tramite il server locale.

Per il telefono: collegati alla stessa rete Wi-Fi e apri nel browser l’indirizzo LAN mostrato nel log di avvio. Se Windows Firewall chiede al primo avvio, consenti “Rete privata”.

## Sincronizzazione dei dati

Premi il pulsante “Sincronizza dati” in alto a destra in qualsiasi pagina per aggiornare tutto il cruscotto. Vengono aggiornati dati giornalieri di mercato, flussi di stile, sentiment, squadra nazionale, indici globali, bolla, tassi e inflazione, anomalie small cap e controllo dei fattori. Se una fonte fallisce, gli altri moduli continuano a funzionare e mantengono gli ultimi dati.

> Alcune fonti richiedono Futu OpenD in esecuzione locale (predefinito `127.0.0.1:11111`). Senza OpenD questi moduli mostrano errore, ma gli altri dati restano normalmente disponibili.

Script singoli:

```bash
python backend/fetch_csi2000.py      # K-line giornaliero dell’indice
python backend/fetch_style_flow.py   # Flussi di capitale degli ETF di stile
```

## Controllo dei fattori

Pagina: <http://127.0.0.1:8765/factor.html>

Verifica ogni azione candidata dalle anomalie small cap su sette dimensioni tecniche: struttura del trend, contrazione della volatilità, forza del trend, ipercomprato/ipervenduto, relazione volume-prezzo, rischio di posizione e ampiezza della volatilità. Il kernel di calcolo proviene da [daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis).

Il kernel di terze parti va posizionato un livello sopra il cruscotto in `vendor/daily_stock_analysis`:

```bash
git clone https://github.com/ZhuLinsen/daily_stock_analysis.git ../vendor/daily_stock_analysis
```

Il kernel dipende da `pydantic v2`, quindi richiede Python 3.10+. Puoi indicarlo manualmente:

```bash
set FACTOR_PYTHON=C:\path\to\python.exe
```

Generare i dati:

```bash
python fetch_factor_panel.py                # Top 20 candidati per default
python fetch_factor_panel.py --top 5        # Indicare la quantità
python fetch_factor_panel.py --no-refresh   # Solo cache locale
```

Riepilogo IA: in “AI配置” nell’intestazione compila Base URL / Model / API Key. La configurazione è salvata in `backend/ai_config.json` (in gitignore, non viene caricata). I risultati IA sono in cache in `backend/data/factor_ai_review.json`.

## Backtest quantitativo

Pagina: <http://127.0.0.1:8765/backtest.html>

Aggrega i risultati di backtest generati localmente per le strategie di anomalie small cap: test di ottobre con più regole, rolling out-of-sample mensile, griglia di gate di regime e timing con media mobile tra mercati. Gli script di backtest sono lenti e non fanno parte della sincronizzazione automatica.

Assunzioni sui costi: commissione 0,025 % (minimo 5 CNY), imposta di bollo sulla vendita 0,05 %, tassa di trasferimento 0,001 % su entrambi i lati, slippage 0,05 % su entrambi i lati; T+1, nessun acquisto su limite in alto a una sola fila né vendita su limite in basso.

## Backtest di strategie (stile JoinQuant)

Pagina: <http://127.0.0.1:8765/strategy.html>

Scrivi strategie Python nel browser e fai backtest con dati giornalieri locali (`backend/strategy_engine.py` + `backend/strategy_runner.py`, sottoprocesso separato per esecuzione, timeout 120 s).

- Callback: `initialize`, `before_trading_start`, `handle_data`, `after_trading_end`
- Ordini: `order` / `order_value` / `order_target` / `order_target_value` / `order_target_percent`
- Dati: `attribute_history`, `get_history`, `get_price`, `get_all_securities`, `set_benchmark`
- Regole: lotti da 100 azioni, T+1, nessuna esecuzione su limite in alto/in basso a una sola fila o sospensione; ordini dopo la chiusura eseguiti all’apertura successiva (con slippage)
- Cronologia esecuzioni in `backend/data/strategy_runs.json` (in gitignore)
- Il codice della strategia gira direttamente in un sottoprocesso Python locale (senza sandbox); esegui solo codice fidato

## Portafoglio demo

La pagina Portafoglio legge `backend/data/portfolio_demo.json`. Sono dati demo, non posizioni reali. Puoi modificare il file o cambiarlo nella pagina e salvare.

## FAQ

- **La sincronizzazione fallisce?** Spesso perché Futu OpenD non è avviato. Gli altri moduli si aggiornano comunque; avvia OpenD e sincronizza di nuovo.
- **Perché il controllo dei fattori richiede Python 3.10+?** Il kernel dipende da `pydantic v2`; indica un interprete 3.10+.
- **API Key e cronologia backtest vengono caricati?** No. `ai_config.json`, `factor_ai_review.json` e `strategy_runs.json` sono in `.gitignore`.
- **Posso aprire l’HTML direttamente?** No; avvia prima il server locale.

## Tecnologia e privacy

- Backend: Python + FastAPI + Uvicorn; script dati con pandas / numpy / requests
- Frontend: HTML5 + CSS3 + JavaScript nativo + ECharts
- Solo locale (non caricato): `backend/ai_config.json`, `backend/data/factor_ai_review.json`, `backend/data/strategy_runs.json`, `backend/Kronos/`, `backend/data/factor_research/`

## Disclaimer

Questo progetto è solo per studio personale, ricerca e visualizzazione locale dei dati. Tutti i dati di mercato, i backtest e gli output IA si basano su dati storici o ipotesi simulate e non costituiscono consulenza finanziaria. L’uso è sotto la responsabilità dell’utente.
