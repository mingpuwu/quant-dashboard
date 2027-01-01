# Panel de Datos · Tablero Local de Monitoreo Cuantitativo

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
    <a href="README.md">简体中文</a> · <a href="README.en.md">English</a> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.de.md">Deutsch</a> · <b>Español</b> · <a href="README.fr.md">Français</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.ar.md">العربية</a> · <a href="README.hi.md">हिन्दी</a> · <a href="README.it.md">Italiano</a>
  </div>
</div>

Un tablero de datos bursátiles que se ejecuta en tu propio ordenador. Abre el navegador para ver cotizaciones, sentimiento de mercado, posiciones del “equipo nacional”, datos macroeconómicos, anomalías en small caps, chequeo de factores, resultados de backtest y más. También puedes escribir estrategias en Python directamente en la página y hacer backtest.

Todos los datos se guardan en archivos locales. No requiere registro ni servicios en la nube.

> Este proyecto es solo para aprendizaje e investigación personal; no constituye asesoramiento financiero.

## Contenido

- [Capturas de pantalla](#capturas-de-pantalla)
- [Funciones](#funciones)
- [Páginas](#páginas)
- [Inicio rápido](#inicio-rápido)
- [Sincronización de datos](#sincronización-de-datos)
- [Chequeo de factores](#chequeo-de-factores)
- [Backtest cuantitativo](#backtest-cuantitativo)
- [Backtest de estrategias (estilo JoinQuant)](#backtest-de-estrategias-estilo-joinquant)
- [Portafolio demo](#portafolio-demo)
- [Preguntas frecuentes](#preguntas-frecuentes)
- [Tecnología y privacidad](#tecnología-y-privacidad)
- [Descargo de responsabilidad](#descargo-de-responsabilidad)

## Capturas de pantalla

Las cotizaciones y resultados de backtest de las capturas son solo ejemplos. Los datos reales dependen de tu sincronización local.

### Resumen del mercado
K-line diario del CSI 1000, comparación con CSI 300 / CSI 500 y flujos de capital de ETFs de estilo.

![Resumen del mercado](docs/screenshots/01-home.png)

### Anomalías en small caps
Filtra acciones de pequeña capitalización y muestra candidatos predichos por el modelo con sus detalles.

![Anomalías en small caps](docs/screenshots/02-smallcap.png)

### Chequeo de factores
Revisión técnica por acción candidata, con resumen opcional generado por IA.

![Chequeo de factores](docs/screenshots/03-factor.png)

### Backtest cuantitativo
Muestra resultados y curvas de capital de estrategias small cap bajo distintas reglas y meses.

![Backtest cuantitativo](docs/screenshots/04-backtest.png)

### Backtest de estrategias (estilo JoinQuant)
Escribe una estrategia en Python a la izquierda, pulsa Ejecutar y verás a la derecha métricas, curva de capital, drawdown, operaciones y registros.

![Backtest de estrategias](docs/screenshots/05-strategy.png)

### Vista móvil
Las páginas se adaptan a pantallas estrechas. Puedes abrir el panel en el navegador del móvil en la misma red Wi-Fi.

<img src="docs/screenshots/06-mobile.png" width="280" alt="Vista móvil" />

## Funciones

- K-line diario del CSI 1000, CSI 300 / CSI 500 y flujos de ETFs de estilo
- Sentimiento de mercado, posiciones del equipo nacional, indicadores de burbuja China / EE. UU., tasas e inflación globales
- Universo de anomalías small cap y detalle de candidatos
- Chequeo técnico en 7 dimensiones para candidatos, con resumen IA opcional
- Resultados agregados de backtests de estrategias de anomalías small cap
- Escribir estrategias en Python en el navegador y hacer backtest con datos locales
- Portafolio demo local (editable y guardable)

## Páginas

| Página | URL | Contenido |
|--------|-----|-----------|
| Mercado | `/` | K-line diario CSI 1000, medias móviles, capital de estilo (proxy ETF) |
| Sentimiento | `/sentiment.html` | Límite arriba/abajo, volumen, margen, etc. |
| Equipo nacional | `/national.html` | Cambios en posiciones de ETFs del equipo nacional |
| Índices globales | `/global.html` | CSI 1000 / CSI 300 / CSI 500 / Hang Seng / Nasdaq |
| Burbuja | `/bubble.html` | Indicadores de burbuja China / EE. UU. |
| Tasas e inflación | `/macro.html` | Indicadores macro globales de tasas e inflación |
| Anomalías small cap | `/smallcap.html` | Anomalías y señales candidatas de small caps |
| Chequeo de factores | `/factor.html` | Chequeo técnico 7 dimensiones + resumen IA |
| Backtest cuantitativo | `/backtest.html` | Comparación de múltiples estrategias small cap |
| Backtest de estrategias | `/strategy.html` | Editor Python estilo JoinQuant y backtest local |
| Portafolio | `/portfolio.html` | Portafolio demo multicanal (JSON local, editable) |

## Inicio rápido

Requisito: Python 3.7+ (el kernel de chequeo de factores requiere Python 3.10+).

```bash
python -m pip install -r backend/requirements.txt
python backend/app.py
```

En Windows también puedes hacer doble clic en `start.bat`. Abre en el navegador:

- Inicio: <http://127.0.0.1:8765/>
- Backtest de estrategias: <http://127.0.0.1:8765/strategy.html>

> No abras los HTML directamente con `file://`; accede a través del servidor local.

Para el móvil: conecta al mismo Wi-Fi y abre en el navegador la dirección LAN que aparece en el registro de inicio. Si Windows Firewall pregunta al inicio, permite “Red privada”.

## Sincronización de datos

Pulsa el botón “Sincronizar datos” arriba a la derecha en cualquier página para actualizar todo el tablero. Actualiza datos diarios de mercado, capital de estilo, sentimiento, equipo nacional, índices globales, burbuja, tasas e inflación, anomalías small cap y chequeo de factores. Si una fuente falla, los demás módulos siguen funcionando y conservan sus últimos datos.

> Algunas fuentes requieren Futu OpenD ejecutándose localmente (por defecto `127.0.0.1:11111`). Sin OpenD, esos módulos muestran error, pero los demás datos se pueden actualizar y ver con normalidad.

Scripts individuales:

```bash
python backend/fetch_csi2000.py      # K-line diario del índice
python backend/fetch_style_flow.py   # Flujos de capital de ETFs de estilo
```

## Chequeo de factores

Página: <http://127.0.0.1:8765/factor.html>

Revisa cada acción candidata de anomalías small cap en siete dimensiones técnicas: estructura de tendencia, contracción de volatilidad, fuerza de tendencia, sobrecompra/sobreventa, relación volumen-precio, riesgo de posición y amplitud de volatilidad. El kernel de cálculo proviene de [daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis).

El kernel de terceros debe colocarse un nivel por encima del tablero en `vendor/daily_stock_analysis`:

```bash
git clone https://github.com/ZhuLinsen/daily_stock_analysis.git ../vendor/daily_stock_analysis
```

El kernel depende de `pydantic v2`, por lo que requiere Python 3.10+. Puedes indicarlo manualmente:

```bash
set FACTOR_PYTHON=C:\path\to\python.exe
```

Generar datos:

```bash
python fetch_factor_panel.py                # Top 20 candidatos por defecto
python fetch_factor_panel.py --top 5        # Indicar cantidad
python fetch_factor_panel.py --no-refresh   # Solo caché local
```

Resumen IA: en “AI配置” de la cabecera rellena Base URL / Model / API Key. La configuración se guarda en `backend/ai_config.json` (ignorado por gitignore, no se sube). Los resultados IA se cachean en `backend/data/factor_ai_review.json`.

## Backtest cuantitativo

Página: <http://127.0.0.1:8765/backtest.html>

Agrega resultados de backtest generados localmente para estrategias de anomalías small cap: prueba de octubre con varias reglas, rolling out-of-sample mensual, rejilla de gate de régimen y timing de media móvil entre mercados. Los scripts de backtest tardan bastante y no se ejecutan en la sincronización automática.

Supuestos de costes: comisión 0,025 % (mínimo 5 CNY), impuesto de timbre en venta 0,05 %, tasa de transferencia 0,001 % ambos lados, slippage 0,05 % ambos lados; T+1, no se compra en límite al alza de una sola cola ni se vende en límite a la baja.

## Backtest de estrategias (estilo JoinQuant)

Página: <http://127.0.0.1:8765/strategy.html>

Escribe estrategias en Python en el navegador y haz backtest con datos diarios locales (`backend/strategy_engine.py` + `backend/strategy_runner.py`, subproceso independiente por ejecución, timeout 120 s).

- Callbacks: `initialize`, `before_trading_start`, `handle_data`, `after_trading_end`
- Órdenes: `order` / `order_value` / `order_target` / `order_target_value` / `order_target_percent`
- Datos: `attribute_history`, `get_history`, `get_price`, `get_all_securities`, `set_benchmark`
- Reglas: lotes de 100 acciones, T+1, sin ejecución en límite alcista/bajista de una cola o suspensión; órdenes tras el cierre se ejecutan a la apertura siguiente (con slippage)
- Historial de ejecuciones en `backend/data/strategy_runs.json` (ignorado por gitignore)
- El código de estrategia se ejecuta directamente en un subproceso local de Python (sin sandbox); ejecuta solo código de confianza

## Portafolio demo

La página de portafolio lee `backend/data/portfolio_demo.json`. Son datos demo, no posiciones reales. Puedes editar el archivo o cambiarlo en la página y guardar.

## Preguntas frecuentes

- **¿Falla la sincronización?** Suele ser porque Futu OpenD no está iniciado. Los demás módulos se actualizan igualmente; inicia OpenD y vuelve a sincronizar.
- **¿Por qué el chequeo de factores pide Python 3.10+?** El kernel depende de `pydantic v2`; indica un intérprete 3.10+.
- **¿Se suben la API Key y el historial de backtests?** No. `ai_config.json`, `factor_ai_review.json` y `strategy_runs.json` están en `.gitignore`.
- **¿Puedo abrir el HTML directamente?** No; primero inicia el servidor local.

## Tecnología y privacidad

- Backend: Python + FastAPI + Uvicorn; scripts de datos con pandas / numpy / requests
- Frontend: HTML5 + CSS3 + JavaScript nativo + ECharts
- Solo local (no se sube): `backend/ai_config.json`, `backend/data/factor_ai_review.json`, `backend/data/strategy_runs.json`, `backend/Kronos/`, `backend/data/factor_research/`

## Descargo de responsabilidad

Este proyecto es solo para aprendizaje personal, investigación y visualización local de datos. Todos los datos de mercado, backtests y salidas de IA se basan en datos históricos o supuestos simulados y no constituyen asesoramiento financiero. El uso es responsabilidad del usuario.
