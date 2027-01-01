#!/usr/bin/env python3
"""数据看板：JSON 接口 + 托管 frontend/。

用法：
    python backend/app.py          # 默认 8765 端口
    python backend/app.py 9000     # 指定端口
启动后本地访问 http://127.0.0.1:8765/
同一 Wi-Fi 下的手机访问 http://<本机局域网IP>:8765/（启动时会打印地址）
"""

from __future__ import annotations

import asyncio
import csv
import importlib.util
import json
import math
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

BACKEND = Path(__file__).resolve().parent
FRONTEND = BACKEND.parent / "frontend"
DATA_DIR = BACKEND / "data"

KLINE_CSV = DATA_DIR / "SH.000852_daily.csv"
KLINE_PEERS = (
    ("SH.000300", "沪深300", DATA_DIR / "SH.000300_daily.csv"),
    ("SH.000905", "中证500", DATA_DIR / "SH.000905_daily.csv"),
)
FLOW_CSV = DATA_DIR / "style_etf_flow_daily.csv"
PORTFOLIO_JSON = DATA_DIR / "portfolio_demo.json"
SENTIMENT_JSON = DATA_DIR / "sentiment_panel.json"
NATIONAL_JSON = DATA_DIR / "national_team_panel.json"
BUBBLE_JSON = DATA_DIR / "bubble_panel.json"
BUBBLE_US_JSON = DATA_DIR / "bubble_panel_us.json"
GLOBAL_MACRO_JSON = DATA_DIR / "global_macro_panel.json"
SMALLCAP_JSON = DATA_DIR / "smallcap_anomaly_panel.json"
SMALLCAP_KLINE_CACHE = DATA_DIR / "smallcap_kline_cache.json"
FACTOR_JSON = DATA_DIR / "factor_panel.json"
BACKTEST_OCTOBER_JSON = DATA_DIR / "smallcap_backtest_202610.json"
BACKTEST_MONTHLY_JSON = DATA_DIR / "smallcap_backtest_monthly.json"
BACKTEST_GRID_JSON = DATA_DIR / "smallcap_regime_grid.json"
BACKTEST_RELATIVE_JSON = DATA_DIR / "smallcap_regime_relative.json"
CROSS_MARKET_JSON = DATA_DIR / "research_strategy_clean.json"
STRATEGY_RUNS_JSON = DATA_DIR / "strategy_runs.json"
STRATEGY_RUNNER = BACKEND / "strategy_runner.py"
STRATEGY_MAX_RUNS = 12
STRATEGY_TIMEOUT_SEC = 120
STRATEGY_INDICES = (
    ("SH.000852", "中证1000"),
    ("SH.000300", "沪深300"),
    ("SH.000905", "中证500"),
    ("HK.HSI", "恒生指数"),
    ("US.IXIC", "纳斯达克"),
)
AI_CONFIG = BACKEND / "ai_config.json"
AI_REVIEW_JSON = DATA_DIR / "factor_ai_review.json"
AI_HTTP_TIMEOUT_SEC = 120

KLINE_FIELDS = ("time", "open", "high", "low", "close", "volume")
FLOW_REQUIRED = ("date", "bucket", "code", "main_in_flow")
FLOW_FIELDS = ("main_in_flow", "in_flow", "mid_in_flow", "sml_in_flow")
INDICES = {
    "IXIC": ("US.IXIC", DATA_DIR / "US.IXIC_daily.csv"),
    "HSI": ("HK.HSI", DATA_DIR / "HK.HSI_daily.csv"),
    "HS300": ("SH.000300", DATA_DIR / "SH.000300_daily.csv"),
}

FACTOR_SCRIPT = "fetch_factor_panel.py"
SMALLCAP_SCRIPT = "fetch_smallcap_anomaly.py"
# 每个任务只发布自己的产物。持仓是本地编辑数据，不在采集范围内。
BASE_TASKS = (
    ("市场日线", "fetch_csi2000.py", (KLINE_CSV.name,)),
    ("风格资金", "fetch_style_flow.py", (FLOW_CSV.name,)),
    ("市场情绪", "fetch_sentiment.py", (SENTIMENT_JSON.name, "sentiment_index_daily.csv", "sentiment_margin_daily.csv")),
)
DOMESTIC_TASKS = (
    ("国家队", "fetch_national_team.py", (NATIONAL_JSON.name, "national_team_csi500.csv", "national_team_shares.csv", "national_team_cache.json")),
    ("小盘异动", SMALLCAP_SCRIPT, (SMALLCAP_JSON.name, "smallcap_kline_cache.json", "smallcap_universe_cache.json")),
    ("因子体检", FACTOR_SCRIPT, (FACTOR_JSON.name,)),
)
GLOBAL_TASKS = (
    ("全球指数", "fetch_global_indices.py", ("US.IXIC_daily.csv", "HK.HSI_daily.csv", "SH.000300_daily.csv", "SH.000905_daily.csv")),
    ("泡沫", "fetch_bubble.py", (BUBBLE_JSON.name, BUBBLE_US_JSON.name)),
    ("利率通胀", "fetch_global_macro.py", (GLOBAL_MACRO_JSON.name,)),
)
OPEND_SCRIPTS = {task[1] for task in BASE_TASKS} | {"fetch_national_team.py"}
# 因子体检依赖 vendored daily_stock_analysis（pydantic v2 / typing.Literal），
# 必须跑在 3.10+ 解释器上，不能用本进程的 sys.executable。
FACTOR_PYTHON_ENV = "FACTOR_PYTHON"
FACTOR_PYTHON_CANDIDATES = (
    os.environ.get(FACTOR_PYTHON_ENV, ""),
    sys.executable if sys.version_info >= (3, 10) else "",
    str(Path.home() / "anaconda3" / "envs" / "ct-env" / "python.exe"),
    str(Path.home() / "anaconda3" / "envs" / "ct-env" / "bin" / "python"),
    "python3.13",
    "python3.12",
    "python3.11",
    "python3.10",
)
SYNC_TIMEOUT_SEC = 900
OPEND_HOST = "127.0.0.1"
OPEND_PORT = 11111
AUTO_SYNC_INTERVAL_SEC = 3600
PROBE_LOOKBACK_DAYS = 15
PROBE_CODE = "SH.000852"
PROBE_FLOW_CODE = "SH.510300"

sync_lock = threading.Lock()
sync_state = {"running": False, "last": None}
strategy_run_lock = threading.Lock()
strategy_meta_cache = {"mtime": None, "meta": None}


class Json(JSONResponse):
    def render(self, content) -> bytes:
        return json.dumps(content, ensure_ascii=False, allow_nan=False).encode("utf-8")


class ApiError(Exception):
    def __init__(self, status: int, error: str) -> None:
        self.status = status
        self.error = error


def parse_num(raw, empty_zero=False):
    text = "" if raw is None else str(raw).strip()
    if text == "":
        return 0 if empty_zero else None
    try:
        value = float(text)
    except ValueError:
        return None
    if not math.isfinite(value):
        return None
    return value


def read_csv_rows(path: Path):
    if not path.is_file():
        raise ApiError(404, "缺少 " + path.name)
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            header = reader.fieldnames or []
            rows = list(reader)
    except OSError as exc:
        raise ApiError(500, "无法读取 {0}: {1}".format(path.name, exc))
    return header, rows


def require_fields(header, required):
    for key in required:
        if key not in header:
            raise ApiError(500, "CSV 表头缺少字段: " + key)


def read_bars(path: Path):
    header, rows = read_csv_rows(path)
    require_fields(header, KLINE_FIELDS)
    bars = []
    for row in rows:
        time = str(row.get("time") or "").strip()[:10]
        if not time:
            continue
        bars.append(
            {
                "time": time,
                "open": parse_num(row.get("open")),
                "high": parse_num(row.get("high")),
                "low": parse_num(row.get("low")),
                "close": parse_num(row.get("close")),
                "volume": parse_num(row.get("volume"), empty_zero=True),
            }
        )
    return bars


def read_flow_rows(path: Path):
    header, rows = read_csv_rows(path)
    require_fields(header, FLOW_REQUIRED)
    parsed = []
    for row in rows:
        day = str(row.get("date") or "").strip()[:10]
        if not day:
            continue
        item = {
            "date": day,
            "bucket": str(row.get("bucket") or "").strip(),
            "code": str(row.get("code") or "").strip(),
        }
        for key in FLOW_FIELDS:
            item[key] = parse_num(row.get(key)) if key in header else None
        parsed.append(item)
    return parsed


def read_json_file(path: Path):
    if not path.is_file():
        raise ApiError(404, "缺少 " + path.name)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ApiError(500, "无法读取 {0}: {1}".format(path.name, exc))
    except json.JSONDecodeError as exc:
        raise ApiError(500, "无法解析 {0}: {1}".format(path.name, exc))


def opend_reachable() -> bool:
    try:
        with socket.create_connection((OPEND_HOST, OPEND_PORT), timeout=3):
            return True
    except OSError:
        return False


def run_script(script, workdir):
    python = sys.executable
    if script in ("fetch_bubble.py", "fetch_global_macro.py"):
        # 直接启动安装 AKShare 的解释器，超时时不会遗留转发脚本的子进程。
        hkquant = Path.home() / "anaconda3" / "envs" / "hkquant" / "python.exe"
        if hkquant.is_file() and not importlib.util.find_spec("akshare"):
            python = str(hkquant)
    if script == FACTOR_SCRIPT:
        python, log = resolve_factor_python()
        if not python:
            print(log)
            raise RuntimeError("请将 FACTOR_PYTHON 指向安装了 pydantic v2 的 Python 3.10+")
    env = dict(os.environ, PYTHONIOENCODING="utf-8", TQDM_DISABLE="1", DASHBOARD_DATA_DIR=str(workdir))
    if script in (SMALLCAP_SCRIPT, "fetch_global_indices.py") and not opend_reachable():
        env["DASHBOARD_SKIP_OPEND"] = "1"
    # Qoder 的临时代理端口会变化，长驻后端不能把旧代理继承给同步脚本。
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        env.pop(key, None)
    proc = subprocess.run(
        [python, str(BACKEND / script)],
        cwd=str(BACKEND),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=SYNC_TIMEOUT_SEC,
    )
    output = ((proc.stdout or "") + (proc.stderr or "")).strip()
    return proc.returncode, output


def resolve_factor_python():
    """找到能跑因子内核的 3.10+ 解释器；找不到返回 (None, 探测日志)。"""
    logs = []
    for candidate in FACTOR_PYTHON_CANDIDATES:
        if not candidate:
            continue
        try:
            proc = subprocess.run(
                [
                    candidate,
                    "-c",
                    "import sys,pydantic;"
                    "sys.exit(0 if sys.version_info>=(3,10) and pydantic.VERSION[0]=='2' else 1)",
                ],
                capture_output=True,
                text=True,
                timeout=20,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            logs.append("{0}: {1}".format(candidate, exc))
            continue
        if proc.returncode == 0:
            return candidate, ""
        logs.append("{0}: 版本或 pydantic 不满足 3.10+ / v2".format(candidate))
    return None, "\n".join(logs)


def csv_last_row(path: Path):
    if not path.is_file() or path.stat().st_size == 0:
        return None
    last = None
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if any(str(value or "").strip() for value in row.values()):
                last = row
    return last


def _num_changed(left, right):
    a = parse_num(left)
    b = parse_num(right)
    if a is None or b is None:
        return a != b
    return abs(a - b) > 1e-6


def bar_is_newer(local_time, local_close, local_volume, remote_time, remote_close, remote_volume):
    """远端日期更新，或同一天的收盘、成交量变了，都算有新数据。"""
    if not remote_time:
        return False
    if not local_time or remote_time > local_time:
        return True
    if remote_time < local_time:
        return False
    return _num_changed(local_close, remote_close) or _num_changed(local_volume, remote_volume)


def _probe_window():
    end = date.today().isoformat()
    start = (date.today() - timedelta(days=PROBE_LOOKBACK_DAYS)).isoformat()
    return start, end


def probe_kline_newer():
    from futu import AuType, KLType, OpenQuoteContext, RET_OK

    start, end = _probe_window()
    ctx = OpenQuoteContext(host=OPEND_HOST, port=OPEND_PORT)
    try:
        ret, data, _page = ctx.request_history_kline(
            PROBE_CODE,
            start=start,
            end=end,
            ktype=KLType.K_DAY,
            autype=AuType.NONE,
            max_count=PROBE_LOOKBACK_DAYS + 5,
        )
    finally:
        ctx.close()
    if ret != RET_OK or data is None or len(data) == 0:
        raise RuntimeError("K线检查失败: {0}".format(data))
    row = data.iloc[-1]
    remote_time = str(row.get("time_key", "")).strip()[:10]
    local = csv_last_row(KLINE_CSV)
    local_time = str((local or {}).get("time") or "").strip()[:10]
    if bar_is_newer(
        local_time,
        None if local is None else local.get("close"),
        None if local is None else local.get("volume"),
        remote_time,
        row.get("close"),
        row.get("volume"),
    ):
        return "中证1000 {0} → {1}".format(local_time or "无", remote_time)
    return ""


def probe_flow_newer():
    from futu import OpenQuoteContext, PeriodType, RET_OK

    start, end = _probe_window()
    ctx = OpenQuoteContext(host=OPEND_HOST, port=OPEND_PORT)
    try:
        ret, data = ctx.get_capital_flow(PROBE_FLOW_CODE, period_type=PeriodType.DAY, start=start, end=end)
    finally:
        ctx.close()
    if ret != RET_OK or data is None or len(data) == 0:
        raise RuntimeError("资金检查失败: {0}".format(data))
    row = data.iloc[-1]
    remote_time = str(row.get("capital_flow_item_time", "")).strip()[:10]
    local_row = None
    if FLOW_CSV.is_file():
        with FLOW_CSV.open("r", encoding="utf-8-sig", newline="") as handle:
            for item in csv.DictReader(handle):
                if str(item.get("code") or "").strip() == PROBE_FLOW_CODE:
                    local_row = item
    local_time = str((local_row or {}).get("date") or "").strip()[:10]
    if bar_is_newer(
        local_time,
        None if local_row is None else local_row.get("main_in_flow"),
        0,
        remote_time,
        row.get("main_in_flow"),
        0,
    ):
        return "风格资金 {0} → {1}".format(local_time or "无", remote_time)
    return ""


def probe_index_newer(key, tx_symbol, path: Path):
    import fetch_global_indices as global_indices

    start, end = _probe_window()
    bars = global_indices.fetch_tx_range(tx_symbol, start, end)
    if not bars:
        return ""
    remote = sorted(bars, key=lambda item: item["time"])[-1]
    local = csv_last_row(path)
    local_time = str((local or {}).get("time") or "").strip()[:10]
    if bar_is_newer(
        local_time,
        None if local is None else local.get("close"),
        None if local is None else local.get("volume"),
        remote["time"],
        remote["close"],
        remote["volume"],
    ):
        return "{0} {1} → {2}".format(key, local_time or "无", remote["time"])
    return ""


def newer_data_reasons():
    """返回需要同步的原因。检查失败的项目跳过，不因此触发全量同步。"""
    reasons = []
    if opend_reachable():
        for probe in (probe_kline_newer, probe_flow_newer):
            try:
                reason = probe()
            except Exception as exc:
                print("自动同步检查失败: {0}".format(exc))
                continue
            if reason:
                reasons.append(reason)
    else:
        print("自动同步检查：OpenD 未连接，跳过 K 线和资金")
    index_files = (
        ("IXIC", "us.IXIC", DATA_DIR / "US.IXIC_daily.csv"),
        ("HSI", "hkHSI", DATA_DIR / "HK.HSI_daily.csv"),
        ("HS300", "sh000300", DATA_DIR / "SH.000300_daily.csv"),
        ("CSI500", "sh000905", DATA_DIR / "SH.000905_daily.csv"),
    )
    for key, symbol, path in index_files:
        try:
            reason = probe_index_newer(key, symbol, path)
        except Exception as exc:
            print("自动同步检查失败 {0}: {1}".format(key, exc))
            continue
        if reason:
            reasons.append(reason)
    return reasons


def run_tasks(tasks, workdir):
    errors = {}
    publish = []
    for name, script, files in tasks:
        if script == FACTOR_SCRIPT and "小盘异动" in errors:
            errors[name] = "小盘候选池未更新，保留上次体检"
            continue
        try:
            if script in OPEND_SCRIPTS and not opend_reachable():
                raise RuntimeError("未连接 OpenD，请检查 127.0.0.1:11111")
            print("同步中：{}".format(name), flush=True)
            code, output = run_script(script, workdir)
            transient = ("timeout", "timed out", "connection reset", "connection aborted",
                         "remotedisconnected", "502 bad gateway", "503 service", "请求频率", "连接超时")
            if code and any(msg in output.lower() for msg in transient):
                time.sleep(3)
                code, output = run_script(script, workdir)
            if code != 0:
                print(output[-1600:])
                raise RuntimeError(output.splitlines()[-1][:160] if output else "脚本退出码 {}".format(code))
            for filename in files:
                path = workdir / filename
                if filename == BUBBLE_US_JSON.name and not path.exists():
                    errors["美股泡沫"] = "未获取到新面板，保留上次数据"
                    continue
                if filename.endswith(".json"):
                    data = json.loads(path.read_text(encoding="utf-8"))
                    if not data or ("panel" in filename and not data.get("asof")):
                        raise ValueError(filename + " 数据不完整")
                elif not csv_last_row(path):
                    raise ValueError(filename + " 缺少数据")
            publish.extend(filename for filename in files if (workdir / filename).exists())
        except subprocess.TimeoutExpired:
            errors[name] = "数据源响应超时"
        except Exception as exc:
            errors[name] = str(exc)[:180]
        if name in errors:
            # 后续任务可以读取上次成功的输入，不能读到本次失败留下的半成品。
            for filename in files:
                restore_input(workdir, filename)
    return publish, errors


def restore_input(workdir, filename):
    source = DATA_DIR / filename
    target = workdir / filename
    if source.is_file():
        shutil.copy2(source, target)
    elif target.exists():
        target.unlink()


def perform_sync():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    # 采集期间继续提供上一批数据，所有任务结束后才逐文件原子替换。
    with tempfile.TemporaryDirectory(dir=str(DATA_DIR), prefix=".sync-") as tmp:
        workdir = Path(tmp)
        for _, _, files in BASE_TASKS + DOMESTIC_TASKS + GLOBAL_TASKS:
            for filename in files:
                if "panel" not in filename:
                    restore_input(workdir, filename)
        publish, errors = run_tasks(BASE_TASKS, workdir)
        # 情绪和基准日线就绪后，两组任务不再共享写入文件。
        with ThreadPoolExecutor(max_workers=2) as pool:
            for files, failures in pool.map(lambda tasks: run_tasks(tasks, workdir), (DOMESTIC_TASKS, GLOBAL_TASKS)):
                publish.extend(files)
                errors.update(failures)
        for filename in publish:
            try:
                (workdir / filename).replace(DATA_DIR / filename)
            except OSError as exc:
                errors[filename] = "发布失败：{}".format(exc)
        return errors


def sync_worker(label):
    try:
        errors = perform_sync()
    except Exception as exc:
        traceback.print_exc()
        errors = {"全站": str(exc)[:180]}
    result = {"id": uuid4().hex, "finished_at": datetime.now().isoformat(timespec="seconds"), "errors": errors}
    with sync_lock:
        sync_state.update(running=False, last=result)
    print("{}同步结束：{}".format(label, errors or "全部完成"), flush=True)


def start_sync(label):
    # 锁只保护任务登记和状态快照，长任务不会阻塞状态查询。重复请求复用同一批次。
    with sync_lock:
        if not sync_state["running"]:
            sync_state["running"] = True
            try:
                threading.Thread(target=sync_worker, args=(label,), name="sync-worker", daemon=True).start()
            except Exception:
                sync_state["running"] = False
                raise
        return sync_state.copy()


def auto_sync_loop():
    while True:
        time.sleep(AUTO_SYNC_INTERVAL_SEC)
        if sync_status()["running"]:
            continue
        try:
            reasons = newer_data_reasons()
        except Exception:
            print("定时检查失败:\n{0}".format(traceback.format_exc()))
            continue
        if not reasons:
            print("定时检查：没有更新的数据")
            continue
        print("定时检查：发现更新（{0}）".format("；".join(reasons)))
        start_sync("定时")


def start_auto_sync():
    start_sync("启动")
    thread = threading.Thread(target=auto_sync_loop, name="auto-sync", daemon=True)
    thread.start()


app = FastAPI(title="数据看板", default_response_class=Json)


@app.middleware("http")
async def no_store(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(ApiError)
async def handle_api_error(_request: Request, exc: ApiError):
    return Json(status_code=exc.status, content={"ok": False, "error": exc.error})


@app.get("/api/kline")
def get_kline():
    peers = []
    for code, name, path in KLINE_PEERS:
        peers.append({"code": code, "name": name, "bars": read_bars(path) if path.is_file() else []})
    return {"code": "SH.000852", "bars": read_bars(KLINE_CSV), "peers": peers}


@app.get("/api/style-flow")
def get_style_flow():
    return {"rows": read_flow_rows(FLOW_CSV)}


@app.get("/api/sentiment")
def get_sentiment():
    return read_json_file(SENTIMENT_JSON)


@app.get("/api/national-team")
def get_national_team():
    return read_json_file(NATIONAL_JSON)


@app.get("/api/bubble")
def get_bubble():
    return read_json_file(BUBBLE_JSON)


@app.get("/api/bubble-us")
def get_bubble_us():
    return read_json_file(BUBBLE_US_JSON)


@app.get("/api/global-macro")
def get_global_macro():
    return read_json_file(GLOBAL_MACRO_JSON)


@app.get("/api/smallcap-anomaly")
def get_smallcap_anomaly():
    return read_json_file(SMALLCAP_JSON)


@app.get("/api/factor-panel")
def get_factor_panel():
    return read_json_file(FACTOR_JSON)


def read_optional_json(path: Path):
    """可选的回测产物：缺失或损坏时返回 None，由页面提示该项无数据。"""
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def build_benchmark_curve(backtest):
    """把中证1000 日线收盘归一化成与方案净值同口径的基准权益曲线。"""
    curve = []
    for item in backtest.get("results") or []:
        curve = item.get("curve") or []
        if curve:
            break
    if not curve or not KLINE_CSV.is_file():
        return []
    start, end = curve[0].get("date"), curve[-1].get("date")
    if not start or not end:
        return []
    closes = {}
    for bar in read_bars(KLINE_CSV):
        if bar["time"] and bar["close"] and start <= bar["time"] <= end:
            closes[bar["time"]] = bar["close"]
    if not closes:
        return []
    initial = float(backtest.get("initial_capital") or 100000.0)
    base = closes[sorted(closes)[0]]
    last = base
    out = []
    for point in curve:
        day = point.get("date")
        if day in closes:
            last = closes[day]
        out.append({"date": day, "equity": round(initial * last / base, 2)})
    return out


@app.get("/api/backtest")
def get_backtest():
    october = read_json_file(BACKTEST_OCTOBER_JSON)
    return {
        "october": october,
        "monthly": read_optional_json(BACKTEST_MONTHLY_JSON),
        "regime_grid": read_optional_json(BACKTEST_GRID_JSON),
        "regime_relative": read_optional_json(BACKTEST_RELATIVE_JSON),
        "cross_market": read_optional_json(CROSS_MARKET_JSON),
        "benchmark": build_benchmark_curve(october),
    }


stock_kline_cache = {"path": None, "mtime": None, "bars": {}}
kline_cache_lock = threading.Lock()


def load_stock_kline_bars():
    """按文件 mtime 缓存 13MB 的个股日K字典，避免每次请求重复解析。"""
    path = SMALLCAP_KLINE_CACHE
    try:
        mtime = path.stat().st_mtime
    except OSError:
        raise ApiError(404, "缺少 " + path.name)
    with kline_cache_lock:
        if stock_kline_cache["path"] == path and stock_kline_cache["mtime"] == mtime:
            return stock_kline_cache["bars"]
    bars = read_json_file(path).get("bars") or {}
    with kline_cache_lock:
        stock_kline_cache.update(path=path, mtime=mtime, bars=bars)
    return bars


@app.get("/api/factor-kline/{code}")
def get_factor_kline(code: str):
    key = str(code or "").replace(".", "").lower()
    raw = load_stock_kline_bars().get(key) or []
    bars = []
    for row in raw:
        if not isinstance(row, (list, tuple)) or len(row) < 6:
            continue
        values = [parse_num(v) for v in row[1:6]]
        if any(v is None for v in values):
            continue
        bar_time = str(row[0] or "").strip()[:10]
        if not bar_time:
            continue
        bars.append(
            {
                "time": bar_time,
                "open": values[0],
                "close": values[1],
                "high": values[2],
                "low": values[3],
                "volume": values[4],
            }
        )
    if not bars:
        raise ApiError(404, "缺少 {0} 的日K缓存".format(code))
    return {"code": code, "bars": bars}


AI_SYSTEM_PROMPT = (
    "你是一名严谨的 A 股量化研究助理。只依据用户提供的本地因子体检数据做横向总结，"
    "不要编造未提供的消息面、基本面或财务数据；语气客观，避免绝对化的买卖表述，"
    "结论仅供研究参考，不构成投资建议。"
)

AI_PROMPT_VERSION = 2


def _read_ai_config_raw():
    if not AI_CONFIG.is_file():
        return {}
    try:
        raw = json.loads(AI_CONFIG.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _ai_key_hint(api_key: str) -> str:
    if not api_key:
        return ""
    tail = api_key[-4:] if len(api_key) > 8 else api_key[-2:]
    return "••••" + tail


def ai_config_public():
    raw = _read_ai_config_raw()
    api_key = str(raw.get("api_key") or "").strip()
    return {
        "base_url": str(raw.get("base_url") or "").strip(),
        "model": str(raw.get("model") or "").strip(),
        "has_api_key": bool(api_key),
        "api_key_hint": _ai_key_hint(api_key),
    }


def load_ai_config():
    if not AI_CONFIG.is_file():
        raise ApiError(400, "缺少 backend/ai_config.json，请先填写 base_url / api_key / model")
    try:
        raw = json.loads(AI_CONFIG.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ApiError(400, "ai_config.json 无法解析：{0}".format(exc))
    if not isinstance(raw, dict):
        raise ApiError(400, "ai_config.json 必须是 JSON 对象")
    config = {}
    for key in ("base_url", "api_key", "model"):
        value = str(raw.get(key) or "").strip()
        if not value:
            raise ApiError(400, "ai_config.json 缺少 " + key)
        config[key] = value
    return config


def _ai_num(value, digits=2):
    try:
        num = float(value)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(num):
        return "—"
    return ("{0:." + str(digits) + "f}").format(num)


def build_ai_review_prompt(panel):
    entries = panel.get("entries") or []
    summary = panel.get("summary") or {}
    state_zh = {"good": "正面", "neutral": "中性", "bad": "风险"}
    lines = [
        "以下是本地因子体检面板（数据截至 {0}）：候选 {1} 只，平均体检分 {2}，健康（≥70）{3} 只，偏弱（<45）{4} 只，"
        "其中 {1} 只均来自小市值异动候选池，面向未来 5 个交易日观察。".format(
            panel.get("asof") or "未知",
            summary.get("total", len(entries)),
            _ai_num(summary.get("avg_score"), 1),
            summary.get("strong", 0),
            summary.get("weak", 0),
        ),
        "",
    ]
    for idx, entry in enumerate(entries, 1):
        trend = entry.get("trend") or {}
        quant = entry.get("quant") or {}
        checks = "；".join(
            "{0}={1}({2})".format(
                c.get("name") or "",
                state_zh.get(c.get("state"), c.get("state") or ""),
                c.get("detail") or "",
            )
            for c in (entry.get("checks") or [])
        )
        factors = (
            "ADX {adx}；ATR% {atr}；VCP {vcp}；BOLL带宽% {boll}；KDJ_J {kdj}；RSI6 {rsi}；"
            "OBV {obv}；距60日高% {dist}；ROC20% {roc}；60日最大回撤% {dd}；Sharpe60 {sharpe}"
        ).format(
            adx=_ai_num(quant.get("adx_14"), 1),
            atr=_ai_num(quant.get("atr_pct"), 2),
            vcp=_ai_num(quant.get("vcp_contraction_ratio"), 2),
            boll=_ai_num(quant.get("boll_bandwidth_pct"), 2),
            kdj=_ai_num(quant.get("kdj_j"), 1),
            rsi=_ai_num(trend.get("rsi6"), 1),
            obv=quant.get("obv_trend") or "—",
            dist=_ai_num(quant.get("dist_from_high_60_pct"), 2),
            roc=_ai_num(quant.get("roc_20_pct"), 2),
            dd=_ai_num(quant.get("max_drawdown_60_pct"), 2),
            sharpe=_ai_num(quant.get("sharpe_60"), 2),
        )
        patterns = entry.get("patterns") or []
        pattern_txt = "、".join(str(p.get("pattern_id") or "形态") for p in patterns) if patterns else "无"
        reasons = " / ".join(str(r) for r in (trend.get("signal_reasons") or [])[:3]) or "无"
        risks = " / ".join(str(r) for r in (trend.get("risk_factors") or [])[:3]) or "无"
        lines.extend(
            [
                "[{0}] {1} {2} · {3}".format(idx, entry.get("name") or "", entry.get("std_code") or "", entry.get("industry") or "—"),
                "  体检分 {0} | 趋势分 {1} | 5日超额≥5%概率 {2}% | 均线结构 {3} | 现价 {4} 涨跌 {5}%".format(
                    entry.get("factor_score"),
                    trend.get("score"),
                    _ai_num(entry.get("prob"), 1),
                    trend.get("ma_alignment") or "—",
                    _ai_num(entry.get("price"), 2),
                    _ai_num(entry.get("pct_chg"), 2),
                ),
                "  七维：" + (checks or "无"),
                "  因子：" + factors,
                "  形态：" + pattern_txt,
                "  信号：" + reasons + "；风险：" + risks,
            ]
        )
    lines.extend(
        [
            "",
            "请输出中文纯文本（不要用 Markdown 表格），按以下结构分段：",
            "【整体总评】2-3 句概括候选池整体技术面状态与集中特征；",
            "【重点关注】以“接下来 5 个交易日更可能上涨”为明确筛选标准，挑选 3-5 只标的：优先趋势结构健康（均线多头/趋势分高、ADX 走强）、"
            "量价配合（OBV 向上、温和放量而非天量）、短期未严重超买或乖离过大（KDJ_J 过高、RSI6 偏高、距60日高过近且短期涨幅已大应降权或排除），"
            "并参考“5日超额≥5%概率”与体检分/趋势分综合排序；每条写：简称（代码）—看涨依据（结合七维/趋势/因子/5日超额≥5%概率）—主要风险与失效条件；"
            "对趋势强但短期过热者须注明“等回踩、不追高”，不要只按体检分或趋势分从高到低罗列；",
            "【主要风险】归纳候选池层面的共性风险（超买、乖离、波动过大、位置偏高等），并指出哪些标的会令上述判断失效；",
            "【操作节奏】给出仓位与节奏的原则性提醒，不要给出确定买卖点；",
            "结尾用一句话提示不构成投资建议。总长度控制在 600-900 字，语言精炼、可执行。",
        ]
    )
    return "\n".join(lines)


def request_ai_review(config, panel):
    url = config["base_url"].rstrip("/") + "/chat/completions"
    payload = {
        "model": config["model"],
        "messages": [
            {"role": "system", "content": AI_SYSTEM_PROMPT},
            {"role": "user", "content": build_ai_review_prompt(panel)},
        ],
        "temperature": 0.3,
        "stream": False,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + config["api_key"],
        },
        method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=AI_HTTP_TIMEOUT_SEC) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise ApiError(502, "大模型接口返回 {0}: {1}".format(exc.code, detail))
    except Exception as exc:  # noqa: BLE001 - 网络/超时/解析异常统一返回 502
        raise ApiError(502, "调用大模型失败：{0}".format(exc))
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise ApiError(502, "大模型返回格式异常")
    review = str(content or "").strip()
    if not review:
        raise ApiError(502, "大模型返回空结果")
    return review


@app.post("/api/factor-ai-review")
async def generate_factor_ai_review(request: Request):
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001 - 空 body 视为无附加参数
        body = {}
    refresh = bool(isinstance(body, dict) and body.get("refresh"))
    panel = read_json_file(FACTOR_JSON)
    signature = str(panel.get("updated_at") or panel.get("asof") or "")
    if not refresh and AI_REVIEW_JSON.is_file():
        try:
            cached = json.loads(AI_REVIEW_JSON.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            cached = None
        if (
            isinstance(cached, dict)
            and cached.get("review")
            and cached.get("panel_signature") == signature
            and cached.get("prompt_version") == AI_PROMPT_VERSION
        ):
            raw_cfg = _read_ai_config_raw()
            raw_model = str(raw_cfg.get("model") or "").strip()
            raw_base = str(raw_cfg.get("base_url") or "").strip().rstrip("/")
            model_ok = not raw_model or cached.get("model") == raw_model
            base_ok = not raw_base or not cached.get("base_url") or cached.get("base_url") == raw_base
            if model_ok and base_ok:
                return {
                    "ok": True,
                    "review": cached["review"],
                    "model": cached.get("model"),
                    "generated_at": cached.get("generated_at"),
                    "cached": True,
                }
    config = load_ai_config()
    from starlette.concurrency import run_in_threadpool

    review = await run_in_threadpool(request_ai_review, config, panel)
    result = {
        "panel_signature": signature,
        "prompt_version": AI_PROMPT_VERSION,
        "base_url": config["base_url"].rstrip("/"),
        "model": config["model"],
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "review": review,
    }
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        temp = AI_REVIEW_JSON.with_suffix(".tmp")
        temp.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        temp.replace(AI_REVIEW_JSON)
    except OSError:
        pass
    return {
        "ok": True,
        "review": review,
        "model": result["model"],
        "generated_at": result["generated_at"],
        "cached": False,
    }


@app.get("/api/ai-config")
def get_ai_config():
    return ai_config_public()


@app.post("/api/ai-config")
async def save_ai_config(request: Request):
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001 - 非 JSON 请求统一返回 400
        raise ApiError(400, "请求体必须是 JSON")
    if not isinstance(body, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")
    raw = _read_ai_config_raw()
    base_url = str(body.get("base_url") or "").strip().rstrip("/")
    model = str(body.get("model") or raw.get("model") or "").strip()
    api_key = str(body.get("api_key") or "").strip() or str(raw.get("api_key") or "").strip()
    if not base_url:
        raise ApiError(400, "请填写 Base URL")
    if not (base_url.startswith("http://") or base_url.startswith("https://")):
        raise ApiError(400, "Base URL 需以 http:// 或 https:// 开头")
    if not model:
        raise ApiError(400, "请填写模型名称")
    if not api_key:
        raise ApiError(400, "请填写 API Key")
    payload = {"base_url": base_url, "api_key": api_key, "model": model}
    try:
        AI_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        temp = AI_CONFIG.with_suffix(".tmp")
        temp.write_text(text, encoding="utf-8")
        temp.replace(AI_CONFIG)
    except OSError as exc:
        raise ApiError(500, "保存配置失败：{0}".format(exc))
    result = ai_config_public()
    result["ok"] = True
    return result


@app.get("/api/indices/{key}")
def get_index(key: str):
    spec = INDICES.get(key)
    if spec is None:
        raise ApiError(404, "unknown index")
    code, path = spec
    return {"key": key, "code": code, "bars": read_bars(path)}


@app.get("/api/portfolio")
def get_portfolio():
    return read_json_file(PORTFOLIO_JSON)


@app.post("/api/portfolio")
async def save_portfolio(request: Request):
    try:
        payload = await request.json()
        if not isinstance(payload, dict):
            raise ValueError("payload 必须是 JSON 对象")
        if "positions" not in payload or "summary" not in payload:
            raise ValueError("缺少 positions / summary")
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        PORTFOLIO_JSON.write_text(text, encoding="utf-8")
    except ApiError:
        raise
    except Exception as exc:
        status = 500 if isinstance(exc, OSError) else 400
        return Json(status_code=status, content={"ok": False, "error": str(exc)})
    return {"ok": True, "path": PORTFOLIO_JSON.name}


def strategy_data_meta():
    """策略回测可用数据概况：本地股票池数量、日期范围与基准列表。"""
    try:
        mtime = SMALLCAP_KLINE_CACHE.stat().st_mtime if SMALLCAP_KLINE_CACHE.is_file() else None
    except OSError:
        mtime = None
    if strategy_meta_cache["meta"] is not None and strategy_meta_cache["mtime"] == mtime:
        return strategy_meta_cache["meta"]
    meta = {
        "stocks": 0,
        "start": "",
        "end": "",
        "asof": "",
        "indices": [{"code": c, "name": n} for c, n in STRATEGY_INDICES],
    }
    if SMALLCAP_KLINE_CACHE.is_file():
        try:
            raw = json.loads(SMALLCAP_KLINE_CACHE.read_text(encoding="utf-8"))
            bars = raw.get("bars") or {}
            firsts, lasts = [], []
            for rows in bars.values():
                if rows:
                    firsts.append(rows[0][0])
                    lasts.append(rows[-1][0])
            meta["stocks"] = len(bars)
            meta["start"] = min(firsts) if firsts else ""
            meta["end"] = max(lasts) if lasts else ""
            meta["asof"] = raw.get("asof") or meta["end"]
        except (OSError, ValueError, TypeError, IndexError):
            pass
    strategy_meta_cache["mtime"] = mtime
    strategy_meta_cache["meta"] = meta
    return meta


def load_strategy_runs():
    data = read_optional_json(STRATEGY_RUNS_JSON)
    if isinstance(data, dict) and isinstance(data.get("runs"), list):
        return data["runs"]
    return []


def save_strategy_runs(runs):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"runs": runs}, ensure_ascii=False, indent=1) + "\n"
    STRATEGY_RUNS_JSON.write_text(text, encoding="utf-8")


def execute_strategy_subprocess(spec):
    """在独立子进程里跑用户策略，返回结果 dict；超时或崩溃抛出 ApiError。"""
    with tempfile.TemporaryDirectory(prefix="strategy_") as tmp:
        spec_path = Path(tmp) / "spec.json"
        out_path = Path(tmp) / "result.json"
        spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        try:
            proc = subprocess.run(
                [sys.executable, str(STRATEGY_RUNNER), str(spec_path), str(out_path)],
                cwd=str(BACKEND),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=STRATEGY_TIMEOUT_SEC,
            )
        except subprocess.TimeoutExpired:
            raise ApiError(504, "回测超时（超过 %d 秒），请缩短区间或简化策略" % STRATEGY_TIMEOUT_SEC)
        if not out_path.is_file():
            detail = (proc.stderr or proc.stdout or "").strip()[-600:]
            raise ApiError(500, "回测进程未返回结果" + ("：" + detail if detail else ""))
        try:
            result = json.loads(out_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise ApiError(500, "回测结果无法解析")
        if not isinstance(result, dict):
            raise ApiError(500, "回测结果格式异常")
        return result


@app.get("/api/strategy/runs")
def get_strategy_runs():
    return {"runs": load_strategy_runs(), "data": strategy_data_meta()}


@app.post("/api/strategy/run")
async def run_strategy(request: Request):
    try:
        payload = await request.json()
    except Exception:
        raise ApiError(400, "请求体必须是 JSON")
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")
    code = payload.get("code")
    if not isinstance(code, str) or not code.strip():
        raise ApiError(400, "策略代码不能为空")
    if len(code.encode("utf-8")) > 200 * 1024:
        raise ApiError(400, "策略代码过长（上限 200KB）")
    start = str(payload.get("start_date") or "").strip()
    end = str(payload.get("end_date") or "").strip()
    for label, value in (("开始日期", start), ("结束日期", end)):
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError:
            raise ApiError(400, label + "格式应为 YYYY-MM-DD")
    if start > end:
        raise ApiError(400, "开始日期不能晚于结束日期")
    if (datetime.strptime(end, "%Y-%m-%d") - datetime.strptime(start, "%Y-%m-%d")).days > 3650:
        raise ApiError(400, "回测区间不要超过 10 年")
    try:
        capital = float(payload.get("capital") or 100000)
    except (TypeError, ValueError):
        raise ApiError(400, "初始资金必须是数字")
    if not (1000 <= capital <= 1e9):
        raise ApiError(400, "初始资金需在 1,000 ~ 1,000,000,000 之间")
    benchmark = str(payload.get("benchmark") or "SH.000852")
    if not strategy_run_lock.acquire(blocking=False):
        raise ApiError(409, "已有回测在运行，请稍候")
    try:
        spec = {
            "code": code,
            "start_date": start,
            "end_date": end,
            "capital": capital,
            "benchmark": benchmark,
        }
        result = await asyncio.get_event_loop().run_in_executor(None, execute_strategy_subprocess, spec)
        if not result.get("ok"):
            return Json(
                {
                    "ok": False,
                    "error": result.get("error") or "策略执行失败",
                    "traceback": result.get("traceback") or "",
                    "logs": result.get("logs") or [],
                }
            )
        run = {
            "id": uuid4().hex[:10],
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "code": code,
            "params": result.get("params"),
            "metrics": result.get("metrics"),
            "curve": result.get("curve"),
            "trades": result.get("trades"),
            "holdings": result.get("holdings"),
            "logs": result.get("logs"),
        }
        runs = load_strategy_runs()
        runs.insert(0, run)
        runs = runs[:STRATEGY_MAX_RUNS]
        try:
            save_strategy_runs(runs)
        except OSError:
            pass
        return Json({"ok": True, "run": run})
    finally:
        strategy_run_lock.release()


@app.post("/api/sync", status_code=202)
def sync_all():
    return start_sync("手动")


@app.get("/api/sync/status")
def sync_status():
    with sync_lock:
        return sync_state.copy()


@app.api_route("/api/{full_path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
def unknown_api(full_path: str):
    return Json(status_code=404, content={"ok": False, "error": "unknown endpoint"})


app.mount("/", StaticFiles(directory=str(FRONTEND), html=True), name="frontend")


def is_port_bindable(host: str, port: int) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        sock.bind((host, port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def find_listening_process(port: int):
    if os.name != "nt":
        return None
    ps_script = (
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
        "$c = Get-NetTCPConnection -LocalPort {0} -State Listen -ErrorAction SilentlyContinue "
        "| Select-Object -First 1; "
        "if ($c) {{ "
        "$p = Get-CimInstance Win32_Process -Filter \"ProcessId=$($c.OwningProcess)\" -ErrorAction SilentlyContinue; "
        "[PSCustomObject]@{{ pid = [int]$c.OwningProcess; name = [string]$p.Name; cmd = [string]$p.CommandLine }} "
        "| ConvertTo-Json -Compress "
        "}}"
    ).format(int(port))
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
    except Exception:
        return None
    raw = (res.stdout or "").strip()
    if res.returncode != 0 or not raw:
        return None
    try:
        info = json.loads(raw)
        pid = int(info.get("pid") or 0)
        if pid <= 0:
            return None
        return pid, str(info.get("name") or ""), str(info.get("cmd") or "")
    except Exception:
        return None


def is_dashboard_http(host: str, port: int) -> bool:
    url = "http://{0}:{1}/openapi.json".format(host, port)
    try:
        with urllib.request.urlopen(url, timeout=1.0) as resp:
            if resp.status != 200:
                return False
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            return (data.get("info") or {}).get("title") == "数据看板"
    except Exception:
        return False


def is_dashboard_process(name: str, cmd: str, host: str, port: int) -> bool:
    norm_cmd = cmd.replace("\\", "/").lower()
    self_path = str(Path(__file__).resolve()).replace("\\", "/").lower()
    if self_path and self_path in norm_cmd:
        return True
    is_python = "python" in (name + " " + norm_cmd).lower()
    if is_python and "backend/app.py" in norm_cmd:
        return True
    if is_python and "app.py" in norm_cmd and is_dashboard_http(host, port):
        return True
    return False


def terminate_process(pid: int) -> bool:
    try:
        if os.name == "nt":
            res = subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return res.returncode == 0
        os.kill(pid, signal.SIGTERM)
        return True
    except Exception:
        return False


def ensure_port_available(host: str, port: int, wait_sec: float = 5.0) -> bool:
    if is_port_bindable(host, port):
        return True

    proc = find_listening_process(port)
    if proc is not None:
        pid, name, cmd = proc
        if pid != os.getpid() and is_dashboard_process(name, cmd, host, port):
            print("检测到旧的数据看板实例正在占用 {0}:{1}（PID {2}），正在自动结束旧进程...".format(host, port, pid))
            if terminate_process(pid):
                deadline = time.monotonic() + wait_sec
                while time.monotonic() < deadline:
                    if is_port_bindable(host, port):
                        print("旧实例已结束，继续启动服务")
                        return True
                    time.sleep(0.1)
            print("错误：未能释放旧数据看板进程（PID {0}）占用的端口 {1}:{2}".format(pid, host, port))
            return False

        print("错误：端口 {0}:{1} 已被其他程序占用：".format(host, port))
        print("  PID: {0} ({1})".format(pid, name or "未知"))
        if cmd:
            print("  命令: {0}".format(cmd))
        print("请先关闭占用该端口的程序，或改用其他端口启动：python backend/app.py {0}".format(port + 1))
        return False

    print("错误：端口 {0}:{1} 已被占用，无法启动服务。".format(host, port))
    print("请先关闭占用该端口的程序，或改用其他端口启动：python backend/app.py {0}".format(port + 1))
    return False


def lan_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("10.255.255.255", 1))
        ip = sock.getsockname()[0]
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    finally:
        sock.close()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    return ""


def main() -> None:
    host = "0.0.0.0"
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    if not ensure_port_available("127.0.0.1", port) or not ensure_port_available(host, port):
        raise SystemExit(1)
    print("数据看板: http://127.0.0.1:{0}/".format(port))
    ip = lan_ip()
    if ip:
        print("手机访问（同一 Wi-Fi）: http://{0}:{1}/".format(ip, port))
    print("启动后自动同步一次，之后每小时检查，有新数据再同步")
    print("按 Ctrl+C 结束服务")
    start_auto_sync()
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
