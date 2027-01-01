#!/usr/bin/env python3
"""小盘风格门控：按看板「情绪温度计」同一套公式逐日复算小盘风格得分。

公式与 fetch_sentiment.py 完全一致：
    得分 = 0.4 × 60日涨跌幅分位 + 0.3 × 20日均成交额分位 + 0.3 × 60日两融余额增速分位
分位为「2016-01-01 起至当日」的扩展窗口分位，全部为因果计算，不含未来信息。

输出：{日期: {score, csi1000, gz2000, level}}，用于回测时判断当天该不该开新仓。
"""

from __future__ import annotations

import bisect
import csv
import sys
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
INDEX_CSV = DATA_DIR / "sentiment_index_daily.csv"
MARGIN_CSV = DATA_DIR / "sentiment_margin_daily.csv"

WINDOW_START = "2016-01-01"
TREND_N = 60
VOLUME_N = 20
SMALL_CAP_CODES = ("SH.000852", "SZ.399303")  # 中证1000 / 国证2000


def _expanding_percentile(values: List[Optional[float]]) -> List[Optional[float]]:
    hist: List[float] = []
    out: List[Optional[float]] = []
    for v in values:
        if v is None:
            out.append(None)
            continue
        bisect.insort(hist, v)
        out.append(bisect.bisect_right(hist, v) / len(hist) * 100.0)
    return out


def _rolling_return(closes: List[float], n: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(closes)
    for i in range(n, len(closes)):
        prev = closes[i - n]
        if prev:
            out[i] = closes[i] / prev - 1.0
    return out


def _rolling_mean(values: List[float], n: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(values)
    if len(values) < n:
        return out
    total = sum(values[:n])
    out[n - 1] = total / n
    for i in range(n, len(values)):
        total += values[i] - values[i - n]
        out[i] = total / n
    return out


def _align_leverage(dates: List[str], m_dates: List[str], m_vals: List[float]) -> List[Optional[float]]:
    out: List[Optional[float]] = []
    for d in dates:
        pos = bisect.bisect_left(m_dates, d) - 1
        out.append(m_vals[pos] if pos >= 0 else None)
    return out


def _read_index_rows() -> Dict[str, List[dict]]:
    bars: Dict[str, List[dict]] = {}
    if not INDEX_CSV.is_file():
        return bars
    with INDEX_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            code = r.get("code") or ""
            t = (r.get("time") or "")[:10]
            if not code or not t:
                continue
            try:
                bars.setdefault(code, []).append(
                    {"time": t, "close": float(r["close"]), "turnover": float(r["turnover"])}
                )
            except (KeyError, ValueError):
                continue
    for rows in bars.values():
        rows.sort(key=lambda x: x["time"])
    return bars


def _read_margin() -> tuple:
    dates: List[str] = []
    vals: List[float] = []
    if not MARGIN_CSV.is_file():
        return dates, vals
    with MARGIN_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        rows = sorted(
            ((r.get("date") or "")[:10], float(r["rzrqye"])) for r in csv.DictReader(f) if r.get("rzrqye")
        )
    for d, v in rows:
        if d:
            dates.append(d)
            vals.append(v)
    return dates, vals


def compute_daily_scores() -> Dict[str, Dict[str, Optional[float]]]:
    """返回 {日期: {code_score..., 'score': 两只小盘指数均温}}，全为当日可得信息。"""
    bars = _read_index_rows()
    m_dates, m_vals = _read_margin()
    per_code: Dict[str, Dict[str, float]] = {}

    for code in SMALL_CAP_CODES:
        rows = bars.get(code) or []
        if len(rows) <= TREND_N:
            continue
        dates = [r["time"] for r in rows]
        closes = [r["close"] for r in rows]
        turns = [r["turnover"] for r in rows]
        trend = _rolling_return(closes, TREND_N)
        volume = _rolling_mean(turns, VOLUME_N)
        lev_level = _align_leverage(dates, m_dates, m_vals)
        lev: List[Optional[float]] = [None] * len(dates)
        for i in range(TREND_N, len(dates)):
            cur, prev = lev_level[i], lev_level[i - TREND_N]
            if cur and prev:
                lev[i] = cur / prev - 1.0

        picked = [
            i
            for i, d in enumerate(dates)
            if d >= WINDOW_START and trend[i] is not None and volume[i] is not None and lev[i] is not None
        ]
        if len(picked) < 2:
            continue
        tp = _expanding_percentile([trend[i] for i in picked])
        vp = _expanding_percentile([volume[i] for i in picked])
        lp = _expanding_percentile([lev[i] for i in picked])
        for k, i in enumerate(picked):
            per_code.setdefault(dates[i], {})[code] = 0.4 * tp[k] + 0.3 * vp[k] + 0.3 * lp[k]

    out: Dict[str, Dict[str, Optional[float]]] = {}
    for d, scores in per_code.items():
        vals = [v for v in scores.values() if v is not None]
        if not vals:
            continue
        out[d] = {
            "score": sum(vals) / len(vals),
            "csi1000": scores.get("SH.000852"),
            "gz2000": scores.get("SZ.399303"),
        }
    return out


def load_prevailing(dates: List[str]) -> Dict[str, float]:
    """把每个交易日映射到「当日或之前最近一次可得」的小盘温度。"""
    scores = compute_daily_scores()
    if not scores:
        return {}
    s_dates = sorted(scores)
    out: Dict[str, float] = {}
    for d in dates:
        pos = bisect.bisect_right(s_dates, d) - 1
        out[d] = scores[s_dates[pos]]["score"] if pos >= 0 else 50.0
    return out


if __name__ == "__main__":
    sc = compute_daily_scores()
    ds = sorted(sc)
    print("可用天数: {0}（{1} ~ {2}）".format(len(ds), ds[0], ds[-1]))
    print("\n2026 下半年小盘温度：")
    for d in ds:
        if d >= "2026-06-01":
            print("  {0}  score {1:5.1f}   中证1000 {2!s:>5}  国证2000 {3!s:>5}".format(
                d, sc[d]["score"],
                "-" if sc[d]["csi1000"] is None else "{0:.1f}".format(sc[d]["csi1000"]),
                "-" if sc[d]["gz2000"] is None else "{0:.1f}".format(sc[d]["gz2000"])))
