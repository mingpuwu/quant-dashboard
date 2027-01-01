#!/usr/bin/env python3
"""A 股小市值异常波动识别与 5 日超额上涨概率预测引擎。

方法论：
1. 样本池：A 股总市值 20–100 亿元（流通市值 >= 15 亿），剔除 ST/*ST/退市/停牌/次新/日成交额 < 5000 万及不可买一字涨停。
2. 异常波动识别：基于个股自身过去 20/60 日滚动分布的量能 Z-Score、ATR 波动突破倍数、相对中证1000超额涨幅及截面排名。
3. 预测目标（Label）：T 日收盘触发异动，T+1 日开盘可买入（剔除 T+1 一字涨停），未来 5 个交易日相对中证1000超额收益 >= 5%。
4. 建模与概率校准：
   - 优先使用 LightGBM；若本机未安装，自动使用同为直方图叶生长架构的 XGBoost (tree_method=hist, grow_policy=lossguide)。
   - 严格时间序列 Walk-Forward（带 6 日防泄露间隔 Purge Gap）做样本外滚动验证。
   - 使用时间切分验证集拟合保序回归（Isotonic）+ Logistic 平滑混合校准器，输出经过校准的真实概率。
   - 对 Top 候选股计算精确 TreeSHAP 因子归因，结合看板情绪温度计给出小盘风格门控。
"""

from __future__ import annotations

import csv
import json
import math
import os
import random
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

try:
    import lightgbm as lgb  # type: ignore

    MODEL_BACKEND = "lightgbm"
except Exception:
    lgb = None
    import xgboost as xgb  # type: ignore

    MODEL_BACKEND = "xgboost_hist"

socket.setdefaulttimeout(12)

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DASHBOARD_DATA_DIR", ROOT / "data"))
PANEL_PATH = DATA_DIR / "smallcap_anomaly_panel.json"
KLINE_CACHE_PATH = DATA_DIR / "smallcap_kline_cache.json"
UNIVERSE_CACHE_PATH = DATA_DIR / "smallcap_universe_cache.json"
SENTIMENT_JSON = DATA_DIR / "sentiment_panel.json"
BENCH_CSV = DATA_DIR / "SH.000852_daily.csv"
OPEND_HOST = "127.0.0.1"
OPEND_PORT = 11111

# 核心业务口径
MIN_MCAP_YI = 20.0
MAX_MCAP_YI = 100.0
MIN_FLOAT_MCAP_YI = 15.0
MIN_DAILY_AMOUNT_YI = 0.5  # 5000 万
HORIZON_DAYS = 5
TARGET_EXCESS_RET = 0.05  # 未来 5 日相对中证1000超额 >= 5%
PURGE_GAP_DAYS = 6

# 训练与候选抓取规模（兼顾样本代表性与同步速度）
TRAIN_PANEL_TARGET = 300
LIVE_CANDIDATE_MAX = 110
KLINE_FETCH_BARS = 500
MIN_HISTORY_BARS = 90

# 直连，绕过 Windows 失效系统代理
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}

FEATURE_SPEC: List[Tuple[str, str, str]] = [
    ("vol_z20", "20日量能Z值", "量能异常"),
    ("vol_z60", "60日量能Z值", "量能异常"),
    ("vol_ratio_5_20", "5日/20日堆量比", "量能异常"),
    ("vol_surge_3d", "近3日量能突增", "量能异常"),
    ("ret_1d", "当日涨跌幅", "价格波动"),
    ("excess_ret_1d", "当日相对小盘超额", "价格波动"),
    ("excess_ret_3d", "近3日相对超额", "价格波动"),
    ("excess_ret_5d", "近5日相对超额", "价格波动"),
    ("excess_ret_20d", "近20日相对超额", "趋势动量"),
    ("amp_1d", "当日振幅", "价格波动"),
    ("atr_ratio", "ATR波动突破倍数", "价格波动"),
    ("volat_20d", "20日波动率", "波动结构"),
    ("volat_compress", "5日/20日波动比", "波动结构"),
    ("close_pos", "K线收盘位置", "K线筹码"),
    ("upper_shadow", "上影线抛压比", "K线筹码"),
    ("body_ratio", "K线实体幅度", "K线筹码"),
    ("gap_open", "开盘跳空幅度", "K线筹码"),
    ("pos_60d", "60日价格分位", "位置结构"),
    ("pos_120d", "120日价格分位", "位置结构"),
    ("dist_high_20", "距20日高点偏离", "位置结构"),
    ("dist_high_60", "距60日高点偏离", "位置结构"),
    ("bias_20", "20日均线乖离率", "位置结构"),
    ("ma_align", "5日/20日均线多头度", "趋势动量"),
    ("up_days_5", "近5日阳线数", "趋势动量"),
    ("bench_ret_5d", "中证1000近5日涨跌", "市场环境"),
    ("bench_ret_20d", "中证1000近20日涨跌", "市场环境"),
    ("bench_volat_20d", "中证1000波动率", "市场环境"),
    ("ret_cs_rank", "同日小盘涨幅分位", "截面强弱"),
    ("vol_cs_rank", "同日小盘放量分位", "截面强弱"),
    ("anomaly_score", "综合异动强度", "综合异动"),
]
FEATURE_NAMES = [f[0] for f in FEATURE_SPEC]
FEATURE_LABELS = {f[0]: f[1] for f in FEATURE_SPEC}
FEATURE_GROUPS = {f[0]: f[2] for f in FEATURE_SPEC}


def _http_get_json(url: str, timeout: float = 10.0, retries: int = 3) -> Any:
    last_err: Optional[Exception] = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=_HEADERS)
            with _OPENER.open(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")
            return json.loads(raw)
        except Exception as exc:
            last_err = exc
            if attempt + 1 < retries:
                time.sleep(0.35 * (attempt + 1))
    raise RuntimeError("HTTP 请求失败 {0}: {1}".format(url[:90], last_err))


def _to_float(val: Any) -> Optional[float]:
    if val is None or val == "-" or val == "":
        return None
    try:
        v = float(val)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _sym_prefix(code: str, market: Optional[int] = None) -> str:
    if market == 1 or code.startswith(("6", "9")):
        return "sh" + code
    return "sz" + code


def _std_code(code: str, market: Optional[int] = None) -> str:
    if market == 1 or code.startswith(("6", "9")):
        return "SH." + code
    return "SZ." + code


def _is_excluded_name(name: str) -> bool:
    up = (name or "").upper().strip()
    if not up:
        return True
    for bad in ("ST", "退", "PT"):
        if bad in up:
            return True
    if up.startswith(("N", "C", "XD", "XR", "DR")):
        # 仅排除上市首日/无涨跌幅 N、C 开头新股
        if up.startswith(("N", "C")) and not up.startswith(("CHINA", "CN")):
            return True
    return False


def _load_universe_cache() -> Dict[str, Any]:
    if not UNIVERSE_CACHE_PATH.is_file():
        return {}
    try:
        data = json.loads(UNIVERSE_CACHE_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_universe_cache(stocks: List[Dict[str, str]], ind_map: Dict[str, str]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "stocks": stocks,
        "industries": ind_map,
    }
    tmp = UNIVERSE_CACHE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    os.replace(str(tmp), str(UNIVERSE_CACHE_PATH))


def _fetch_stock_list_from_futu() -> List[Dict[str, str]]:
    """通过本地 Futu OpenD 获取全沪深 A 股基础列表与上市日期（约 3 秒）。"""
    if os.environ.get("DASHBOARD_SKIP_OPEND"):
        raise ConnectionError("OpenD 未连接")
    from futu import Market, OpenQuoteContext, RET_OK, SecurityType  # type: ignore

    ctx = OpenQuoteContext(host=OPEND_HOST, port=OPEND_PORT)
    items: List[Dict[str, str]] = []
    try:
        for mkt in (Market.SH, Market.SZ):
            ret, df = ctx.get_stock_basicinfo(mkt, SecurityType.STOCK)
            if ret != RET_OK or df is None or df.empty:
                continue
            for _, row in df.iterrows():
                std_code = str(row["code"] or "").strip()
                parts = std_code.split(".")
                if len(parts) != 2 or len(parts[1]) != 6 or not parts[1].isdigit():
                    continue
                code = parts[1]
                if not code.startswith(("60", "68", "00", "30")):
                    continue
                mkt_prefix = parts[0].lower()
                items.append(
                    {
                        "code": code,
                        "std_code": std_code,
                        "qq_sym": mkt_prefix + code,
                        "market": "1" if mkt_prefix == "sh" else "0",
                        "name": str(row["name"] or "").strip(),
                        "listing_date": str(row.get("listing_date") or "")[:10],
                    }
                )
    finally:
        ctx.close()
    return items


def _fetch_stock_list_from_sina() -> List[Dict[str, str]]:
    """OpenD 不可用时的兜底：通过新浪行情分页抓取沪深 A 股列表。"""
    items: List[Dict[str, str]] = []
    seen = set()
    for page in range(1, 60):
        url = (
            "http://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
            "Market_Center.getHQNodeData?page={0}&num=100&sort=symbol&asc=1&node=hs_a"
        ).format(page)
        try:
            arr = _http_get_json(url, timeout=10.0, retries=2)
        except Exception:
            continue
        if not arr:
            break
        for r in arr:
            sym = str(r.get("symbol") or "").lower().strip()
            code = str(r.get("code") or "").strip()
            if len(code) != 6 or not code.isdigit() or code in seen:
                continue
            if not code.startswith(("60", "68", "00", "30")):
                continue
            seen.add(code)
            items.append(
                {
                    "code": code,
                    "std_code": ("SH." if sym.startswith("sh") else "SZ.") + code,
                    "qq_sym": sym,
                    "market": "1" if sym.startswith("sh") else "0",
                    "name": str(r.get("name") or "").strip(),
                    "listing_date": "",
                }
            )
    return items


def _fetch_industries_for_codes(codes: List[str], existing: Dict[str, str]) -> Dict[str, str]:
    """通过东方财富数据中心批量补齐行业分类（缓存复用，只查缺失代码）。"""
    missing = [c for c in codes if c not in existing]
    if not missing:
        return existing

    # 每批最多 120 个代码，通过 datacenter-web 批量查询 EM2016 行业分类
    chunks = [missing[i : i + 120] for i in range(0, len(missing), 120)]

    def _query_batch(batch: List[str]) -> Dict[str, str]:
        quoted = ",".join('"{0}"'.format(c) for c in batch)
        flt = urllib.parse.quote("(SECURITY_CODE in ({0}))".format(quoted), safe="()")
        url = (
            "https://datacenter-web.eastmoney.com/api/data/v1/get"
            "?reportName=RPT_F10_BASIC_ORGINFO&columns=SECURITY_CODE,EM2016"
            "&pageSize=500&pageNumber=1&filter={0}&source=WEB&client=WEB"
        ).format(flt)
        out: Dict[str, str] = {}
        try:
            data = _http_get_json(url, timeout=10.0, retries=2)
            for row in ((data or {}).get("result") or {}).get("data") or []:
                c = str(row.get("SECURITY_CODE") or "").strip()
                raw_ind = str(row.get("EM2016") or "").strip()
                if c and raw_ind:
                    parts = [p.strip() for p in raw_ind.split("-") if p.strip()]
                    out[c] = parts[1] if len(parts) >= 2 else parts[0]
        except Exception:
            pass
        return out

    merged = dict(existing)
    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(_query_batch, ch) for ch in chunks]
        for fut in as_completed(futs):
            merged.update(fut.result())
    return merged


def fetch_ashare_snapshot() -> List[Dict[str, Any]]:
    """抓取全沪深 A 股实时日频截面快照（OpenD 基础池 + 腾讯批量行情 + 东财行业缓存）。"""
    cache = _load_universe_cache()
    base_list: List[Dict[str, str]] = []
    try:
        base_list = _fetch_stock_list_from_futu()
    except Exception:
        base_list = list(cache.get("stocks") or [])
        if len(base_list) < 1000:
            base_list = _fetch_stock_list_from_sina()

    if len(base_list) < 1000:
        raise RuntimeError("无法获取沪深 A 股基础标的池（当前仅 {0} 只）".format(len(base_list)))

    ind_map = _fetch_industries_for_codes(
        [s["code"] for s in base_list],
        dict(cache.get("industries") or {}),
    )
    _save_universe_cache(base_list, ind_map)

    meta_by_sym = {s["qq_sym"]: s for s in base_list}
    chunks = [base_list[i : i + 80] for i in range(0, len(base_list), 80)]

    def _fetch_qt_chunk(ch: List[Dict[str, str]]) -> List[str]:
        q = ",".join(x["qq_sym"] for x in ch)
        url = "https://qt.gtimg.cn/q=" + q
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers=_HEADERS)
                with _OPENER.open(req, timeout=10.0) as resp:
                    txt = resp.read().decode("gbk", errors="ignore")
                return [ln.strip() for ln in txt.split(";") if "~" in ln]
            except Exception:
                if attempt < 2:
                    time.sleep(0.25 * (attempt + 1))
        return []

    raw_lines: List[str] = []
    with ThreadPoolExecutor(max_workers=12) as pool:
        futs = [pool.submit(_fetch_qt_chunk, ch) for ch in chunks]
        for fut in as_completed(futs):
            raw_lines.extend(fut.result())

    out: List[Dict[str, Any]] = []
    seen = set()
    for line in raw_lines:
        # 形如 v_sz000001="51~平安银行~000001~11.91~..."
        eq_idx = line.find("=")
        if eq_idx <= 2:
            continue
        qq_sym = line[:eq_idx].replace("v_", "").strip().lower()
        meta = meta_by_sym.get(qq_sym)
        if not meta or qq_sym in seen:
            continue
        seen.add(qq_sym)
        body = line[eq_idx + 1 :].strip().strip('"')
        f = body.split("~")
        if len(f) < 50:
            continue

        price = _to_float(f[3])
        open_p = _to_float(f[5])
        vol = _to_float(f[6])
        pct = _to_float(f[32])
        high = _to_float(f[33])
        low = _to_float(f[34])
        amt_wan = _to_float(f[37])
        turn = _to_float(f[38])
        amp = _to_float(f[43])
        fmcap = _to_float(f[44])
        mcap = _to_float(f[45])
        vratio = _to_float(f[49])

        name = f[1].strip() or meta["name"]
        code = meta["code"]
        out.append(
            {
                "code": code,
                "std_code": meta["std_code"],
                "qq_sym": qq_sym,
                "market": int(meta["market"]),
                "name": name,
                "listing_date": meta.get("listing_date") or "",
                "price": price,
                "pct_chg": pct,
                "volume": vol,
                "amount_yi": round(amt_wan / 10000.0, 3) if amt_wan is not None else None,
                "amplitude": amp,
                "turnover_rate": turn,
                "volume_ratio": vratio,
                "open": open_p,
                "high": high,
                "low": low,
                "total_mcap_yi": round(mcap, 2) if mcap is not None else None,
                "float_mcap_yi": round(fmcap, 2) if fmcap is not None else None,
                "main_net_yi": None,
                "main_net_pct": None,
                "industry": ind_map.get(code) or "其他",
            }
        )
    return out


def fetch_recent_lhb(days_back: int = 5) -> Dict[str, Dict[str, Any]]:
    """抓取近期龙虎榜数据，返回 code -> 最新上榜摘要。"""
    url = (
        "https://datacenter-web.eastmoney.com/api/data/v1/get"
        "?reportName=RPT_DAILYBILLBOARD_DETAILSNEW"
        "&columns=SECURITY_CODE,SECURITY_NAME_ABBR,TRADE_DATE,BILLBOARD_NET_AMT,BILLBOARD_DEAL_AMT,EXPLAIN"
        "&pageSize=500&pageNumber=1&sortColumns=TRADE_DATE&sortTypes=-1&source=WEB&client=WEB"
    )
    out: Dict[str, Dict[str, Any]] = {}
    try:
        payload = _http_get_json(url, timeout=10.0, retries=2)
        rows = ((payload or {}).get("result") or {}).get("data") or []
        dates_seen = []
        for r in rows:
            dt = str(r.get("TRADE_DATE") or "")[:10]
            if dt and dt not in dates_seen:
                dates_seen.append(dt)
            if len(dates_seen) > days_back:
                break
            code = str(r.get("SECURITY_CODE") or "").strip()
            if not code or code in out:
                continue
            net_amt = _to_float(r.get("BILLBOARD_NET_AMT"))
            deal_amt = _to_float(r.get("BILLBOARD_DEAL_AMT"))
            out[code] = {
                "date": dt,
                "net_yi": round(net_amt / 1e8, 3) if net_amt is not None else 0.0,
                "deal_yi": round(deal_amt / 1e8, 3) if deal_amt is not None else 0.0,
                "explain": str(r.get("EXPLAIN") or "").strip(),
            }
    except Exception:
        pass
    return out


def _parse_qq_bars(raw_bars: List[Any]) -> List[List[Any]]:
    parsed: List[List[Any]] = []
    for row in raw_bars:
        if not isinstance(row, list) or len(row) < 6:
            continue
        dt = str(row[0])[:10]
        o = _to_float(row[1])
        c = _to_float(row[2])
        h = _to_float(row[3])
        l = _to_float(row[4])
        v = _to_float(row[5])
        if not dt or o is None or c is None or h is None or l is None or v is None:
            continue
        if o <= 0 or c <= 0 or h <= 0 or l <= 0:
            continue
        parsed.append([dt, o, c, h, l, v])
    parsed.sort(key=lambda x: x[0])
    dedup: List[List[Any]] = []
    for b in parsed:
        if dedup and dedup[-1][0] == b[0]:
            dedup[-1] = b
        else:
            dedup.append(b)
    return dedup


def fetch_qq_kline(qq_sym: str, bars_n: int = KLINE_FETCH_BARS, is_index: bool = False) -> List[List[Any]]:
    """多源自动兜底抓取前复权日 K：[date, open, close, high, low, volume]。"""
    urls = (
        [
            "https://web.ifzq.gtimg.cn/appstock/app/kline/kline?param={0},day,,,{1}".format(qq_sym, int(bars_n)),
            "https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get?param={0},day,,,{1},qfq".format(qq_sym, int(bars_n)),
        ]
        if is_index
        else [
            "https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get?param={0},day,,,{1},qfq".format(qq_sym, int(bars_n)),
            "https://web.ifzq.gtimg.cn/appstock/app/kline/kline?param={0},day,,,{1}".format(qq_sym, int(bars_n)),
        ]
    )
    for url in urls:
        try:
            payload = _http_get_json(url, timeout=10.0, retries=2)
            node = ((payload or {}).get("data") or {}).get(qq_sym) or {}
            raw_bars = node.get("qfqday") or node.get("day") or []
            bars = _parse_qq_bars(raw_bars)
            if bars:
                return bars
        except Exception:
            continue

    # 最终兜底：新浪日 K 接口
    try:
        sina_url = (
            "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
            "CN_MarketData.getKLineData?symbol={0}&scale=240&ma=no&datalen={1}"
        ).format(qq_sym, int(bars_n))
        arr = _http_get_json(sina_url, timeout=10.0, retries=2)
        if isinstance(arr, list):
            raw = []
            for item in arr:
                dt = str(item.get("day") or "")[:10]
                o = _to_float(item.get("open"))
                c = _to_float(item.get("close"))
                h = _to_float(item.get("high"))
                l = _to_float(item.get("low"))
                v = _to_float(item.get("volume"))
                if dt and o and c and h and l and v is not None and o > 0 and c > 0:
                    raw.append([dt, o, c, h, l, v / 100.0])
            return _parse_qq_bars(raw)
    except Exception:
        pass
    return []


def fetch_benchmark_bars() -> Tuple[Dict[str, Tuple[float, float]], str]:
    """获取中证1000（sh000852）日线基准：返回 {date: (open, close)} 与最新交易日。"""
    bench: Dict[str, Tuple[float, float]] = {}
    if BENCH_CSV.is_file():
        try:
            with BENCH_CSV.open("r", encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    dt = str(r.get("time") or "")[:10]
                    o = _to_float(r.get("open"))
                    c = _to_float(r.get("close"))
                    if dt and o and c and o > 0 and c > 0:
                        bench[dt] = (o, c)
        except Exception:
            pass
    try:
        qq_bars = fetch_qq_kline("sh000852", bars_n=550, is_index=True)
        for dt, o, c, _h, _l, _v in qq_bars:
            bench[dt] = (o, c)
    except Exception:
        pass
    if not bench:
        raise RuntimeError("无法获取中证1000（SH.000852）基准日线")
    latest_date = max(bench.keys())
    return bench, latest_date


def load_kline_cache() -> Dict[str, List[List[Any]]]:
    if not KLINE_CACHE_PATH.is_file():
        return {}
    try:
        data = json.loads(KLINE_CACHE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("bars"), dict):
            return data["bars"]
    except Exception:
        pass
    return {}


def save_kline_cache(bars_map: Dict[str, List[List[Any]]], latest_date: str) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    # 限制缓存体积：最多保留 480 只股票、每只最近 520 根日 K
    trimmed: Dict[str, List[List[Any]]] = {}
    for sym, bars in list(bars_map.items())[:480]:
        trimmed[sym] = bars[-520:]
    payload = {"asof": latest_date, "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "bars": trimmed}
    tmp = KLINE_CACHE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    os.replace(str(tmp), str(KLINE_CACHE_PATH))


def update_kline_cache(
    cache: Dict[str, List[List[Any]]],
    target_syms: List[str],
    latest_date: str,
) -> Dict[str, List[List[Any]]]:
    """并发增量更新指定股票列表的 500 日前复权 K 线。"""
    refresh_today = latest_date == datetime.now().date().isoformat()
    to_fetch: List[Tuple[str, int]] = []
    for sym in target_syms:
        existing = cache.get(sym) or []
        if not existing or len(existing) < 260:
            to_fetch.append((sym, KLINE_FETCH_BARS))
        elif refresh_today or existing[-1][0] < latest_date:
            to_fetch.append((sym, 40))

    if not to_fetch:
        return cache

    def _worker(item: Tuple[str, int]) -> Tuple[str, List[List[Any]]]:
        sym, n_bars = item
        try:
            return sym, fetch_qq_kline(sym, bars_n=n_bars)
        except Exception:
            return sym, []

    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(_worker, item) for item in to_fetch]
        for fut in as_completed(futs):
            sym, new_bars = fut.result()
            if not new_bars:
                continue
            old = cache.get(sym) or []
            if not old or len(new_bars) >= 260:
                cache[sym] = new_bars[-520:]
            else:
                merged = {b[0]: b for b in old}
                for b in new_bars:
                    merged[b[0]] = b
                cache[sym] = [merged[k] for k in sorted(merged.keys())][-520:]
    return cache


def compute_industry_stats(all_stocks: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """计算全市场行业板块当日强弱与广度（板块共振）。"""
    by_ind: Dict[str, List[float]] = {}
    for s in all_stocks:
        pct = s.get("pct_chg")
        if pct is None:
            continue
        ind = s.get("industry") or "其他"
        by_ind.setdefault(ind, []).append(pct)

    raw_stats: List[Tuple[str, float, float, float, int]] = []
    for ind, vals in by_ind.items():
        if len(vals) < 3:
            continue
        arr = np.asarray(vals, dtype=float)
        med = float(np.median(arr))
        up_ratio = float(np.mean(arr > 0.0) * 100.0)
        strong_ratio = float(np.mean(arr >= 3.0) * 100.0)
        raw_stats.append((ind, med, up_ratio, strong_ratio, len(vals)))

    raw_stats.sort(key=lambda x: x[1])
    total = max(1, len(raw_stats))
    out: Dict[str, Dict[str, Any]] = {}
    for idx, (ind, med, up_r, str_r, cnt) in enumerate(raw_stats):
        rank_pct = round((idx + 1) / total * 100.0, 1)
        out[ind] = {
            "median_pct": round(med, 2),
            "up_ratio": round(up_r, 1),
            "strong_ratio": round(str_r, 1),
            "count": cnt,
            "rank_pct": rank_pct,
        }
    return out


def build_stock_feature_rows(
    sym: str,
    bars: List[List[Any]],
    bench_dates: List[str],
    bench_open: np.ndarray,
    bench_close: np.ndarray,
    bench_idx_map: Dict[str, int],
    bench_ret1: np.ndarray,
    bench_ret3: np.ndarray,
    bench_ret5: np.ndarray,
    bench_ret20: np.ndarray,
    bench_vol20: np.ndarray,
    include_live: bool = True,
) -> Tuple[List[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """为单只股票构造全部历史异动样本（带未来 5 日标签）以及最新一日特征。"""
    n = len(bars)
    if n < MIN_HISTORY_BARS:
        return [], None

    dates = [b[0] for b in bars]
    opens = np.array([b[1] for b in bars], dtype=float)
    closes = np.array([b[2] for b in bars], dtype=float)
    highs = np.array([b[3] for b in bars], dtype=float)
    lows = np.array([b[4] for b in bars], dtype=float)
    vols = np.array([max(float(b[5]), 0.0) for b in bars], dtype=float)

    prev_close = np.empty(n, dtype=float)
    prev_close[0] = opens[0]
    prev_close[1:] = closes[:-1]

    ret1 = closes / prev_close - 1.0
    log_vol = np.log1p(vols)

    # 真实波幅 TR
    tr = np.maximum(
        highs - lows,
        np.maximum(np.abs(highs - prev_close), np.abs(lows - prev_close)),
    ) / np.maximum(prev_close, 1e-6)

    hist_rows: List[Dict[str, Any]] = []
    live_row: Optional[Dict[str, Any]] = None

    start_i = 65
    for i in range(start_i, n):
        dt = dates[i]
        b_i = bench_idx_map.get(dt)
        if b_i is None or b_i < 25:
            continue

        # 排除无成交或一字板（信号日一字涨停无法确认真实博弈且容易失真）
        if vols[i] <= 0 or closes[i] <= 0:
            continue
        is_one_word_up = (
            abs(opens[i] - highs[i]) <= 1e-6
            and abs(highs[i] - lows[i]) <= 1e-6
            and ret1[i] >= 0.095
        )
        if is_one_word_up:
            continue

        # 滚动量能 Z-Score（只用过去 [i-20:i] 防止当日污染均值）
        lv20 = log_vol[i - 20 : i]
        lv60 = log_vol[i - 60 : i]
        vol_z20 = float((log_vol[i] - np.mean(lv20)) / (np.std(lv20) + 1e-4))
        vol_z60 = float((log_vol[i] - np.mean(lv60)) / (np.std(lv60) + 1e-4))

        v5 = float(np.mean(vols[i - 4 : i + 1]))
        v20 = float(np.mean(vols[i - 19 : i + 1])) + 1e-6
        vol_ratio_5_20 = v5 / v20
        v_med20 = float(np.median(vols[i - 20 : i])) + 1e-6
        vol_surge_3d = float(np.max(vols[i - 2 : i + 1]) / v_med20)

        # 价格与超额收益
        ret_3d = float(closes[i] / closes[i - 3] - 1.0)
        ret_5d = float(closes[i] / closes[i - 5] - 1.0)
        ret_20d = float(closes[i] / closes[i - 20] - 1.0)
        excess_1d = float(ret1[i] - bench_ret1[b_i])
        excess_3d = float(ret_3d - bench_ret3[b_i])
        excess_5d = float(ret_5d - bench_ret5[b_i])
        excess_20d = float(ret_20d - bench_ret20[b_i])

        # 波动率与 ATR 突破
        amp_1d = float((highs[i] - lows[i]) / max(prev_close[i], 1e-6))
        atr_20 = float(np.mean(tr[i - 20 : i])) + 1e-5
        atr_ratio = float(tr[i] / atr_20)
        volat_20d = float(np.std(ret1[i - 20 : i]))
        volat_5d = float(np.std(ret1[i - 4 : i + 1]))
        volat_compress = float(volat_5d / (volat_20d + 1e-5))

        # 异常波动过滤器：历史样本与实时样本采用完全一致的触发条件
        is_anomaly = (
            (vol_z20 >= 1.15)
            or (atr_ratio >= 1.45)
            or (excess_1d >= 0.032)
            or (vol_ratio_5_20 >= 1.65 and excess_3d >= 0.04)
        )
        is_last = i == n - 1
        if not is_anomaly and not (include_live and is_last):
            continue

        # K 线筹码结构
        hl_span = max(highs[i] - lows[i], 1e-6)
        close_pos = float((closes[i] - lows[i]) / hl_span)
        upper_shadow = float((highs[i] - max(opens[i], closes[i])) / hl_span)
        body_ratio = float((closes[i] - opens[i]) / max(prev_close[i], 1e-6))
        gap_open = float((opens[i] - prev_close[i]) / max(prev_close[i], 1e-6))

        # 位置与突破结构
        h60 = float(np.max(highs[i - 60 : i + 1]))
        l60 = float(np.min(lows[i - 60 : i + 1]))
        pos_60d = float((closes[i] - l60) / max(h60 - l60, 1e-6))

        win120_start = max(0, i - 120)
        h120 = float(np.max(highs[win120_start : i + 1]))
        l120 = float(np.min(lows[win120_start : i + 1]))
        pos_120d = float((closes[i] - l120) / max(h120 - l120, 1e-6))

        h20_prev = float(np.max(highs[i - 20 : i]))
        h60_prev = float(np.max(highs[i - 60 : i]))
        dist_high_20 = float(closes[i] / max(h20_prev, 1e-6) - 1.0)
        dist_high_60 = float(closes[i] / max(h60_prev, 1e-6) - 1.0)

        ma5 = float(np.mean(closes[i - 4 : i + 1]))
        ma20 = float(np.mean(closes[i - 19 : i + 1]))
        bias_20 = float(closes[i] / max(ma20, 1e-6) - 1.0)
        ma_align = float((ma5 - ma20) / max(ma20, 1e-6))
        up_days_5 = float(np.sum(closes[i - 4 : i + 1] > opens[i - 4 : i + 1]))

        # 综合异动强度（纯因果标量，便于前端展示与排序参考）
        anomaly_score = float(
            np.clip(vol_z20, -2.0, 5.0) * 0.42
            + np.clip(atr_ratio - 1.0, -0.5, 4.0) * 0.35
            + np.clip(excess_1d * 20.0, -2.0, 4.0) * 0.23
        )

        feats = {
            "vol_z20": vol_z20,
            "vol_z60": vol_z60,
            "vol_ratio_5_20": vol_ratio_5_20,
            "vol_surge_3d": min(vol_surge_3d, 15.0),
            "ret_1d": float(ret1[i]),
            "excess_ret_1d": excess_1d,
            "excess_ret_3d": excess_3d,
            "excess_ret_5d": excess_5d,
            "excess_ret_20d": excess_20d,
            "amp_1d": amp_1d,
            "atr_ratio": min(atr_ratio, 8.0),
            "volat_20d": volat_20d,
            "volat_compress": min(volat_compress, 5.0),
            "close_pos": close_pos,
            "upper_shadow": upper_shadow,
            "body_ratio": body_ratio,
            "gap_open": gap_open,
            "pos_60d": pos_60d,
            "pos_120d": pos_120d,
            "dist_high_20": dist_high_20,
            "dist_high_60": dist_high_60,
            "bias_20": bias_20,
            "ma_align": ma_align,
            "up_days_5": up_days_5,
            "bench_ret_5d": float(bench_ret5[b_i]),
            "bench_ret_20d": float(bench_ret20[b_i]),
            "bench_volat_20d": float(bench_vol20[b_i]),
            "ret_cs_rank": 0.5,  # 稍后按交易日横截面精确填充
            "vol_cs_rank": 0.5,
            "anomaly_score": anomaly_score,
        }

        if is_last and include_live:
            live_row = {
                "sym": sym,
                "date": dt,
                "is_anomaly": is_anomaly,
                "features": feats,
            }

        # 构造带前瞻标签的历史训练/验证样本（严格避免 T+1 一字涨停买不到的样本）
        if i + HORIZON_DAYS < n and b_i + HORIZON_DAYS < len(bench_dates):
            # 确保 T+1 并非停牌且不是一字涨停买不到
            next_o = opens[i + 1]
            next_h = highs[i + 1]
            next_l = lows[i + 1]
            next_open_ret = next_o / closes[i] - 1.0
            unbuyable = (
                abs(next_o - next_h) <= 1e-6
                and abs(next_h - next_l) <= 1e-6
                and next_open_ret >= 0.095
            )
            if unbuyable or next_o <= 0:
                continue

            # 对应 T+1 和 T+H 的基准收益（按日期对齐）
            b_next = bench_idx_map.get(dates[i + 1])
            b_end = bench_idx_map.get(dates[i + HORIZON_DAYS])
            if b_next is None or b_end is None:
                continue
            stock_fwd_ret = float(closes[i + HORIZON_DAYS] / next_o - 1.0)
            stock_max_ret = float(np.max(highs[i + 1 : i + HORIZON_DAYS + 1]) / next_o - 1.0)
            bench_fwd_ret = float(bench_close[b_end] / max(bench_open[b_next], 1e-6) - 1.0)
            excess_fwd = stock_fwd_ret - bench_fwd_ret
            label = 1 if excess_fwd >= TARGET_EXCESS_RET else 0
            hist_rows.append(
                {
                    "sym": sym,
                    "date": dt,
                    "features": feats,
                    "label": label,
                    "fwd_ret": stock_fwd_ret,
                    "fwd_excess": excess_fwd,
                    "fwd_max_ret": stock_max_ret,
                }
            )

    return hist_rows, live_row


def fill_cross_sectional_ranks(rows: List[Dict[str, Any]]) -> None:
    """按交易日填充 ret_cs_rank 与 vol_cs_rank（纯当日截面，零泄露）。"""
    by_day: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        by_day.setdefault(r["date"], []).append(r)

    for _dt, day_rows in by_day.items():
        m = len(day_rows)
        if m <= 1:
            continue
        rets = np.array([r["features"]["ret_1d"] for r in day_rows], dtype=float)
        vols = np.array([r["features"]["vol_z20"] for r in day_rows], dtype=float)
        ret_order = np.argsort(np.argsort(rets)) / float(m - 1)
        vol_order = np.argsort(np.argsort(vols)) / float(m - 1)
        for idx, r in enumerate(day_rows):
            r["features"]["ret_cs_rank"] = float(ret_order[idx])
            r["features"]["vol_cs_rank"] = float(vol_order[idx])


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -20.0, 20.0)))


def _logit(p: np.ndarray) -> np.ndarray:
    p_c = np.clip(p, 1e-5, 1.0 - 1e-5)
    return np.log(p_c / (1.0 - p_c))


class CalibratedGBDT:
    """封装 LightGBM / XGBoost(hist+lossguide) + 混合保序/Platt 概率校准 + TreeSHAP 归因。"""

    def __init__(self) -> None:
        self.model: Any = None
        self.iso: Optional[IsotonicRegression] = None
        self.platt: Optional[LogisticRegression] = None
        self.base_rate: float = 0.2
        self.feature_importances_: np.ndarray = np.zeros(len(FEATURE_NAMES), dtype=float)

    def fit(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_cal: np.ndarray,
        y_cal: np.ndarray,
    ) -> "CalibratedGBDT":
        self.base_rate = float(np.mean(y_train)) if len(y_train) else 0.2
        if MODEL_BACKEND == "lightgbm" and lgb is not None:
            dtrain = lgb.Dataset(X_train, label=y_train, feature_name=FEATURE_NAMES)
            dval = lgb.Dataset(X_cal, label=y_cal, feature_name=FEATURE_NAMES, reference=dtrain)
            params = {
                "objective": "binary",
                "metric": "binary_logloss",
                "boosting_type": "gbdt",
                "learning_rate": 0.03,
                "num_leaves": 12,
                "max_depth": 3,
                "min_child_samples": 60,
                "subsample": 0.8,
                "subsample_freq": 1,
                "colsample_bytree": 0.7,
                "reg_alpha": 2.0,
                "reg_lambda": 10.0,
                "verbose": -1,
                "seed": 42,
                "n_jobs": 4,
            }
            self.model = lgb.train(
                params,
                dtrain,
                num_boost_round=200,
                valid_sets=[dval],
                callbacks=[lgb.early_stopping(25, verbose=False)],
            )
            imp = self.model.feature_importance(importance_type="gain").astype(float)
            self.feature_importances_ = imp / (np.sum(imp) + 1e-12)
        else:
            dtrain = xgb.DMatrix(X_train, label=y_train, feature_names=FEATURE_NAMES)
            dval = xgb.DMatrix(X_cal, label=y_cal, feature_names=FEATURE_NAMES)
            params = {
                "objective": "binary:logistic",
                "eval_metric": "logloss",
                "tree_method": "hist",
                "grow_policy": "lossguide",
                "max_leaves": 12,
                "max_depth": 3,
                "min_child_weight": 50.0,
                "learning_rate": 0.03,
                "subsample": 0.8,
                "colsample_bytree": 0.7,
                "alpha": 2.0,
                "lambda": 10.0,
                "seed": 42,
                "nthread": 4,
            }
            self.model = xgb.train(
                params,
                dtrain,
                num_boost_round=200,
                evals=[(dval, "cal")],
                early_stopping_rounds=25,
                verbose_eval=False,
            )
            raw_imp = self.model.get_score(importance_type="gain")
            imp = np.array([float(raw_imp.get(name, 0.0)) for name in FEATURE_NAMES], dtype=float)
            self.feature_importances_ = imp / (np.sum(imp) + 1e-12)

        raw_cal = self.predict_raw(X_cal)
        # 以平滑单调的 Platt Scaling 为主（85% Platt + 15% 保序微调），避免保序阶梯平台并保持校准精度
        self.iso = IsotonicRegression(y_min=0.02, y_max=0.92, out_of_bounds="clip")
        self.iso.fit(raw_cal, y_cal)

        self.platt = LogisticRegression(C=1.0, solver="lbfgs")
        self.platt.fit(_logit(raw_cal).reshape(-1, 1), y_cal)
        return self

    def predict_raw(self, X: np.ndarray) -> np.ndarray:
        if MODEL_BACKEND == "lightgbm" and lgb is not None:
            return np.asarray(self.model.predict(X), dtype=float)
        dm = xgb.DMatrix(X, feature_names=FEATURE_NAMES)
        return np.asarray(self.model.predict(dm), dtype=float)

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        raw = self.predict_raw(X)
        if self.iso is None or self.platt is None:
            return np.clip(raw, 0.01, 0.95)
        p_iso = self.iso.predict(raw)
        p_platt = self.platt.predict_proba(_logit(raw).reshape(-1, 1))[:, 1]
        blended = 0.85 * p_platt + 0.15 * p_iso
        return np.clip(blended, 0.02, 0.90)

    def explain_shap(self, X: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """返回 (phi_matrix [n, n_features], bias_vector [n])，单位为 log-odds。"""
        if MODEL_BACKEND == "lightgbm" and lgb is not None:
            contrib = np.asarray(self.model.predict(X, pred_contrib=True), dtype=float)
        else:
            dm = xgb.DMatrix(X, feature_names=FEATURE_NAMES)
            contrib = np.asarray(self.model.predict(dm, pred_contribs=True), dtype=float)
        return contrib[:, :-1], contrib[:, -1]


def rows_to_matrix(rows: List[Dict[str, Any]]) -> np.ndarray:
    mat = np.zeros((len(rows), len(FEATURE_NAMES)), dtype=float)
    for idx, r in enumerate(rows):
        f = r["features"]
        for j, name in enumerate(FEATURE_NAMES):
            v = f.get(name, 0.0)
            mat[idx, j] = float(v) if (v is not None and math.isfinite(float(v))) else 0.0
    return mat


def run_walk_forward_validation(hist_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """严格时间顺序 Expanding-Window Walk-Forward（带 Purge Gap）样本外验证。"""
    unique_dates = sorted({r["date"] for r in hist_rows})
    if len(unique_dates) < 120:
        raise RuntimeError("历史交易日不足（仅 {0} 天），无法做 Walk-Forward 验证".format(len(unique_dates)))

    # 将后约 45% 的时间段切分为 6 个严格递进的样本外测试折
    n_dates = len(unique_dates)
    oos_start_idx = max(80, int(n_dates * 0.52))
    n_folds = 6
    fold_span = max(15, (n_dates - oos_start_idx) // n_folds)

    date_to_rows: Dict[str, List[Dict[str, Any]]] = {}
    for r in hist_rows:
        date_to_rows.setdefault(r["date"], []).append(r)

    oos_records: List[Dict[str, Any]] = []
    fold_summaries: List[Dict[str, Any]] = []

    for k in range(n_folds):
        test_start = oos_start_idx + k * fold_span
        test_end = n_dates if k == n_folds - 1 else min(n_dates, test_start + fold_span)
        if test_start >= n_dates or test_end - test_start < 5:
            break

        train_end = test_start - PURGE_GAP_DAYS
        if train_end < 60:
            continue

        # 校准集取训练窗口尾部 22%（同样保留 Purge Gap 防泄露）
        cal_len = max(18, int(train_end * 0.22))
        core_end = train_end - cal_len - PURGE_GAP_DAYS
        if core_end < 35:
            continue

        core_dates = unique_dates[:core_end]
        cal_dates = unique_dates[core_end + PURGE_GAP_DAYS : train_end]
        test_dates = unique_dates[test_start:test_end]

        core_rows = [r for d in core_dates for r in date_to_rows.get(d, [])]
        cal_rows = [r for d in cal_dates for r in date_to_rows.get(d, [])]
        test_rows = [r for d in test_dates for r in date_to_rows.get(d, [])]
        if len(core_rows) < 200 or len(cal_rows) < 80 or len(test_rows) < 50:
            continue

        X_tr = rows_to_matrix(core_rows)
        y_tr = np.array([r["label"] for r in core_rows], dtype=int)
        X_cal = rows_to_matrix(cal_rows)
        y_cal = np.array([r["label"] for r in cal_rows], dtype=int)
        X_te = rows_to_matrix(test_rows)
        y_te = np.array([r["label"] for r in test_rows], dtype=int)

        if len(np.unique(y_tr)) < 2 or len(np.unique(y_cal)) < 2 or len(np.unique(y_te)) < 2:
            continue

        clf = CalibratedGBDT().fit(X_tr, y_tr, X_cal, y_cal)
        raw_p = clf.predict_raw(X_te)
        cal_p = clf.predict_proba(X_te)

        fold_auc = float(roc_auc_score(y_te, cal_p))
        fold_brier = float(brier_score_loss(y_te, cal_p))
        fold_summaries.append(
            {
                "fold": k + 1,
                "period": "{0} ~ {1}".format(test_dates[0], test_dates[-1]),
                "samples": len(test_rows),
                "auc": round(fold_auc, 4),
                "brier": round(fold_brier, 4),
                "base_rate": round(float(np.mean(y_te)) * 100.0, 2),
            }
        )

        for idx, r in enumerate(test_rows):
            oos_records.append(
                {
                    "date": r["date"],
                    "sym": r["sym"],
                    "raw_prob": float(raw_p[idx]),
                    "prob": float(cal_p[idx]),
                    "label": int(r["label"]),
                    "fwd_ret": float(r["fwd_ret"]),
                    "fwd_excess": float(r["fwd_excess"]),
                    "fwd_max_ret": float(r["fwd_max_ret"]),
                }
            )

    if not oos_records:
        raise RuntimeError("Walk-Forward 未产生有效样本外记录")

    y_all = np.array([r["label"] for r in oos_records], dtype=int)
    p_raw = np.array([r["raw_prob"] for r in oos_records], dtype=float)
    p_cal = np.array([r["prob"] for r in oos_records], dtype=float)

    base_rate = float(np.mean(y_all))
    auc = float(roc_auc_score(y_all, p_cal))
    pr_auc = float(average_precision_score(y_all, p_cal))
    brier_raw = float(brier_score_loss(y_all, p_raw))
    brier_cal = float(brier_score_loss(y_all, p_cal))

    # 校准曲线（分 8 个等频分位桶）
    n_bins = 8
    quantiles = np.linspace(0.0, 1.0, n_bins + 1)
    edges = np.unique(np.quantile(p_cal, quantiles))
    calib_bins: List[Dict[str, Any]] = []
    for b in range(len(edges) - 1):
        lo, hi = float(edges[b]), float(edges[b + 1])
        mask = (p_cal >= lo) & (p_cal <= hi if b == len(edges) - 2 else p_cal < hi)
        if int(np.sum(mask)) < 20:
            continue
        sub_excess = [oos_records[i]["fwd_excess"] for i in np.where(mask)[0]]
        calib_bins.append(
            {
                "pred_prob": round(float(np.mean(p_cal[mask])) * 100.0, 2),
                "actual_rate": round(float(np.mean(y_all[mask])) * 100.0, 2),
                "avg_excess": round(float(np.mean(sub_excess)) * 100.0, 2),
                "count": int(np.sum(mask)),
            }
        )

    # 模拟样本外“每日选 Top 10 等权持有 5 日”策略回测（非重叠每 5 交易日调仓统计净值 + 每日滚窗统计胜率）
    oos_by_day: Dict[str, List[Dict[str, Any]]] = {}
    for r in oos_records:
        oos_by_day.setdefault(r["date"], []).append(r)
    oos_days = sorted(oos_by_day.keys())

    top10_hits: List[int] = []
    top10_excess_all: List[float] = []
    top10_ret_all: List[float] = []
    top10_max_all: List[float] = []

    for d in oos_days:
        day_list = sorted(oos_by_day[d], key=lambda x: x["prob"], reverse=True)[:10]
        if len(day_list) < 3:
            continue
        for item in day_list:
            top10_hits.append(item["label"])
            top10_excess_all.append(item["fwd_excess"])
            top10_ret_all.append(item["fwd_ret"])
            top10_max_all.append(item["fwd_max_ret"])

    # 非重叠每 5 个交易日调仓一次，构造严格可执行的样本外累计净值曲线（扣除双边 0.25% 交易成本）
    nav_top10 = 1.0
    nav_pool = 1.0
    nav_excess = 1.0
    equity_curve: List[Dict[str, Any]] = []
    cost = 0.0025
    rebal_indices = list(range(0, len(oos_days), HORIZON_DAYS))
    for idx in rebal_indices:
        d = oos_days[idx]
        day_all = oos_by_day[d]
        if len(day_all) < 5:
            continue
        day_top = sorted(day_all, key=lambda x: x["prob"], reverse=True)[:10]
        r_top = float(np.mean([x["fwd_ret"] for x in day_top])) - cost
        r_pool = float(np.mean([x["fwd_ret"] for x in day_all])) - cost
        r_exc = float(np.mean([x["fwd_excess"] for x in day_top])) - cost
        nav_top10 *= max(0.5, 1.0 + r_top)
        nav_pool *= max(0.5, 1.0 + r_pool)
        nav_excess *= max(0.5, 1.0 + r_exc)
        equity_curve.append(
            {
                "date": d,
                "top10_nav": round(nav_top10, 4),
                "pool_nav": round(nav_pool, 4),
                "excess_nav": round(nav_excess, 4),
                "period_excess": round(r_exc * 100.0, 2),
                "period_hit": round(float(np.mean([x["label"] for x in day_top])) * 100.0, 1),
            }
        )

    # 概率分档历史实证表现
    prob_buckets = []
    bucket_defs = [
        ("高置信 (≥45%)", 0.45, 1.01),
        ("中高 (35%–45%)", 0.35, 0.45),
        ("中等 (25%–35%)", 0.25, 0.35),
        ("偏低 (<25%)", 0.0, 0.25),
    ]
    for label_txt, lo, hi in bucket_defs:
        sub = [r for r in oos_records if lo <= r["prob"] < hi]
        if not sub:
            continue
        prob_buckets.append(
            {
                "bucket": label_txt,
                "count": len(sub),
                "hit_rate": round(float(np.mean([x["label"] for x in sub])) * 100.0, 1),
                "avg_excess": round(float(np.mean([x["fwd_excess"] for x in sub])) * 100.0, 2),
                "avg_max_ret": round(float(np.mean([x["fwd_max_ret"] for x in sub])) * 100.0, 2),
            }
        )

    top10_hit_rate = float(np.mean(top10_hits)) if top10_hits else base_rate
    lift = top10_hit_rate / max(base_rate, 1e-6)

    # 最大回撤（基于超额净值曲线）
    peak = 1.0
    max_dd = 0.0
    for pt in equity_curve:
        peak = max(peak, pt["excess_nav"])
        dd = (pt["excess_nav"] - peak) / peak
        if dd < max_dd:
            max_dd = dd

    return {
        "oos_start": oos_days[0],
        "oos_end": oos_days[-1],
        "oos_days": len(oos_days),
        "oos_samples": len(oos_records),
        "base_rate": round(base_rate * 100.0, 2),
        "auc": round(auc, 4),
        "pr_auc": round(pr_auc, 4),
        "brier_raw": round(brier_raw, 4),
        "brier_cal": round(brier_cal, 4),
        "top10_hit_rate": round(top10_hit_rate * 100.0, 2),
        "top10_lift": round(lift, 2),
        "top10_avg_excess": round(float(np.mean(top10_excess_all)) * 100.0, 2) if top10_excess_all else 0.0,
        "top10_avg_ret": round(float(np.mean(top10_ret_all)) * 100.0, 2) if top10_ret_all else 0.0,
        "top10_avg_max_ret": round(float(np.mean(top10_max_all)) * 100.0, 2) if top10_max_all else 0.0,
        "excess_cum_ret": round((nav_excess - 1.0) * 100.0, 2),
        "top10_cum_ret": round((nav_top10 - 1.0) * 100.0, 2),
        "pool_cum_ret": round((nav_pool - 1.0) * 100.0, 2),
        "excess_max_dd": round(max_dd * 100.0, 2),
        "folds": fold_summaries,
        "calibration_curve": calib_bins,
        "prob_buckets": prob_buckets,
        "equity_curve": equity_curve,
    }


def read_style_regime() -> Dict[str, Any]:
    """联动看板现有情绪温度计，生成小盘风格环境门控提示。"""
    regime = {
        "status": "中性震荡",
        "level": "neutral",
        "csi1000_score": None,
        "csi1000_zone": None,
        "gz2000_score": None,
        "gz2000_zone": None,
        "hs300_score": None,
        "advice": "小盘风格中性，建议精选低位放量与板块共振标的，控制单票仓位。",
    }
    if not SENTIMENT_JSON.is_file():
        return regime
    try:
        panel = json.loads(SENTIMENT_JSON.read_text(encoding="utf-8"))
        by_code = {item.get("code"): item for item in (panel.get("indices") or [])}
        c1000 = by_code.get("SH.000852")
        g2000 = by_code.get("SZ.399303")
        hs300 = by_code.get("SH.000300")
        if c1000:
            regime["csi1000_score"] = c1000.get("score")
            regime["csi1000_zone"] = c1000.get("zone")
        if g2000:
            regime["gz2000_score"] = g2000.get("score")
            regime["gz2000_zone"] = g2000.get("zone")
        if hs300:
            regime["hs300_score"] = hs300.get("score")

        scores = [x for x in (regime["csi1000_score"], regime["gz2000_score"]) if x is not None]
        if scores:
            avg_s = float(np.mean(scores))
            rel = (avg_s - float(hs300["score"])) if hs300 and hs300.get("score") is not None else 0.0
            if avg_s >= 75:
                regime["status"] = "过热警示"
                regime["level"] = "hot"
                regime["advice"] = "小盘情绪偏热（温度 {0:.1f}），高位追涨盈亏比下降，谨防退潮踩踏。".format(avg_s)
            elif avg_s <= 25:
                regime["status"] = "冰点试错"
                regime["level"] = "cold"
                regime["advice"] = "小盘处于冰点/恐慌区（温度 {0:.1f}），量能偏弱，宜轻仓博弈底部首放量反攻。".format(avg_s)
            elif rel >= 5.0:
                regime["status"] = "小盘占优"
                regime["level"] = "favorable"
                regime["advice"] = "小盘情绪强于大盘（中证1000/国证2000 均温 {0:.1f}），策略胜率环境较友好。".format(avg_s)
            else:
                regime["status"] = "中性震荡"
                regime["level"] = "neutral"
                regime["advice"] = "小盘情绪中性（均温 {0:.1f}），优先关注板块共振且无长上影线的真突破标的。".format(avg_s)
    except Exception:
        pass
    return regime


def build_signal_tags(
    snap: Dict[str, Any],
    feats: Dict[str, Any],
    ind_info: Optional[Dict[str, Any]],
    lhb_info: Optional[Dict[str, Any]],
) -> Tuple[List[str], List[str]]:
    """生成可读的正向触发信号标签 + 风险预警标签。"""
    signals: List[str] = []
    risks: List[str] = []

    if feats["vol_z20"] >= 2.0:
        signals.append("放量 {0:.1f}σ".format(feats["vol_z20"]))
    elif feats["vol_z20"] >= 1.2:
        signals.append("量能放大 {0:.1f}σ".format(feats["vol_z20"]))

    if feats["atr_ratio"] >= 1.7:
        signals.append("波动突破 {0:.1f}x ATR".format(feats["atr_ratio"]))

    if feats["dist_high_20"] >= -0.015:
        signals.append("突破20日高点")
    elif feats["pos_60d"] <= 0.35:
        signals.append("60日低位启动")

    if feats["close_pos"] >= 0.85 and feats["ret_1d"] > 0.02:
        signals.append("光头强收")

    if feats["vol_ratio_5_20"] >= 1.45:
        signals.append("5日持续堆量")

    if ind_info and ind_info.get("rank_pct", 0) >= 80:
        signals.append("板块共振 Top{0}%".format(max(1, int(round(100 - ind_info["rank_pct"])))))

    if (snap.get("main_net_pct") or 0) >= 8.0:
        signals.append("主力净流入 {0:+.1f}%".format(snap["main_net_pct"]))

    if lhb_info:
        net_yi = lhb_info.get("net_yi") or 0.0
        if net_yi > 0:
            signals.append("近期龙虎榜净买 {0:+.2f}亿".format(net_yi))
        else:
            risks.append("近期龙虎榜净卖 {0:.2f}亿".format(net_yi))

    # 风险提示
    if feats["upper_shadow"] >= 0.38:
        risks.append("长上影抛压")
    if feats["pos_60d"] >= 0.90 and feats["excess_ret_20d"] >= 0.25:
        risks.append("阶段高位追涨风险")
    if feats["bias_20"] >= 0.16:
        risks.append("20日乖离偏大")
    if (snap.get("turnover_rate") or 0) >= 22.0:
        risks.append("高换手分歧 ({0:.1f}%)".format(snap["turnover_rate"]))
    if (snap.get("main_net_pct") or 0) <= -8.0:
        risks.append("主力资金净流出")
    if feats["up_days_5"] >= 4 and feats["excess_ret_5d"] >= 0.15:
        risks.append("连涨获利盘偏重")

    return signals[:4], risks[:3]


def format_shap_contributions(
    phi: np.ndarray,
    bias: float,
    cal_prob: float,
    base_rate: float,
    feats: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """把 TreeSHAP log-odds 贡献折算为直观的概率百分点贡献，便于可视化展示。"""
    total_logit = float(bias + np.sum(phi))
    raw_deltas = np.array(
        [float(_sigmoid(total_logit) - _sigmoid(total_logit - phi[j])) for j in range(len(phi))],
        dtype=float,
    )
    delta_sum = float(np.sum(raw_deltas))
    target_diff = float(cal_prob - base_rate)
    if abs(delta_sum) > 1e-6:
        scaled = raw_deltas * (target_diff / delta_sum)
    else:
        scaled = raw_deltas

    order = np.argsort(np.abs(scaled))[::-1][:8]
    out: List[Dict[str, Any]] = []
    for j in order:
        name = FEATURE_NAMES[int(j)]
        val = feats.get(name, 0.0)
        # 按维度格式化原始因子值
        if name in (
            "ret_1d",
            "excess_ret_1d",
            "excess_ret_3d",
            "excess_ret_5d",
            "excess_ret_20d",
            "amp_1d",
            "volat_20d",
            "body_ratio",
            "gap_open",
            "dist_high_20",
            "dist_high_60",
            "bias_20",
            "ma_align",
            "bench_ret_5d",
            "bench_ret_20d",
            "bench_volat_20d",
        ):
            val_fmt = "{0:+.1f}%".format(val * 100.0)
        elif name in ("pos_60d", "pos_120d", "close_pos", "upper_shadow", "ret_cs_rank", "vol_cs_rank"):
            val_fmt = "{0:.0f}%".format(val * 100.0)
        elif name == "up_days_5":
            val_fmt = "{0:.0f}天".format(val)
        else:
            val_fmt = "{0:.2f}".format(val)

        out.append(
            {
                "feature": name,
                "label": FEATURE_LABELS[name],
                "group": FEATURE_GROUPS[name],
                "value": val_fmt,
                "contrib_pct": round(float(scaled[int(j)]) * 100.0, 2),
            }
        )
    return out


def main() -> None:
    t_start = time.time()
    print("[1/6] 抓取全市场 A 股截面快照与龙虎榜...")
    all_stocks = fetch_ashare_snapshot()
    if len(all_stocks) < 1000:
        raise RuntimeError("A 股快照数量异常（仅 {0} 只）".format(len(all_stocks)))

    ind_stats = compute_industry_stats(all_stocks)
    lhb_map = fetch_recent_lhb(days_back=5)

    # 筛选 20–100 亿小市值样本池 + 硬风控排雷
    in_mcap: List[Dict[str, Any]] = []
    passed_risk: List[Dict[str, Any]] = []
    for s in all_stocks:
        mcap = s.get("total_mcap_yi")
        fmcap = s.get("float_mcap_yi")
        if mcap is None or not (MIN_MCAP_YI <= mcap <= MAX_MCAP_YI):
            continue
        in_mcap.append(s)
        if _is_excluded_name(s["name"]):
            continue
        if fmcap is None or fmcap < MIN_FLOAT_MCAP_YI:
            continue
        if s["price"] is None or s["price"] <= 0:
            continue
        if s["amount_yi"] is None or s["amount_yi"] < MIN_DAILY_AMOUNT_YI:
            continue
        # 剔除当日一字涨停（无真实换手买点）
        o, h, l, pct = s.get("open"), s.get("high"), s.get("low"), s.get("pct_chg")
        if o and h and l and abs(o - h) <= 1e-6 and abs(h - l) <= 1e-6 and (pct or 0) >= 9.5:
            continue
        passed_risk.append(s)

    print(
        "      全市场 {0} 只 | 20-100亿 {1} 只 | 硬风控后 {2} 只 | 近期龙虎榜 {3} 只".format(
            len(all_stocks), len(in_mcap), len(passed_risk), len(lhb_map)
        )
    )

    print("[2/6] 加载中证1000基准日线...")
    bench_map, latest_date = fetch_benchmark_bars()
    bench_dates = sorted(bench_map.keys())
    bench_open = np.array([bench_map[d][0] for d in bench_dates], dtype=float)
    bench_close = np.array([bench_map[d][1] for d in bench_dates], dtype=float)
    bench_idx_map = {d: i for i, d in enumerate(bench_dates)}

    bench_ret1 = np.zeros(len(bench_dates), dtype=float)
    bench_ret1[1:] = bench_close[1:] / bench_close[:-1] - 1.0
    bench_ret3 = np.zeros(len(bench_dates), dtype=float)
    bench_ret3[3:] = bench_close[3:] / bench_close[:-3] - 1.0
    bench_ret5 = np.zeros(len(bench_dates), dtype=float)
    bench_ret5[5:] = bench_close[5:] / bench_close[:-5] - 1.0
    bench_ret20 = np.zeros(len(bench_dates), dtype=float)
    bench_ret20[20:] = bench_close[20:] / bench_close[:-20] - 1.0
    bench_vol20 = np.zeros(len(bench_dates), dtype=float)
    for i in range(20, len(bench_dates)):
        bench_vol20[i] = float(np.std(bench_ret1[i - 20 : i]))

    print("      中证1000 最新交易日: {0}（共 {1} 根日K）".format(latest_date, len(bench_dates)))

    # 构建（1）无偏行业分层小盘训练池 + （2）今日快照初筛异常波动候选池
    rng = random.Random(20260401)  # 固定种子，确保训练池稳定可复现
    by_industry: Dict[str, List[Dict[str, Any]]] = {}
    for s in passed_risk:
        by_industry.setdefault(s["industry"], []).append(s)

    train_pool: List[Dict[str, Any]] = []
    # 优先复用已有缓存中的小盘标的（加速且保持面板稳定）
    kline_cache = load_kline_cache()
    snap_by_sym = {s["qq_sym"]: s for s in passed_risk}
    cached_valid = [snap_by_sym[sym] for sym in kline_cache.keys() if sym in snap_by_sym]
    seen_train = set()
    for s in cached_valid[:TRAIN_PANEL_TARGET]:
        train_pool.append(s)
        seen_train.add(s["qq_sym"])

    if len(train_pool) < TRAIN_PANEL_TARGET:
        # 按行业轮询均匀抽样，避免集中在单一板块
        ind_keys = sorted(by_industry.keys())
        for k in ind_keys:
            by_industry[k].sort(key=lambda x: x["code"])
            rng.shuffle(by_industry[k])
        cursor = {k: 0 for k in ind_keys}
        while len(train_pool) < TRAIN_PANEL_TARGET:
            added = False
            for k in ind_keys:
                lst = by_industry[k]
                while cursor[k] < len(lst) and lst[cursor[k]]["qq_sym"] in seen_train:
                    cursor[k] += 1
                if cursor[k] < len(lst):
                    s = lst[cursor[k]]
                    cursor[k] += 1
                    train_pool.append(s)
                    seen_train.add(s["qq_sym"])
                    added = True
                    if len(train_pool) >= TRAIN_PANEL_TARGET:
                        break
            if not added:
                break

    # 今日实时快照初筛：综合量比、振幅、涨幅、换手、主力资金与龙虎榜选出今日最活跃异常候选
    def _live_prescore(s: Dict[str, Any]) -> float:
        vr = min(s.get("volume_ratio") or 1.0, 6.0)
        amp = min(s.get("amplitude") or 0.0, 20.0)
        pct = s.get("pct_chg") or 0.0
        turn = min(s.get("turnover_rate") or 0.0, 25.0)
        m_pct = max(-15.0, min(s.get("main_net_pct") or 0.0, 25.0))
        lhb_bonus = 1.5 if s["code"] in lhb_map else 0.0
        return (
            (vr - 1.0) * 1.4
            + amp * 0.18
            + max(pct, -3.0) * 0.28
            + turn * 0.06
            + m_pct * 0.05
            + lhb_bonus
        )

    live_candidates_raw = [
        s
        for s in passed_risk
        if (
            (s.get("volume_ratio") or 0) >= 1.45
            or (s.get("amplitude") or 0) >= 6.0
            or (s.get("pct_chg") or 0) >= 3.0
            or (s.get("main_net_pct") or 0) >= 6.0
            or s["code"] in lhb_map
        )
    ]
    live_candidates_raw.sort(key=_live_prescore, reverse=True)
    live_candidates = live_candidates_raw[:LIVE_CANDIDATE_MAX]

    target_syms = list({s["qq_sym"] for s in train_pool} | {s["qq_sym"] for s in live_candidates})
    print("[3/6] 并发增量拉取 {0} 只小市值个股 500 日前复权 K 线...".format(len(target_syms)))
    kline_cache = update_kline_cache(kline_cache, target_syms, latest_date)
    save_kline_cache(kline_cache, latest_date)

    print("[4/6] 构造异常波动多维特征与 5 日超额收益标签...")
    hist_rows: List[Dict[str, Any]] = []
    live_rows: List[Dict[str, Any]] = []

    train_sym_set = {s["qq_sym"] for s in train_pool}
    live_sym_set = {s["qq_sym"] for s in live_candidates}

    for sym in target_syms:
        bars = kline_cache.get(sym) or []
        if len(bars) < MIN_HISTORY_BARS:
            continue
        h_rows, l_row = build_stock_feature_rows(
            sym=sym,
            bars=bars,
            bench_dates=bench_dates,
            bench_open=bench_open,
            bench_close=bench_close,
            bench_idx_map=bench_idx_map,
            bench_ret1=bench_ret1,
            bench_ret3=bench_ret3,
            bench_ret5=bench_ret5,
            bench_ret20=bench_ret20,
            bench_vol20=bench_vol20,
            include_live=(sym in live_sym_set),
        )
        if sym in train_sym_set:
            hist_rows.extend(h_rows)
        if l_row is not None and l_row["date"] == latest_date and l_row["is_anomaly"]:
            live_rows.append(l_row)

    # 填充同日横截面排名（历史与实时分别按交易日计算，零泄露）
    fill_cross_sectional_ranks(hist_rows)
    fill_cross_sectional_ranks(live_rows)

    print(
        "      历史异常波动样本: {0} 条 | 今日确认触发异动候选: {1} 只".format(
            len(hist_rows), len(live_rows)
        )
    )
    if len(hist_rows) < 600:
        raise RuntimeError("历史异常波动训练样本不足（仅 {0} 条）".format(len(hist_rows)))

    print("[5/6] 执行 Walk-Forward 样本外滚动回测与概率校准验证...")
    wf_metrics = run_walk_forward_validation(hist_rows)
    print(
        "      OOS AUC={0:.4f} | Brier={1:.4f} (原始 {2:.4f}) | Top10胜率={3:.1f}% vs 基准={4:.1f}% ({5:.2f}x)".format(
            wf_metrics["auc"],
            wf_metrics["brier_cal"],
            wf_metrics["brier_raw"],
            wf_metrics["top10_hit_rate"],
            wf_metrics["base_rate"],
            wf_metrics["top10_lift"],
        )
    )

    print("[6/6] 拟合最终校准生产模型并预测今日 Top 10 与 SHAP 归因...")
    unique_dates = sorted({r["date"] for r in hist_rows})
    cal_len = max(25, int(len(unique_dates) * 0.22))
    core_end = len(unique_dates) - cal_len - PURGE_GAP_DAYS
    core_date_set = set(unique_dates[:core_end])
    cal_date_set = set(unique_dates[core_end + PURGE_GAP_DAYS :])

    core_rows = [r for r in hist_rows if r["date"] in core_date_set]
    cal_rows = [r for r in hist_rows if r["date"] in cal_date_set]

    X_core = rows_to_matrix(core_rows)
    y_core = np.array([r["label"] for r in core_rows], dtype=int)
    X_cal = rows_to_matrix(cal_rows)
    y_cal = np.array([r["label"] for r in cal_rows], dtype=int)

    prod_model = CalibratedGBDT().fit(X_core, y_core, X_cal, y_cal)

    # 配套风控头：预测未来 5 日相对中证1000回撤超额 <= -5% 的下行风险概率
    y_dn_core = np.array([1 if r["fwd_excess"] <= -TARGET_EXCESS_RET else 0 for r in core_rows], dtype=int)
    y_dn_cal = np.array([1 if r["fwd_excess"] <= -TARGET_EXCESS_RET else 0 for r in cal_rows], dtype=int)
    risk_model = CalibratedGBDT().fit(X_core, y_dn_core, X_cal, y_dn_cal)

    # 特征重要性 Top 12
    imp_pairs = sorted(
        [
            {
                "feature": FEATURE_NAMES[i],
                "label": FEATURE_LABELS[FEATURE_NAMES[i]],
                "group": FEATURE_GROUPS[FEATURE_NAMES[i]],
                "importance": round(float(prod_model.feature_importances_[i]) * 100.0, 2),
            }
            for i in range(len(FEATURE_NAMES))
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )[:12]

    # 对今日异动候选进行预测与 TreeSHAP 解释
    ranked_items: List[Dict[str, Any]] = []
    if live_rows:
        X_live = rows_to_matrix(live_rows)
        probs = prod_model.predict_proba(X_live)
        raw_probs = prod_model.predict_raw(X_live)
        crash_probs = risk_model.predict_proba(X_live)
        phi_mat, bias_vec = prod_model.explain_shap(X_live)

        base_rate_dec = wf_metrics["base_rate"] / 100.0
        for idx, lrow in enumerate(live_rows):
            sym = lrow["sym"]
            snap = snap_by_sym.get(sym)
            if not snap:
                continue
            prob = float(probs[idx])
            crash_p = float(crash_probs[idx])
            feats = lrow["features"]
            ind_info = ind_stats.get(snap["industry"])
            lhb_info = lhb_map.get(snap["code"])
            sig_tags, risk_tags = build_signal_tags(snap, feats, ind_info, lhb_info)
            if crash_p >= 0.35 and "下行波动风险较高" not in risk_tags:
                risk_tags = (risk_tags + ["下行波动风险较高"])[:3]
            shap_list = format_shap_contributions(
                phi_mat[idx], float(bias_vec[idx]), prob, base_rate_dec, feats
            )

            # 取最近 60 根 K 线供前端个股详情图直接渲染
            kbars = (kline_cache.get(sym) or [])[-60:]
            mini_bars = [
                {
                    "date": b[0],
                    "open": round(b[1], 3),
                    "close": round(b[2], 3),
                    "high": round(b[3], 3),
                    "low": round(b[4], 3),
                    "volume": round(b[5], 1),
                }
                for b in kbars
            ]

            ranked_items.append(
                {
                    "code": snap["code"],
                    "std_code": snap["std_code"],
                    "name": snap["name"],
                    "industry": snap["industry"],
                    "industry_pct": ind_info["median_pct"] if ind_info else None,
                    "industry_rank": ind_info["rank_pct"] if ind_info else None,
                    "price": round(snap["price"], 2),
                    "pct_chg": round(snap["pct_chg"], 2) if snap["pct_chg"] is not None else 0.0,
                    "total_mcap_yi": snap["total_mcap_yi"],
                    "float_mcap_yi": snap["float_mcap_yi"],
                    "amount_yi": snap["amount_yi"],
                    "turnover_rate": round(snap["turnover_rate"], 2) if snap["turnover_rate"] is not None else None,
                    "volume_ratio": round(snap["volume_ratio"], 2) if snap["volume_ratio"] is not None else None,
                    "main_net_yi": snap["main_net_yi"],
                    "main_net_pct": snap["main_net_pct"],
                    "lhb": lhb_info,
                    "prob": round(prob * 100.0, 1),
                    "crash_prob": round(crash_p * 100.0, 1),
                    "edge_ratio": round(prob / max(crash_p, 0.05), 2),
                    "raw_prob": round(float(raw_probs[idx]) * 100.0, 1),
                    "lift_vs_base": round(prob / max(base_rate_dec, 1e-6), 2),
                    "anomaly_score": round(feats["anomaly_score"], 2),
                    "vol_z20": round(feats["vol_z20"], 2),
                    "atr_ratio": round(feats["atr_ratio"], 2),
                    "pos_60d": round(feats["pos_60d"] * 100.0, 1),
                    "excess_ret_1d": round(feats["excess_ret_1d"] * 100.0, 2),
                    "signals": sig_tags,
                    "risks": risk_tags,
                    "shap": shap_list,
                    "bars": mini_bars,
                }
            )

    ranked_items.sort(key=lambda x: (x["prob"], x["anomaly_score"]), reverse=True)
    top_candidates = ranked_items[:20]
    for idx, item in enumerate(top_candidates):
        item["rank"] = idx + 1

    engine_name = (
        "LightGBM 截面模型 + 保序/Platt 校准"
        if MODEL_BACKEND == "lightgbm"
        else "XGBoost (Hist/Lossguide) 截面模型 + 保序/Platt 校准"
    )

    panel = {
        "asof": latest_date,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_sec": round(time.time() - t_start, 1),
        "model": {
            "backend": MODEL_BACKEND,
            "engine_name": engine_name,
            "target_desc": "T+1 开盘买入，未来 5 个交易日相对中证1000 超额收益 ≥ 5%",
            "mcap_desc": "总市值 {0:.0f}–{1:.0f} 亿 · 流通市值 ≥ {2:.0f} 亿 · 日成交额 ≥ 5000 万".format(
                MIN_MCAP_YI, MAX_MCAP_YI, MIN_FLOAT_MCAP_YI
            ),
            "feature_count": len(FEATURE_NAMES),
            "train_samples": len(hist_rows),
            "train_stocks": len(train_pool),
            "purge_gap_days": PURGE_GAP_DAYS,
        },
        "funnel": {
            "market_total": len(all_stocks),
            "in_mcap_range": len(in_mcap),
            "after_risk_filter": len(passed_risk),
            "live_prescreened": len(live_candidates),
            "confirmed_anomaly": len(live_rows),
            "output_top": min(10, len(top_candidates)),
        },
        "style_regime": read_style_regime(),
        "validation": wf_metrics,
        "feature_importance": imp_pairs,
        "candidates": top_candidates,
        "disclaimer": (
            "本页面基于历史量价特征与 Walk-Forward 样本外滚动建模，输出经概率校准的条件上涨概率，"
            "旨在区分小市值异动中的延续信号与诱多陷阱。公开数据源历史样本池基于当前市值区间构建（存在轻微幸存者效应），"
            "且小盘股受流动性与情绪风格影响极大，所有结果仅供量化研究参考，不构成任何投资建议。"
        ),
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = PANEL_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(panel, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(str(tmp), str(PANEL_PATH))
    print("完成！耗时 {0:.1f}s，已写入 {1}".format(time.time() - t_start, PANEL_PATH.name))
    for item in top_candidates[:10]:
        print(
            "  #{0:2d} {1} {2:6s} | 概率 {3:5.1f}% ({4:.2f}x) | 现价 {5:6.2f} ({6:+5.2f}%) | 市值 {7:5.1f}亿 | {8}".format(
                item["rank"],
                item["code"],
                item["name"],
                item["prob"],
                item["lift_vs_base"],
                item["price"],
                item["pct_chg"],
                item["total_mcap_yi"],
                " / ".join(item["signals"][:3]),
            )
        )


if __name__ == "__main__":
    main()
