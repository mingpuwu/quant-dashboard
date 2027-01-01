#!/usr/bin/env python3
"""因子体检：调用 vendored daily_stock_analysis 的纯计算内核，落盘 factor_panel.json。

只做计算，不联网、不调 LLM。数据来自本地缓存：
  - data/smallcap_anomaly_panel.json  候选股池（Top N）
  - data/smallcap_kline_cache.json    日 K 缓存（前复权，500 根）

必须用 Python 3.10+ 运行（pydantic v2 / typing.Literal 依赖），例如：
    python backend/fetch_factor_panel.py

用法：
    python fetch_factor_panel.py            # 用默认候选池
    python fetch_factor_panel.py --top 20   # 指定数量
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BACKEND = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DASHBOARD_DATA_DIR", BACKEND / "data"))
VENDOR = BACKEND.parent.parent / "vendor" / "daily_stock_analysis"

SMALLCAP_JSON = DATA_DIR / "smallcap_anomaly_panel.json"
KLINE_CACHE = DATA_DIR / "smallcap_kline_cache.json"
OUT_JSON = DATA_DIR / "factor_panel.json"

MIN_BARS = 60          # 至少 60 根才有意义的形态/趋势判断
DEFAULT_TOP = 20
REFRESH_BARS = 30      # 增量拉取最近 30 根前复权日 K 与本地缓存合并
MAX_CACHE_BARS = 520

# 直连，绕过 Windows 失效系统代理
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}

# 环境自检：本脚本必须在 3.10+ 下运行
if sys.version_info < (3, 10):
    sys.exit(
        "需要 Python 3.10+（DSA 内核依赖 pydantic v2 / typing.Literal）。\n"
        "当前: {0}.{1}.{2}\n"
        "请用 Python 3.10+ 解释器运行: python backend/fetch_factor_panel.py".format(
            *sys.version_info[:3]
        )
    )

if not VENDOR.is_dir():
    sys.exit("缺少 vendored 内核: {0}".format(VENDOR))

sys.path.insert(0, str(VENDOR))

import pandas as pd  # noqa: E402

# ---------------------------------------------------------------------------
# src.stock_analyzer 只有一处调用 get_config().bias_threshold，而真实的
# src.config 会连锁导入 data_provider（tenacity/akshare/efinance 等重依赖）。
# 我们只需要一个标量阈值，因此注入一个最小 shim，避免拖进整套配置链。
# 必须在 import stock_analyzer 之前完成。
# ---------------------------------------------------------------------------
import types  # noqa: E402

if "src.config" not in sys.modules:
    _config_shim = types.ModuleType("src.config")

    class _MinimalConfig:
        """与 src/config.py 的 bias_threshold 默认值保持一致。"""

        bias_threshold = 5.0

    _config_shim.get_config = lambda: _MinimalConfig()
    _config_shim.Config = _MinimalConfig
    sys.modules["src.config"] = _config_shim

from src.core.candlestick_patterns import (  # noqa: E402
    detect_candlestick_patterns,
    select_report_patterns,
)
from src.quant_factors import compute_quant_factors  # noqa: E402
from src.schemas.decision_scale import (  # noqa: E402
    action_for_score,
    decision_band_for_score,
)
from src.stock_analyzer import analyze_stock  # noqa: E402


def load_json(path: Path, label: str) -> Dict[str, Any]:
    if not path.is_file():
        raise SystemExit("缺少 {0}: {1}".format(label, path))
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit("无法读取 {0}: {1}".format(path.name, exc))


def cache_key(std_code: str) -> str:
    """SZ.000721 -> sz000721（与 smallcap_kline_cache 的键一致）。"""
    return str(std_code or "").replace(".", "").lower()


def _http_get_json(url: str, timeout: float = 10.0, retries: int = 2) -> Any:
    last_err: Optional[Exception] = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=_HEADERS)
            with _OPENER.open(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw)
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if attempt + 1 < retries:
                time.sleep(0.3 * (attempt + 1))
    if last_err is not None:
        raise last_err
    return None


def _parse_raw_bars(raw_bars: List[Any]) -> List[List[Any]]:
    parsed: List[List[Any]] = []
    for row in raw_bars or []:
        if not isinstance(row, (list, tuple)) or len(row) < 6:
            continue
        day = str(row[0])[:10]
        try:
            o, c, h, l, v = float(row[1]), float(row[2]), float(row[3]), float(row[4]), float(row[5])
        except (TypeError, ValueError):
            continue
        if not day or o <= 0 or c <= 0 or h <= 0 or l <= 0:
            continue
        parsed.append([day, o, c, h, l, v])
    parsed.sort(key=lambda x: x[0])
    dedup: List[List[Any]] = []
    for bar in parsed:
        if dedup and dedup[-1][0] == bar[0]:
            dedup[-1] = bar
        else:
            dedup.append(bar)
    return dedup


def fetch_latest_kline(qq_sym: str, bars_n: int = REFRESH_BARS) -> List[List[Any]]:
    """拉取最新前复权日 K：[date, open, close, high, low, volume]（腾讯主源 + 新浪兜底）。"""
    urls = (
        "https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get?param={0},day,,,{1},qfq".format(qq_sym, int(bars_n)),
        "https://web.ifzq.gtimg.cn/appstock/app/kline/kline?param={0},day,,,{1}".format(qq_sym, int(bars_n)),
    )
    for url in urls:
        try:
            payload = _http_get_json(url, timeout=10.0, retries=2)
            node = ((payload or {}).get("data") or {}).get(qq_sym) or {}
            bars = _parse_raw_bars(node.get("qfqday") or node.get("day") or [])
            if bars:
                return bars
        except Exception:  # noqa: BLE001
            continue

    try:
        sina_url = (
            "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
            "CN_MarketData.getKLineData?symbol={0}&scale=240&ma=no&datalen={1}"
        ).format(qq_sym, int(bars_n))
        arr = _http_get_json(sina_url, timeout=10.0, retries=2)
        if isinstance(arr, list):
            raw = [
                [item.get("day"), item.get("open"), item.get("close"), item.get("high"), item.get("low"), item.get("volume")]
                for item in arr
                if isinstance(item, dict)
            ]
            return _parse_raw_bars(raw)
    except Exception:  # noqa: BLE001
        pass
    return []


def merge_bars(old_bars: List[Any], new_bars: List[List[Any]]) -> List[List[Any]]:
    """按日期合并历史缓存与最新 K 线，相同日期以新拉取为准。"""
    merged: Dict[str, List[Any]] = {}
    for bar in _parse_raw_bars(old_bars):
        merged[bar[0]] = bar
    for bar in new_bars:
        merged[bar[0]] = bar
    days = sorted(merged.keys())
    return [merged[d] for d in days[-MAX_CACHE_BARS:]]


def refresh_kline_cache(cache_payload: Dict[str, Any], symbols: List[str]) -> Tuple[int, int]:
    """并发增量刷新候选股的最新日 K，并回写 smallcap_kline_cache.json。"""
    bars_map = cache_payload.setdefault("bars", {})
    if not symbols:
        return 0, 0

    def _worker(sym: str) -> Tuple[str, List[List[Any]]]:
        n_bars = MAX_CACHE_BARS if not bars_map.get(sym) else REFRESH_BARS
        return sym, fetch_latest_kline(sym, bars_n=n_bars)

    updated = 0
    failed = 0
    latest_seen = str(cache_payload.get("asof") or "")
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(_worker, sym) for sym in symbols]
        for fut in as_completed(futs):
            sym, new_bars = fut.result()
            if not new_bars:
                failed += 1
                continue
            bars_map[sym] = merge_bars(bars_map.get(sym) or [], new_bars)
            updated += 1
            if bars_map[sym] and bars_map[sym][-1][0] > latest_seen:
                latest_seen = bars_map[sym][-1][0]

    if updated > 0:
        if latest_seen:
            cache_payload["asof"] = latest_seen
        cache_payload["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            temp = KLINE_CACHE.with_suffix(".tmp")
            temp.write_text(
                json.dumps(cache_payload, ensure_ascii=False),
                encoding="utf-8",
            )
            temp.replace(KLINE_CACHE)
        except OSError as exc:
            print("  [警告] 回写 K 线缓存失败: {0}".format(exc))
    return updated, failed


def bars_to_frame(raw_bars: List[Any]) -> pd.DataFrame:
    """把缓存里的 [date, open, close, high, low, volume] 转成内核需要的 DataFrame。"""
    rows = []
    for bar in raw_bars or []:
        if not isinstance(bar, (list, tuple)) or len(bar) < 6:
            continue
        day, open_p, close_p, high_p, low_p, volume = bar[:6]
        try:
            rows.append(
                {
                    "date": str(day)[:10],
                    "open": float(open_p),
                    "close": float(close_p),
                    "high": float(high_p),
                    "low": float(low_p),
                    "volume": float(volume),
                }
            )
        except (TypeError, ValueError):
            continue
    if not rows:
        return pd.DataFrame()
    frame = pd.DataFrame(rows).sort_values("date").drop_duplicates("date", keep="last")
    return frame.reset_index(drop=True)


def finite(value: Any) -> Optional[float]:
    """内核会返回 numpy.float64 / NaN，JSON 前统一收敛成 python float 或 None。"""
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    if out != out or out in (float("inf"), float("-inf")):
        return None
    return out


def finite_list(values: Any, limit: int = 4) -> List[float]:
    out: List[float] = []
    for item in list(values or [])[:limit]:
        num = finite(item)
        if num is not None:
            out.append(round(num, 3))
    return out


def build_patterns(frame: pd.DataFrame) -> List[Dict[str, Any]]:
    """K 线形态：只保留报告级（medium/strong）命中，避免噪音。"""
    try:
        hits = detect_candlestick_patterns(frame)
        selected = select_report_patterns(hits)
    except Exception:  # noqa: BLE001 - 形态识别失败不应阻断整只票
        return []
    out: List[Dict[str, Any]] = []
    for hit in selected or []:
        out.append(
            {
                "pattern_id": getattr(hit, "pattern_id", ""),
                "date": getattr(hit, "confirmed_date", "") or "",
                "pre_trend": getattr(hit, "pre_trend", "unknown"),
            }
        )
    return out


def build_trend(frame: pd.DataFrame, std_code: str) -> Optional[Dict[str, Any]]:
    """趋势打分：0-100 分 + 均线排列 + 支撑压力 + 信号理由。"""
    try:
        result = analyze_stock(frame, std_code)
    except Exception as exc:  # noqa: BLE001 - 单票失败不阻断，但要在日志里可见
        print("  [趋势打分失败] {0}: {1}: {2}".format(std_code, type(exc).__name__, exc))
        return None
    score = int(getattr(result, "signal_score", 0) or 0)
    band = decision_band_for_score(score)
    return {
        "score": score,
        "trend_status": getattr(getattr(result, "trend_status", None), "value", ""),
        "ma_alignment": getattr(result, "ma_alignment", "") or "",
        "trend_strength": round(finite(getattr(result, "trend_strength", 0)) or 0.0, 1),
        "buy_signal": getattr(getattr(result, "buy_signal", None), "value", ""),
        "bias_ma5": round(finite(getattr(result, "bias_ma5", 0)) or 0.0, 2),
        "bias_ma10": round(finite(getattr(result, "bias_ma10", 0)) or 0.0, 2),
        "bias_ma20": round(finite(getattr(result, "bias_ma20", 0)) or 0.0, 2),
        "ma5": round(finite(getattr(result, "ma5", 0)) or 0.0, 3),
        "ma10": round(finite(getattr(result, "ma10", 0)) or 0.0, 3),
        "ma20": round(finite(getattr(result, "ma20", 0)) or 0.0, 3),
        "ma60": round(finite(getattr(result, "ma60", 0)) or 0.0, 3),
        "macd_status": getattr(getattr(result, "macd_status", None), "value", ""),
        "rsi6": round(finite(getattr(result, "rsi_6", 0)) or 0.0, 1),
        "rsi12": round(finite(getattr(result, "rsi_12", 0)) or 0.0, 1),
        "rsi_status": getattr(getattr(result, "rsi_status", None), "value", ""),
        "volume_status": getattr(getattr(result, "volume_status", None), "value", ""),
        "volume_ratio_5d": round(finite(getattr(result, "volume_ratio_5d", 0)) or 0.0, 2),
        "support_levels": finite_list(getattr(result, "support_levels", [])),
        "resistance_levels": finite_list(getattr(result, "resistance_levels", [])),
        "signal_reasons": list(getattr(result, "signal_reasons", []) or [])[:5],
        "risk_factors": list(getattr(result, "risk_factors", []) or [])[:5],
        "action": action_for_score(score) or "",
        "score_label": band.label_zh if band else "",
    }


def build_quant(frame: pd.DataFrame, std_code: str) -> Optional[Dict[str, Any]]:
    """量化因子：BOLL / Donchian / ATR / VCP / KDJ / ADX / OBV / MFI / 动量。"""
    try:
        qf = compute_quant_factors(frame, std_code)
    except Exception as exc:  # noqa: BLE001
        print("  [量化因子失败] {0}: {1}: {2}".format(std_code, type(exc).__name__, exc))
        return None
    payload = qf.to_dict()
    # to_dict 已做 _finite_float 清洗，这里再兜一层 numpy 类型
    clean: Dict[str, Any] = {}
    for key, value in payload.items():
        if isinstance(value, (int, str, bool)) or value is None:
            clean[key] = value
        elif isinstance(value, float):
            clean[key] = round(value, 4) if value == value else None
        elif isinstance(value, (list, tuple)):
            clean[key] = list(value)
        else:
            clean[key] = finite(value)
    return clean


def build_checks(quant: Optional[Dict[str, Any]], trend: Optional[Dict[str, Any]]) -> List[Dict[str, str]]:
    """七维体检结论：把裸因子翻译成一句人话，前端直接展示。"""
    checks: List[Dict[str, str]] = []
    q = quant or {}
    t = trend or {}

    def add(name: str, state: str, detail: str) -> None:
        checks.append({"name": name, "state": state, "detail": detail})

    # 1. 趋势结构
    align = t.get("ma_alignment") or ""
    if "多头" in align:
        add("趋势结构", "good", "均线多头排列，趋势向上")
    elif "空头" in align:
        add("趋势结构", "bad", "均线空头排列，趋势向下")
    else:
        add("趋势结构", "neutral", align or "均线纠缠，方向不明")

    # 2. 波动收敛（VCP）
    vcp = finite(q.get("vcp_contraction_ratio"))
    if vcp is None:
        add("波动收敛", "neutral", "样本不足，无法判断收敛")
    elif vcp < 0.55:
        add("波动收敛", "good", "振幅显著收敛（{0:.2f}x），蓄势突破形态".format(vcp))
    elif vcp < 0.70:
        add("波动收敛", "good", "振幅温和收敛（{0:.2f}x）".format(vcp))
    elif vcp > 1.2:
        add("波动收敛", "bad", "波动反扩（{0:.2f}x），结构走坏".format(vcp))
    else:
        add("波动收敛", "neutral", "振幅平稳（{0:.2f}x）".format(vcp))

    # 3. 趋势强度（ADX）
    adx = finite(q.get("adx_14"))
    if adx is None:
        add("趋势强度", "neutral", "ADX 数据不足")
    elif adx >= 40:
        add("趋势强度", "good", "ADX {0:.1f}，强趋势".format(adx))
    elif adx >= 25:
        add("趋势强度", "good", "ADX {0:.1f}，趋势成形".format(adx))
    elif adx >= 20:
        add("趋势强度", "neutral", "ADX {0:.1f}，趋势初起".format(adx))
    else:
        add("趋势强度", "neutral", "ADX {0:.1f}，无明确趋势".format(adx))

    # 4. 超买超卖（KDJ / RSI）
    kdj_j = finite(q.get("kdj_j"))
    rsi6 = finite(t.get("rsi6"))
    if kdj_j is not None and kdj_j > 100:
        add("超买超卖", "bad", "KDJ J 值 {0:.1f}，严重超买".format(kdj_j))
    elif rsi6 is not None and rsi6 >= 80:
        add("超买超卖", "bad", "RSI6 {0:.1f}，超买区".format(rsi6))
    elif rsi6 is not None and rsi6 <= 25:
        add("超买超卖", "good", "RSI6 {0:.1f}，超卖区".format(rsi6))
    else:
        detail = "KDJ J {0:.1f}".format(kdj_j) if kdj_j is not None else "指标中性"
        if rsi6 is not None:
            detail += " / RSI6 {0:.1f}".format(rsi6)
        add("超买超卖", "neutral", detail)

    # 5. 量价配合（OBV / MFI）
    obv_trend = q.get("obv_trend") or "flat"
    obv_div = q.get("obv_divergence") or "none"
    if obv_div and obv_div != "none":
        add("量价配合", "bad", "OBV 背离（{0}）".format(obv_div))
    elif obv_trend == "rising":
        add("量价配合", "good", "OBV 上行，量能支撑")
    elif obv_trend == "falling":
        add("量价配合", "bad", "OBV 下行，量能走弱")
    else:
        add("量价配合", "neutral", "OBV 走平")

    # 6. 位置风险（距 60 日高点 / 乖离）
    dist = finite(q.get("dist_from_high_60_pct"))
    bias5 = finite(t.get("bias_ma5"))
    if dist is not None and dist >= -3:
        add("位置风险", "bad", "贴近 60 日高点（{0:.1f}%），追高风险".format(dist))
    elif dist is not None and dist <= -20:
        add("位置风险", "neutral", "距 60 日高点 {0:.1f}%，深水区".format(dist))
    elif bias5 is not None and abs(bias5) > 8:
        add("位置风险", "bad", "偏离 MA5 {0:+.1f}%，乖离过大".format(bias5))
    else:
        detail = "距高点 {0:.1f}%".format(dist) if dist is not None else "位置适中"
        if bias5 is not None:
            detail += " / 乖离 {0:+.1f}%".format(bias5)
        add("位置风险", "neutral", detail)

    # 7. 波动幅度（ATR%）
    atr_pct = finite(q.get("atr_pct"))
    if atr_pct is None:
        add("波动幅度", "neutral", "ATR 数据不足")
    elif atr_pct >= 6:
        add("波动幅度", "bad", "ATR {0:.1f}%，波动剧烈".format(atr_pct))
    elif atr_pct >= 3:
        add("波动幅度", "neutral", "ATR {0:.1f}%，波动偏大".format(atr_pct))
    else:
        add("波动幅度", "good", "ATR {0:.1f}%，波动温和".format(atr_pct))

    return checks


def score_candidate(checks: List[Dict[str, str]], quant: Dict[str, Any], trend: Dict[str, Any]) -> int:
    """体检总分：七维状态加权 + 内核综合分，收敛到 0-100。"""
    weight = {"good": 1.0, "neutral": 0.5, "bad": 0.0}
    base = sum(weight.get(c["state"], 0.5) for c in checks) / max(len(checks), 1) * 100.0
    quant_score = finite(quant.get("quant_composite_score")) or 50.0
    trend_score = finite(trend.get("score")) or 50.0
    blended = base * 0.4 + quant_score * 0.3 + trend_score * 0.3
    return int(round(max(0.0, min(100.0, blended))))


def build_entry(candidate: Dict[str, Any], cache: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    std_code = candidate.get("std_code") or ""
    raw = cache.get(cache_key(std_code))
    if not raw:
        return None
    frame = bars_to_frame(raw)
    if len(frame) < MIN_BARS:
        return None

    quant = build_quant(frame, std_code)
    trend = build_trend(frame, std_code)
    patterns = build_patterns(frame)
    checks = build_checks(quant, trend)
    total = score_candidate(checks, quant or {}, trend or {})

    # 用最新一根与前一根 K 线计算实时/最新收盘价及涨跌幅，避免沿用旧面板过时价格
    latest_close = finite(frame["close"].iloc[-1])
    prev_close = finite(frame["close"].iloc[-2]) if len(frame) >= 2 else None
    if latest_close is not None and prev_close is not None and prev_close > 0:
        latest_pct = round((latest_close - prev_close) / prev_close * 100.0, 2)
    else:
        latest_pct = finite(candidate.get("pct_chg"))

    return {
        "code": candidate.get("code") or "",
        "std_code": std_code,
        "name": candidate.get("name") or "",
        "industry": candidate.get("industry") or "",
        "price": round(latest_close, 2) if latest_close is not None else finite(candidate.get("price")),
        "pct_chg": latest_pct,
        "float_mcap_yi": finite(candidate.get("float_mcap_yi")),
        "prob": finite(candidate.get("prob")),
        "bars_used": len(frame),
        "last_date": str(frame["date"].iloc[-1]),
        "factor_score": total,
        "checks": checks,
        "good_count": sum(1 for c in checks if c["state"] == "good"),
        "bad_count": sum(1 for c in checks if c["state"] == "bad"),
        "trend": trend,
        "quant": quant,
        "patterns": patterns,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="生成因子体检面板")
    parser.add_argument("--top", type=int, default=DEFAULT_TOP, help="候选股数量")
    parser.add_argument("--no-refresh", action="store_true", help="跳过在线增量刷新，只用本地 K 线缓存")
    args = parser.parse_args()

    started = time.time()
    panel = load_json(SMALLCAP_JSON, "小盘异动面板")
    cache_payload = load_json(KLINE_CACHE, "日K缓存") if KLINE_CACHE.is_file() else {"bars": {}}

    candidates = list(panel.get("candidates") or [])[: max(1, args.top)]
    if not candidates:
        raise SystemExit("候选池为空，请先跑 fetch_smallcap_anomaly.py")

    refreshed, refresh_failed = 0, 0
    if not args.no_refresh:
        symbols = [cache_key(c.get("std_code") or "") for c in candidates if c.get("std_code")]
        refreshed, refresh_failed = refresh_kline_cache(cache_payload, symbols)
        print("K 线增量刷新: 成功 {0} / 失败 {1}".format(refreshed, refresh_failed))

    cache = cache_payload.get("bars") or {}

    entries: List[Dict[str, Any]] = []
    skipped: List[str] = []
    for candidate in candidates:
        label = "{0} {1}".format(candidate.get("std_code", ""), candidate.get("name", ""))
        try:
            entry = build_entry(candidate, cache)
        except Exception:  # noqa: BLE001 - 单票失败不阻断
            skipped.append(label + "（异常）")
            traceback.print_exc()
            continue
        if entry is None:
            skipped.append(label + "（缺 K 线或样本不足）")
            continue
        entries.append(entry)

    if not entries:
        raise SystemExit("没有任何标的算出结果，检查 K 线缓存是否过期")

    entries.sort(key=lambda e: e["factor_score"], reverse=True)
    for idx, entry in enumerate(entries, 1):
        entry["rank"] = idx

    payload = {
        "asof": max(e["last_date"] for e in entries),
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_sec": round(time.time() - started, 2),
        "source_panel_asof": panel.get("asof", ""),
        "kernel": {
            "vendor": "daily_stock_analysis",
            "modules": [
                "src/quant_factors.py",
                "src/stock_analyzer.py",
                "src/core/candlestick_patterns.py",
                "src/schemas/decision_scale.py",
            ],
            "python": "{0}.{1}.{2}".format(*sys.version_info[:3]),
        },
        "summary": {
            "total": len(entries),
            "avg_score": round(sum(e["factor_score"] for e in entries) / len(entries), 1),
            "strong": sum(1 for e in entries if e["factor_score"] >= 70),
            "weak": sum(1 for e in entries if e["factor_score"] < 45),
            "skipped": len(skipped),
        },
        "dimensions": ["趋势结构", "波动收敛", "趋势强度", "超买超卖", "量价配合", "位置风险", "波动幅度"],
        "entries": entries,
        "skipped": skipped,
        "disclaimer": "因子体检为规则化技术面统计，不构成投资建议。",
    }

    OUT_JSON.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False),
        encoding="utf-8",
    )
    print(
        "因子体检完成: {0} 只 / 跳过 {1} / 均分 {2} / 用时 {3}s -> {4}".format(
            len(entries), len(skipped), payload["summary"]["avg_score"], payload["elapsed_sec"], OUT_JSON.name
        )
    )
    if skipped:
        print("跳过: " + "; ".join(skipped[:5]))


if __name__ == "__main__":
    main()
