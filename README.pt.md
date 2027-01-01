# Painel de Dados · Painel Local de Monitoramento Quantitativo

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
    <a href="README.md">简体中文</a> · <a href="README.en.md">English</a> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <b>Português</b> · <a href="README.ru.md">Русский</a> · <a href="README.ar.md">العربية</a> · <a href="README.hi.md">हिन्दी</a> · <a href="README.it.md">Italiano</a>
  </div>
</div>

Um painel de dados do mercado de ações que roda no seu próprio computador. Abra o navegador para ver cotações, sentimento de mercado, posições do “time nacional”, dados macroeconômicos, anomalias em small caps, verificação de fatores, resultados de backtest e muito mais. Você também pode escrever estratégias em Python diretamente na página e fazer backtest.

Todos os dados ficam salvos em arquivos locais. Não precisa de cadastro nem de serviços na nuvem.

> Este projeto é apenas para aprendizado e pesquisa pessoal; não constitui aconselhamento financeiro.

## Índice

- [Capturas de tela](#capturas-de-tela)
- [Funcionalidades](#funcionalidades)
- [Páginas](#páginas)
- [Início rápido](#início-rápido)
- [Sincronização de dados](#sincronização-de-dados)
- [Verificação de fatores](#verificação-de-fatores)
- [Backtest quantitativo](#backtest-quantitativo)
- [Backtest de estratégias (estilo JoinQuant)](#backtest-de-estratégias-estilo-joinquant)
- [Portfólio demo](#portfólio-demo)
- [Perguntas frequentes](#perguntas-frequentes)
- [Tecnologia e privacidade](#tecnologia-e-privacidade)
- [Aviso legal](#aviso-legal)

## Capturas de tela

As cotações e resultados de backtest nas capturas são apenas exemplos. Os dados reais dependem da sua sincronização local.

### Visão geral do mercado
K-line diário do CSI 1000, comparação com CSI 300 / CSI 500 e fluxo de capital de ETFs de estilo.

![Visão geral do mercado](docs/screenshots/01-home.png)

### Anomalias em small caps
Filtra ações de pequena capitalização e mostra os candidatos previstos pelo modelo com seus detalhes.

![Anomalias em small caps](docs/screenshots/02-smallcap.png)

### Verificação de fatores
Verificação técnica de cada ação candidata, com resumo opcional gerado por IA.

![Verificação de fatores](docs/screenshots/03-factor.png)

### Backtest quantitativo
Mostra resultados e curvas de capital de estratégias small cap sob diferentes regras e meses.

![Backtest quantitativo](docs/screenshots/04-backtest.png)

### Backtest de estratégias (estilo JoinQuant)
Escreva uma estratégia em Python à esquerda, clique em Executar e veja à direita métricas, curva de capital, drawdown, operações e logs.

![Backtest de estratégias](docs/screenshots/05-strategy.png)

### Visualização no celular
As páginas se adaptam a telas estreitas. Você pode abrir o painel no navegador do celular na mesma rede Wi-Fi.

<img src="docs/screenshots/06-mobile.png" width="280" alt="Visualização no celular" />

## Funcionalidades

- K-line diário do CSI 1000, CSI 300 / CSI 500 e fluxo de capital de ETFs de estilo
- Sentimento de mercado, posições do time nacional, indicadores de bolha China / EUA, juros e inflação globais
- Universo de anomalias small cap e detalhes dos candidatos
- Verificação técnica em 7 dimensões para candidatos, com resumo de IA opcional
- Resultados agregados de backtests de estratégias de anomalias small cap
- Escrever estratégias em Python no navegador e fazer backtest com dados locais
- Portfólio demo local (editável e salvável)

## Páginas

| Página | URL | Conteúdo |
|--------|-----|----------|
| Mercado | `/` | K-line diário CSI 1000, médias móveis, capital de estilo (proxy ETF) |
| Sentimento | `/sentiment.html` | Limite de alta/baixa, volume, margem, etc. |
| Time nacional | `/national.html` | Mudanças nas posições de ETFs do time nacional |
| Índices globais | `/global.html` | CSI 1000 / CSI 300 / CSI 500 / Hang Seng / Nasdaq |
| Bolha | `/bubble.html` | Indicadores de bolha China / EUA |
| Juros e inflação | `/macro.html` | Indicadores macro globais de juros e inflação |
| Anomalias small cap | `/smallcap.html` | Anomalias e sinais candidatos em small caps |
| Verificação de fatores | `/factor.html` | Verificação técnica em 7 dimensões + resumo IA |
| Backtest quantitativo | `/backtest.html` | Comparação de várias estratégias small cap |
| Backtest de estratégias | `/strategy.html` | Editor Python estilo JoinQuant e backtest local |
| Portfólio | `/portfolio.html` | Portfólio demo multicanal (JSON local, editável) |

## Início rápido

Requisito: Python 3.7+ (o núcleo de verificação de fatores exige Python 3.10+).

```bash
python -m pip install -r backend/requirements.txt
python backend/app.py
```

No Windows você também pode clicar duas vezes em `start.bat`. Abra no navegador:

- Início: <http://127.0.0.1:8765/>
- Backtest de estratégias: <http://127.0.0.1:8765/strategy.html>

> Não abra os arquivos HTML diretamente via `file://`; acesse pelo servidor local.

Para o celular: conecte ao mesmo Wi-Fi e abra no navegador o endereço LAN exibido no log de inicialização. Se o Firewall do Windows perguntar na primeira vez, permita “Rede privada”.

## Sincronização de dados

Clique no botão “Sincronizar dados” no canto superior direito de qualquer página para atualizar todo o painel. São atualizados dados diários de mercado, capital de estilo, sentimento, time nacional, índices globais, bolha, juros e inflação, anomalias small cap e verificação de fatores. Se uma fonte falhar, os outros módulos continuam funcionando e mantêm os últimos dados.

> Algumas fontes exigem o Futu OpenD rodando localmente (padrão `127.0.0.1:11111`). Sem o OpenD, esses módulos mostram erro, mas os demais dados continuam normais.

Scripts individuais:

```bash
python backend/fetch_csi2000.py      # K-line diário do índice
python backend/fetch_style_flow.py   # Fluxo de capital de ETFs de estilo
```

## Verificação de fatores

Página: <http://127.0.0.1:8765/factor.html>

Verifica cada ação candidata de anomalias small cap em sete dimensões técnicas: estrutura de tendência, contração de volatilidade, força de tendência, sobrecompra/sobrevenda, relação volume-preço, risco de posição e amplitude de volatilidade. O núcleo de cálculo vem do [daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis).

O núcleo de terceiros deve ficar um nível acima do painel em `vendor/daily_stock_analysis`:

```bash
git clone https://github.com/ZhuLinsen/daily_stock_analysis.git ../vendor/daily_stock_analysis
```

O núcleo depende de `pydantic v2`, por isso exige Python 3.10+. Você pode indicar manualmente:

```bash
set FACTOR_PYTHON=C:\path\to\python.exe
```

Gerar dados:

```bash
python fetch_factor_panel.py                # Top 20 candidatos por padrão
python fetch_factor_panel.py --top 5        # Indicar quantidade
python fetch_factor_panel.py --no-refresh   # Apenas cache local
```

Resumo de IA: no “AI配置” do cabeçalho, preencha Base URL / Model / API Key. A configuração é salva em `backend/ai_config.json` (ignorado pelo gitignore, não é enviado). Os resultados de IA são cacheados em `backend/data/factor_ai_review.json`.

## Backtest quantitativo

Página: <http://127.0.0.1:8765/backtest.html>

Agrega resultados de backtest gerados localmente para estratégias de anomalias small cap: teste de outubro com várias regras, rolling out-of-sample mensal, grade de gate de regime e timing de média móvel entre mercados. Os scripts de backtest demoram e não fazem parte da sincronização automática.

Premissas de custos: comissão 0,025% (mínimo 5 CNY), imposto de selo na venda 0,05%, taxa de transferência 0,001% nos dois lados, slippage 0,05% nos dois lados; T+1, sem compra em limite de alta de uma fila nem venda em limite de baixa.

## Backtest de estratégias (estilo JoinQuant)

Página: <http://127.0.0.1:8765/strategy.html>

Escreva estratégias em Python no navegador e faça backtest com dados diários locais (`backend/strategy_engine.py` + `backend/strategy_runner.py`, subprocesso separado por execução, timeout 120 s).

- Callbacks: `initialize`, `before_trading_start`, `handle_data`, `after_trading_end`
- Ordens: `order` / `order_value` / `order_target` / `order_target_value` / `order_target_percent`
- Dados: `attribute_history`, `get_history`, `get_price`, `get_all_securities`, `set_benchmark`
- Regras: lotes de 100 ações, T+1, sem execução em limite de alta/baixa de uma fila ou suspensão; ordens após o fechamento são executadas na abertura seguinte (com slippage)
- Histórico de execuções em `backend/data/strategy_runs.json` (ignorado pelo gitignore)
- O código da estratégia roda diretamente em um subprocesso Python local (sem sandbox); execute apenas código confiável

## Portfólio demo

A página de portfólio lê `backend/data/portfolio_demo.json`. São dados demo, não posições reais. Você pode editar o arquivo ou alterar na página e salvar.

## Perguntas frequentes

- **A sincronização falha?** Geralmente é porque o Futu OpenD não está iniciado. Os outros módulos atualizam mesmo assim; inicie o OpenD e sincronize novamente.
- **Por que a verificação de fatores exige Python 3.10+?** O núcleo depende de `pydantic v2`; indique um interpretador 3.10+.
- **A API Key e o histórico de backtests são enviados?** Não. `ai_config.json`, `factor_ai_review.json` e `strategy_runs.json` estão no `.gitignore`.
- **Posso abrir o HTML diretamente?** Não; inicie primeiro o servidor local.

## Tecnologia e privacidade

- Backend: Python + FastAPI + Uvicorn; scripts de dados com pandas / numpy / requests
- Frontend: HTML5 + CSS3 + JavaScript nativo + ECharts
- Apenas local (não enviado): `backend/ai_config.json`, `backend/data/factor_ai_review.json`, `backend/data/strategy_runs.json`, `backend/Kronos/`, `backend/data/factor_research/`

## Aviso legal

Este projeto é apenas para aprendizado pessoal, pesquisa e visualização local de dados. Todos os dados de mercado, backtests e saídas de IA baseiam-se em dados históricos ou premissas simuladas e não constituem aconselhamento financeiro. O uso é de responsabilidade do usuário.
