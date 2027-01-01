# Tableau de données · Tableau de bord local de suivi quantitatif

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
    <a href="README.md">简体中文</a> · <a href="README.en.md">English</a> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <b>Français</b> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.ar.md">العربية</a> · <a href="README.hi.md">हिन्दी</a> · <a href="README.it.md">Italiano</a>
  </div>
</div>

Un tableau de bord boursier qui tourne sur votre propre ordinateur. Ouvrez le navigateur pour consulter les cours, le sentiment de marché, les positions de l’« équipe nationale », les données macro, les anomalies sur petites capitalisations, le contrôle des facteurs, les résultats de backtest, etc. Vous pouvez aussi écrire des stratégies Python directement dans la page et les backtester.

Toutes les données sont stockées dans des fichiers locaux. Aucune inscription ni service cloud n’est nécessaire.

> Ce projet est uniquement destiné à l’apprentissage et à la recherche personnels ; il ne constitue pas un conseil en investissement.

## Sommaire

- [Aperçu de l’interface](#aperçu-de-linterface)
- [Fonctionnalités](#fonctionnalités)
- [Pages](#pages)
- [Démarrage rapide](#démarrage-rapide)
- [Synchronisation des données](#synchronisation-des-données)
- [Contrôle des facteurs](#contrôle-des-facteurs)
- [Backtest quantitatif](#backtest-quantitatif)
- [Backtest de stratégies (style JoinQuant)](#backtest-de-stratégies-style-joinquant)
- [Portefeuille de démonstration](#portefeuille-de-démonstration)
- [FAQ](#faq)
- [Technologies et confidentialité](#technologies-et-confidentialité)
- [Avertissement](#avertissement)

## Aperçu de l’interface

Les cours et résultats de backtest affichés dans les captures sont des exemples. Les données réelles dépendent de votre synchronisation locale.

### Vue d’ensemble du marché
K-line quotidien du CSI 1000, comparaison avec CSI 300 / CSI 500 et flux de capitaux des ETF de style.

![Vue d’ensemble du marché](docs/screenshots/01-home.png)

### Anomalies sur petites capitalisations
Filtre les petites capitalisations et affiche les candidats prédits par le modèle avec leurs détails.

![Anomalies sur petites capitalisations](docs/screenshots/02-smallcap.png)

### Contrôle des facteurs
Vérification technique de chaque action candidate, avec un résumé IA optionnel.

![Contrôle des facteurs](docs/screenshots/03-factor.png)

### Backtest quantitatif
Affiche les résultats et courbes de capitaux des stratégies petites capitalisations selon différentes règles et différents mois.

![Backtest quantitatif](docs/screenshots/04-backtest.png)

### Backtest de stratégies (style JoinQuant)
Écrivez une stratégie Python à gauche, cliquez sur Exécuter et consultez à droite les indicateurs, la courbe de capitaux, le drawdown, les transactions et les journaux.

![Backtest de stratégies](docs/screenshots/05-strategy.png)

### Vue mobile
Les pages s’adaptent aux écrans étroits. Vous pouvez ouvrir le tableau de bord depuis le navigateur du téléphone sur le même Wi-Fi.

<img src="docs/screenshots/06-mobile.png" width="280" alt="Vue mobile" />

## Fonctionnalités

- K-line quotidien du CSI 1000, CSI 300 / CSI 500 et flux de capitaux des ETF de style
- Sentiment de marché, positions de l’équipe nationale, indicateurs de bulle Chine / États-Unis, taux et inflation mondiaux
- Univers des anomalies petites capitalisations et détail des candidats
- Contrôle technique en 7 dimensions pour les candidats, avec résumé IA optionnel
- Résultats agrégés des backtests de stratégies d’anomalies petites capitalisations
- Écrire des stratégies Python dans le navigateur et les backtester avec des données locales
- Portefeuille de démonstration local (modifiable et enregistrable)

## Pages

| Page | URL | Contenu |
|------|-----|---------|
| Marché | `/` | K-line quotidien CSI 1000, moyennes mobiles, flux de style (proxy ETF) |
| Sentiment | `/sentiment.html` | Limite haute/basse, volume, marge, etc. |
| Équipe nationale | `/national.html` | Variations des positions des ETF de l’équipe nationale |
| Indices mondiaux | `/global.html` | CSI 1000 / CSI 300 / CSI 500 / Hang Seng / Nasdaq |
| Bulle | `/bubble.html` | Indicateurs de bulle Chine / États-Unis |
| Taux et inflation | `/macro.html` | Indicateurs macro mondiaux de taux et d’inflation |
| Anomalies petites cap | `/smallcap.html` | Anomalies et signaux candidats sur petites capitalisations |
| Contrôle des facteurs | `/factor.html` | Contrôle technique en 7 dimensions + résumé IA |
| Backtest quantitatif | `/backtest.html` | Comparaison de plusieurs stratégies petites capitalisations |
| Backtest de stratégies | `/strategy.html` | Éditeur Python type JoinQuant et backtest local |
| Portefeuille | `/portfolio.html` | Portefeuille de démonstration multi-canal (JSON local, modifiable) |

## Démarrage rapide

Prérequis : Python 3.7+ (le noyau de contrôle des facteurs nécessite Python 3.10+).

```bash
python -m pip install -r backend/requirements.txt
python backend/app.py
```

Sous Windows, vous pouvez aussi double-cliquer sur `start.bat`. Ouvrez dans le navigateur :

- Accueil : <http://127.0.0.1:8765/>
- Backtest de stratégies : <http://127.0.0.1:8765/strategy.html>

> N’ouvrez pas les fichiers HTML directement en `file://` ; passez par le serveur local.

Pour le téléphone : connectez-le au même Wi-Fi et ouvrez l’adresse LAN affichée dans le journal de démarrage. Si le pare-feu Windows demande une autorisation au démarrage, autorisez « Réseau privé ».

## Synchronisation des données

Cliquez sur le bouton « Synchroniser les données » en haut à droite de n’importe quelle page pour mettre à jour tout le tableau de bord. Les données quotidiennes de marché, flux de style, sentiment, équipe nationale, indices mondiaux, bulle, taux et inflation, anomalies petites capitalisations et contrôle des facteurs sont mis à jour. En cas d’échec d’une source, les autres modules continuent de fonctionner et conservent leurs dernières données.

> Certaines sources nécessitent Futu OpenD lancé localement (par défaut `127.0.0.1:11111`). Sans OpenD, ces modules signalent une erreur, mais les autres données restent consultables normalement.

Scripts individuels :

```bash
python backend/fetch_csi2000.py      # K-line quotidien de l’indice
python backend/fetch_style_flow.py   # Flux de capitaux des ETF de style
```

## Contrôle des facteurs

Page : <http://127.0.0.1:8765/factor.html>

Vérifie chaque action candidate issue des anomalies petites capitalisations sur sept dimensions techniques : structure de tendance, contraction de volatilité, force de tendance, surachat/survente, relation volume-prix, risque de position et amplitude de volatilité. Le noyau de calcul provient de [daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis).

Le noyau tiers doit être placé un niveau au-dessus du tableau de bord dans `vendor/daily_stock_analysis` :

```bash
git clone https://github.com/ZhuLinsen/daily_stock_analysis.git ../vendor/daily_stock_analysis
```

Le noyau dépend de `pydantic v2`, il faut donc Python 3.10+. Vous pouvez l’indiquer manuellement :

```bash
set FACTOR_PYTHON=C:\path\to\python.exe
```

Générer les données :

```bash
python fetch_factor_panel.py                # Top 20 candidats par défaut
python fetch_factor_panel.py --top 5        # Indiquer le nombre
python fetch_factor_panel.py --no-refresh   # Cache local uniquement
```

Résumé IA : dans « AI配置 » en haut de page, renseignez Base URL / Model / API Key. La configuration est enregistrée dans `backend/ai_config.json` (ignoré par gitignore, non envoyé). Les résultats IA sont mis en cache dans `backend/data/factor_ai_review.json`.

## Backtest quantitatif

Page : <http://127.0.0.1:8765/backtest.html>

Agrège les résultats de backtest générés localement pour les stratégies d’anomalies petites capitalisations : test d’octobre avec plusieurs règles, rolling out-of-sample mensuel, grille de gate de régime et timing par moyenne mobile inter-marchés. Les scripts de backtest sont longs et ne sont pas inclus dans la synchronisation automatique.

Hypothèses de coûts : commission 0,025 % (minimum 5 CNY), taxe de timbre à la vente 0,05 %, frais de transfert 0,001 % des deux côtés, slippage 0,05 % des deux côtés ; T+1, pas d’achat en limite haute sur une seule file ni de vente en limite basse.

## Backtest de stratégies (style JoinQuant)

Page : <http://127.0.0.1:8765/strategy.html>

Écrivez des stratégies Python dans le navigateur et backtestez-les avec les données quotidiennes locales (`backend/strategy_engine.py` + `backend/strategy_runner.py`, sous-processus indépendant par exécution, timeout 120 s).

- Callbacks : `initialize`, `before_trading_start`, `handle_data`, `after_trading_end`
- Ordres : `order` / `order_value` / `order_target` / `order_target_value` / `order_target_percent`
- Données : `attribute_history`, `get_history`, `get_price`, `get_all_securities`, `set_benchmark`
- Règles : lots de 100 actions, T+1, pas d’exécution en limite haute/basse à une seule file ni en suspension ; les ordres passés après la clôture sont exécutés à l’ouverture suivante (avec slippage)
- Historique des exécutions dans `backend/data/strategy_runs.json` (ignoré par gitignore)
- Le code de stratégie s’exécute directement dans un sous-processus Python local (sans sandbox) ; n’exécutez que du code de confiance

## Portefeuille de démonstration

La page Portefeuille lit `backend/data/portfolio_demo.json`. Ce sont des données de démonstration, pas des positions réelles. Vous pouvez modifier le fichier ou le changer dans la page puis enregistrer.

## FAQ

- **La synchronisation échoue ?** C’est souvent parce que Futu OpenD n’est pas lancé. Les autres modules se mettent à jour quand même ; lancez OpenD puis resynchronisez.
- **Pourquoi le contrôle des facteurs demande-t-il Python 3.10+ ?** Le noyau dépend de `pydantic v2` ; indiquez un interpréteur 3.10+.
- **L’API Key et l’historique de backtest sont-ils envoyés ?** Non. `ai_config.json`, `factor_ai_review.json` et `strategy_runs.json` sont dans `.gitignore`.
- **Peut-on ouvrir le HTML directement ?** Non ; démarrez d’abord le serveur local.

## Technologies et confidentialité

- Backend : Python + FastAPI + Uvicorn ; scripts de données avec pandas / numpy / requests
- Frontend : HTML5 + CSS3 + JavaScript natif + ECharts
- Local uniquement (non envoyé) : `backend/ai_config.json`, `backend/data/factor_ai_review.json`, `backend/data/strategy_runs.json`, `backend/Kronos/`, `backend/data/factor_research/`

## Avertissement

Ce projet est uniquement destiné à l’apprentissage personnel, à la recherche et à l’affichage local de données. Toutes les données de marché, backtests et sorties IA reposent sur des données historiques ou des hypothèses simulées et ne constituent pas un conseil en investissement. L’utilisation se fait sous votre responsabilité.
