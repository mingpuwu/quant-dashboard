#!/usr/bin/env python3
"""正确版策略检验：严格 T 日收盘出信号，T+1 日才生效（避免未来函数）。

前一轮结论作废原因：
- 脚本二在「用今日收盘价算均线 → 今日就按新信号吃今日收益」，属于典型未来函数，
  把 MA60 择时虚假放大到 1000%+。
- 正确做法：T 日收盘算出信号，从 T+1 日才开始按该信号承担收益。
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

DATA = Path(__file__).resolve().parent / "data"
COST = 0.0005
CASH_ANNUAL = 0.02
CASH_DAILY = CASH_ANNUAL / 250.0

FILES = {
    "沪深300": "SH.000300_daily.csv",
    "中证500": "SH.000905_daily.csv",
    "中证1000": "SH.000852_daily.csv",
    "纳斯达克": "US.IXIC_daily.csv",
    "恒生指数": "HK.HSI_daily.csv",
}


def load(path: Path) -> Tuple[List[str], np.ndarray]:
    dates, closes = [], []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            d = (r.get("time") or "")[:10]
            c = r.get("close")
            if not d or not c:
                continue
            try:
                v = float(c)
            except ValueError:
                continue
            if v > 0:
                dates.append(d)
                closes.append(v)
    return dates, np.array(closes)


def nav_stats(nav: np.ndarray) -> Dict[str, float]:
    total = nav[-1] / nav[0] - 1.0
    years = len(nav) / 250.0
    cagr = (nav[-1] / nav[0]) ** (1.0 / years) - 1.0 if years > 0.2 and nav[-1] > 0 else 0.0
    daily = nav[1:] / nav[:-1] - 1.0
    vol = float(np.std(daily) * math.sqrt(250)) if len(daily) > 1 else 0.0
    peak = np.maximum.accumulate(nav)
    mdd = float(np.min(nav / peak - 1.0))
    return {
        "total": round(total * 100, 1),
        "cagr": round(cagr * 100, 2),
        "vol": round(vol * 100, 2),
        "mdd": round(mdd * 100, 2),
        "sharpe": round((cagr - 0.02) / vol, 2) if vol > 1e-9 else 0.0,
        "calmar": round(cagr / abs(mdd), 2) if abs(mdd) > 1e-9 else 0.0,
    }


def run_ma_clean(close: np.ndarray, n: int) -> Tuple[np.ndarray, float]:
    """T 日收盘决定 T+1 日持仓。返回 (净值曲线, 持仓占比)。"""
    nav = [1.0]
    expo: List[int] = []
    sig_prev = 0
    ma_all = np.full(len(close), np.nan)
    for i in range(n - 1, len(close)):
        ma_all[i] = float(np.mean(close[i - n + 1 : i + 1]))

    for i in range(1, len(close)):
        # 昨天收盘得出的信号，今天生效
        if i >= n:
            sig_today = 1 if close[i - 1] > ma_all[i - 1] else 0
        else:
            sig_today = 0
        r = 0.0
        if sig_today != sig_prev:
            r -= COST
        if sig_today == 1:
            r += close[i] / close[i - 1] - 1.0
        else:
            r += CASH_DAILY
        expo.append(sig_today)
        sig_prev = sig_today
        nav.append(nav[-1] * (1 + r))
    return np.array(nav), float(np.mean(expo)) if expo else 0.0


def run_reversal_clean(close: np.ndarray, n: int, drop: float = 0.05) -> Tuple[np.ndarray, float]:
    """T 日收盘判断过去 n 日跌幅，T+1 日建仓；反弹 3% 或满 5 日离场。"""
    nav = [1.0]
    expo: List[int] = []
    sig_prev = 0
    hold_days = 0
    entry_px = 0.0

    for i in range(1, len(close)):
        # 依据昨天收盘的信号
        target = sig_prev
        if sig_prev == 0 and i >= n + 1:
            past = close[i - 1] / close[i - 1 - n] - 1.0
            if past < -drop:
                target = 1
                hold_days = 0
                entry_px = close[i - 1]
        elif sig_prev == 1:
            gain = close[i - 1] / entry_px - 1.0
            hold_days += 1
            if gain >= 0.03 or hold_days >= 5:
                target = 0

        r = 0.0
        if target != sig_prev:
            r -= COST
        if target == 1:
            r += close[i] / close[i - 1] - 1.0
        else:
            r += CASH_DAILY
        expo.append(target)
        sig_prev = target
        nav.append(nav[-1] * (1 + r))
    return np.array(nav), float(np.mean(expo)) if expo else 0.0


def main() -> None:
    data = {k: load(DATA / fn) for k, fn in FILES.items() if (DATA / fn).is_file()}
    for k, (d, c) in data.items():
        print("{0:8s} {1} ~ {2}  {3} 根  区间涨跌 {4:+.1f}%".format(
            k, d[0], d[-1], len(d), (c[-1] / c[0] - 1) * 100))

    print("\n" + "=" * 108)
    print("【基准：买入持有】")
    print("=" * 108)
    print("{0:12s} {1:>10s} {2:>9s} {3:>9s} {4:>9s} {5:>8s} {6:>8s}".format(
        "标的", "累计收益", "年化", "年化波动", "最大回撤", "夏普", "卡玛"))
    for k, (d, c) in data.items():
        s = nav_stats(c / c[0])
        print("{0:12s} {1:>9.1f}% {2:>8.2f}% {3:>8.2f}% {4:>8.2f}% {5:>8.2f} {6:>8.2f}".format(
            k, s["total"], s["cagr"], s["vol"], s["mdd"], s["sharpe"], s["calmar"]))

    print("\n" + "=" * 108)
    print("【方向一：单指数趋势择时（修正未来函数后）】")
    print("=" * 108)
    print("{0:26s} {1:>10s} {2:>9s} {3:>9s} {4:>8s} {5:>8s}".format(
        "策略", "累计收益", "年化", "最大回撤", "夏普", "持仓占比"))
    for k in ("沪深300", "中证1000", "纳斯达克"):
        if k not in data:
            continue
        d, c = data[k]
        for n in (20, 60, 120, 200):
            nav, expo = run_ma_clean(c, n)
            s = nav_stats(nav)
            print("{0:26s} {1:>9.1f}% {2:>8.2f}% {3:>8.2f}% {4:>8.2f} {5:>7.1f}%".format(
                "{0} MA{1} 择时".format(k, n), s["total"], s["cagr"], s["mdd"], s["sharpe"], expo * 100))
        print()

    print("=" * 108)
    print("【方向二：超跌反转抄底（修正未来函数后）】")
    print("=" * 108)
    print("{0:26s} {1:>10s} {2:>9s} {3:>9s} {4:>8s} {5:>8s}".format(
        "策略", "累计收益", "年化", "最大回撤", "夏普", "持仓占比"))
    for k in ("沪深300", "中证1000"):
        d, c = data[k]
        for n in (5, 10, 20):
            nav, expo = run_reversal_clean(c, n)
            s = nav_stats(nav)
            print("{0:26s} {1:>9.1f}% {2:>8.2f}% {3:>8.2f}% {4:>8.2f} {5:>7.1f}%".format(
                "{0} {1}日跌5%抄底".format(k, n), s["total"], s["cagr"], s["mdd"], s["sharpe"], expo * 100))
        print()

    print("=" * 108)
    print("【方向三：分段稳定性（MA60 择时）】")
    print("=" * 108)
    segs = [("2018-01-02", "2020-12-31"), ("2021-01-01", "2023-12-31"), ("2024-01-01", "2026-12-15")]
    print("{0:22s} {1:>14s} {2:>14s} {3:>14s}".format("标的", "2018-2020", "2021-2023", "2024-2026"))
    print("-" * 108)
    for k in ("沪深300", "中证1000", "纳斯达克"):
        d, c = data[k]
        nav, _ = run_ma_clean(c, 60)
        cells = []
        for s0, e0 in segs:
            idx = [i for i, dd in enumerate(d) if s0 <= dd <= e0]
            if len(idx) < 40:
                cells.append("—")
                continue
            sub = nav[idx[0] : idx[-1] + 1]
            cells.append("{0:+.1f}%".format((sub[-1] / sub[0] - 1) * 100))
        print("{0:22s} {1:>14s} {2:>14s} {3:>14s}".format(k, cells[0], cells[1], cells[2]))

    out = {
        "note": "T日收盘出信号，T+1生效；含单边0.05%成本；空仓期按年化2%计息",
        "results": {
            k: {
                "buy_hold": nav_stats(v[1] / v[1][0]),
                "ma60": {**nav_stats(run_ma_clean(v[1], 60)[0]),
                         "exposure": round(run_ma_clean(v[1], 60)[1] * 100, 1)},
                "ma200": {**nav_stats(run_ma_clean(v[1], 200)[0]),
                          "exposure": round(run_ma_clean(v[1], 200)[1] * 100, 1)},
            }
            for k, v in data.items()
        },
    }
    (DATA / "research_strategy_clean.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n已保存 research_strategy_clean.json")


if __name__ == "__main__":
    main()
