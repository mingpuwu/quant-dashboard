# 데이터 대시보드 · 로컬 퀀트 모니터링 보드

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
    <a href="README.md">简体中文</a> · <a href="README.en.md">English</a> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <b>한국어</b> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.ar.md">العربية</a> · <a href="README.hi.md">हिन्दी</a> · <a href="README.it.md">Italiano</a>
  </div>
</div>

내 컴퓨터에서 실행되는 주식 데이터 대시보드입니다. 브라우저만 열면 시세, 시장 심리, 국가대표팀 보유 현황, 거시 지표, 소형주 이상 변동, 팩터 점검, 백테스트 결과 등을 볼 수 있고, 웹페이지에서 직접 Python 전략을 작성해 백테스트할 수도 있습니다.

모든 데이터는 로컬 파일에 저장되며 계정 가입이나 클라우드 서비스가 필요하지 않습니다.

> 이 프로젝트는 개인 학습·연구용이며 투자 권유가 아닙니다.

## 목차

- [화면 미리보기](#화면-미리보기)
- [주요 기능](#주요-기능)
- [페이지 목록](#페이지-목록)
- [빠른 시작](#빠른-시작)
- [데이터 동기화](#데이터-동기화)
- [팩터 점검](#팩터-점검)
- [퀀트 백테스트](#퀀트-백테스트)
- [전략 백테스트 (JoinQuant 스타일)](#전략-백테스트-joinquant-스타일)
- [데모 포트폴리오](#데모-포트폴리오)
- [FAQ](#faq)
- [기술 스택 및 개인정보](#기술-스택-및-개인정보)
- [면책 조항](#면책-조항)

## 화면 미리보기

스크린샷의 시세와 백테스트 결과는 예시이며, 실제 데이터는 로컬 동기화 결과에 따라 달라집니다.

### 시장 개요
중증1000 일봉, 후선300 / 중증500 비교, 스타일 ETF 자금 흐름.

![시장 개요](docs/screenshots/01-home.png)

### 소형주 이상 변동
소형주를 선별하고 모델이 예측한 후보 종목과 상세 정보를 보여줍니다.

![소형주 이상 변동](docs/screenshots/02-smallcap.png)

### 팩터 점검
후보 종목별 기술적 점검을 수행하고, AI 요약도 생성할 수 있습니다.

![팩터 점검](docs/screenshots/03-factor.png)

### 퀀트 백테스트
소형주 전략의 규칙별·월별 백테스트 결과와 자산 곡선을 보여줍니다.

![퀀트 백테스트](docs/screenshots/04-backtest.png)

### 전략 백테스트 (JoinQuant 스타일)
왼쪽에서 Python 전략을 작성하고 실행하면 오른쪽에 수익 지표, 자산 곡선, 낙폭, 체결 내역, 로그가 표시됩니다.

![전략 백테스트](docs/screenshots/05-strategy.png)

### 모바일 화면
좁은 스마트폰 화면에도 맞춰져 있습니다. 같은 Wi-Fi에서 휴대폰 브라우저로 열 수 있습니다.

<img src="docs/screenshots/06-mobile.png" width="280" alt="모바일 화면" />

## 주요 기능

- 중증1000 일봉, 후선300 / 중증500, 스타일 ETF 자금 흐름 확인
- 시장 심리, 국가대표팀 ETF 보유, 중국/미국 버블 지표, 글로벌 금리·인플레이션
- 소형주 이상 변동 유니버스와 후보 종목 상세
- 후보 종목 7개 차원 기술적 점검 + 선택적 LLM AI 요약
- 소형주 이상 변동 전략의 다양한 백테스트 결과
- 브라우저에서 Python 전략을 작성하고 로컬 데이터로 백테스트
- 로컬 데모 포트폴리오(편집·저장 가능)

## 페이지 목록

| 페이지 | 주소 | 내용 |
|--------|------|------|
| 시장 | `/` | 중증1000 일봉, 이동평균, 스타일 자금(ETF 대용) |
| 심리 | `/sentiment.html` | 상한가/하한가, 거래대금, 신용거래 등 |
| 국가대표팀 | `/national.html` | 국가대표팀 ETF 보유 변화 |
| 글로벌 지수 | `/global.html` | 중증1000 / 후선300 / 중증500 / 항셍 / 나스닥 |
| 버블 | `/bubble.html` | 중국/미국 버블 지표 |
| 금리·인플레이션 | `/macro.html` | 글로벌 거시 금리·인플레이션 지표 |
| 소형주 이상 변동 | `/smallcap.html` | 소형주 이상 변동과 후보 신호 |
| 팩터 점검 | `/factor.html` | 7개 차원 기술적 점검 + AI 요약 |
| 퀀트 백테스트 | `/backtest.html` | 소형주 이상 변동 전략 다중 비교 |
| 전략 백테스트 | `/strategy.html` | JoinQuant 스타일 Python 에디터와 로컬 백테스트 |
| 포트폴리오 | `/portfolio.html` | 다채널 데모 보유(로컬 JSON, 편집 가능) |

## 빠른 시작

요구 환경: Python 3.7 이상(팩터 점검 커널은 Python 3.10 이상 필요).

```bash
python -m pip install -r backend/requirements.txt
python backend/app.py
```

Windows에서는 `start.bat`을 더블클릭해도 됩니다. 브라우저 접속:

- 홈: <http://127.0.0.1:8765/>
- 전략 백테스트: <http://127.0.0.1:8765/strategy.html>

> HTML을 `file://`로 직접 열지 말고 반드시 로컬 서버를 통해 접속하세요.

휴대폰은 같은 Wi-Fi에 연결한 뒤 시작 로그에 표시된 LAN 주소를 브라우저로 엽니다. 처음 실행 시 Windows 방화벽 창이 뜨면 "개인 네트워크"를 허용하세요.

## 데이터 동기화

각 페이지 오른쪽 위의 "데이터 동기화" 버튼을 누르면 전체 데이터가 갱신됩니다. 시장 일봉, 스타일 자금, 심리, 국가대표팀, 글로벌 지수, 버블, 금리·인플레이션, 소형주 이상 변동, 팩터 점검이 포함됩니다. 일부 데이터 소스가 실패해도 다른 모듈은 계속 갱신됩니다.

> 일부 데이터는 로컬 Futu OpenD(기본 `127.0.0.1:11111`)가 필요합니다. 실행되지 않으면 해당 모듈은 실패를 표시하지만 다른 데이터는 정상적으로 볼 수 있습니다.

개별 스크립트:

```bash
python backend/fetch_csi2000.py      # 지수 일봉
python backend/fetch_style_flow.py   # 스타일 ETF 자금
```

## 팩터 점검

페이지: <http://127.0.0.1:8765/factor.html>

소형주 이상 변동 후보 종목을 추세 구조 / 변동성 수렴 / 추세 강도 / 과매수·과매도 / 거래량-가격 / 위치 리스크 / 변동 폭의 7개 차원으로 기술적 점검합니다. 계산 커널은 [daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis)에서 가져옵니다.

서드파티 커널은 대시보드 한 단계 상위의 `vendor/daily_stock_analysis`에 배치하세요:

```bash
git clone https://github.com/ZhuLinsen/daily_stock_analysis.git ../vendor/daily_stock_analysis
```

커널은 `pydantic v2`에 의존하므로 Python 3.10 이상이 필요합니다. 수동 지정:

```bash
set FACTOR_PYTHON=C:\path\to\python.exe
```

데이터 생성:

```bash
python fetch_factor_panel.py                # 기본 상위 20개 후보
python fetch_factor_panel.py --top 5        # 개수 지정
python fetch_factor_panel.py --no-refresh   # 로컬 캐시만 사용
```

AI 요약: 페이지 헤더의 "AI配置"에서 Base URL / Model / API Key를 입력합니다. 설정은 `backend/ai_config.json`에 저장되며 gitignore 대상으로 업로드되지 않습니다. AI 결과는 `backend/data/factor_ai_review.json`에 캐시됩니다.

## 퀀트 백테스트

페이지: <http://127.0.0.1:8765/backtest.html>

로컬에서 생성된 소형주 이상 변동 전략 백테스트 결과를 모아서 보여줍니다. 10월 실측 다중 비교, 월별 롤링 표본 외 테스트, 스타일 게이트 그리드, 크로스 마켓 이동평균 타이밍 등이 포함됩니다. 백테스트 스크립트는 시간이 오래 걸려 자동 동기화에 포함되지 않습니다.

수수료 가정: 수수료 0.025%(최저 5위안), 매도 인지세 0.05%, 명의변경료 0.001% 양방향, 슬리피지 0.05% 양방향. T+1, 일자 상한가 매수 불가, 하한가 매도 불가.

## 전략 백테스트 (JoinQuant 스타일)

페이지: <http://127.0.0.1:8765/strategy.html>

브라우저에서 Python 전략을 작성하고 로컬 일봉 데이터로 백테스트합니다(`backend/strategy_engine.py` + `backend/strategy_runner.py`, 실행마다 별도 서브프로세스, 120초 타임아웃).

- 콜백: `initialize`, `before_trading_start`, `handle_data`, `after_trading_end`
- 주문: `order` / `order_value` / `order_target` / `order_target_value` / `order_target_percent`
- 데이터: `attribute_history`, `get_history`, `get_price`, `get_all_securities`, `set_benchmark`
- 규칙: 100주 단위, T+1, 상한가/하한가·거래정지 시 체결 불가. 장 마감 후 주문은 다음 거래일 시가에 체결(슬리피지 포함)
- 실행 기록은 `backend/data/strategy_runs.json`에 저장( gitignore 대상 )
- 전략 코드는 로컬 Python 서브프로세스에서 직접 실행됩니다(샌드박스 아님). 신뢰하는 코드만 실행하세요

## 데모 포트폴리오

포트폴리오 페이지는 `backend/data/portfolio_demo.json`을 읽습니다. 실제 보유가 아닌 데모 데이터이며, 파일을 편집하거나 페이지에서 수정 후 저장할 수 있습니다.

## FAQ

- **동기화가 실패하나요?** 대부분 Futu OpenD가 실행 중이지 않기 때문입니다. 다른 모듈은 계속 갱신되며, OpenD 실행 후 다시 동기화하면 됩니다.
- **팩터 점검에 Python 3.10+가 필요한 이유?** 커널이 `pydantic v2`에 의존하기 때문입니다. 3.10+ 인터프리터를 지정하세요.
- **API Key와 실행 기록이 업로드되나요?** 아니요. `ai_config.json`, `factor_ai_review.json`, `strategy_runs.json` 모두 gitignore 대상입니다.
- **HTML을 직접 열 수 있나요?** 아니요. 먼저 로컬 서버를 실행하세요.

## 기술 스택 및 개인정보

- 백엔드: Python + FastAPI + Uvicorn, 데이터 스크립트는 pandas / numpy / requests
- 프런트엔드: HTML5 + CSS3 + 바닐라 JavaScript + ECharts
- 로컬 전용(업로드 제외): `backend/ai_config.json`, `backend/data/factor_ai_review.json`, `backend/data/strategy_runs.json`, `backend/Kronos/`, `backend/data/factor_research/`

## 면책 조항

이 프로젝트는 개인 학습, 연구 및 로컬 데이터 표시용입니다. 모든 시세, 백테스트, AI 출력은 과거 데이터 또는 시뮬레이션 가정에 기반하며 투자 권유가 아닙니다. 본 프로젝트 사용으로 발생하는 모든 결과의 책임은 사용자에게 있습니다.
