#!/usr/bin/env python3
"""核对 MA 择时收益：两个脚本给出 20% 与 1063%，必须查出哪个对。"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent / "data"


def load(path: Path):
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


def ma_timing_explicit(close: np.ndarray, n: int, cost: float = 0.0005, cash: float = 0.02 / 250.0) -> np.ndarray:
    """完全显式：用切片算均线，避免卷积下标错误。"""
    nav = 1.0
    curve = [1.0]
    sig = 0
    for i in range(1, len(close)):
        # 严格用 i 及之前的 n 个收盘价（含当日，与盘中收盘信号一致）
        if i >= n - 1:
            ma = float(np.mean(close[i - n + 1 : i + 1]))
            target = 1 if close[i] > ma else 0
        else:
            target = 0
        r = 0.0
        if target != sig:
            r -= cost
            sig = target
        if sig == 1:
            r += close[i] / close[i - 1] - 1.0
        else:
            r += cash
        nav *= (1 + r)
        curve.append(nav)
    return np.array(curve)


def ma_timing_convolve(close: np.ndarray, n: int, cost: float = 0.0005, cash: float = 0.02 / 250.0) -> np.ndarray:
    """原脚本写法：np.convolve(full) 后切片。"""
    nav = [1.0]
    sig = 0
    ma = np.convolve(close, np.ones(n) / n, mode="full")[: len(close)]
    for i in range(1, len(close)):
        target = 1 if (ma[i] > 0 and close[i] > ma[i]) else 0
        if target != sig:
            day_ret = -cost
            sig = target
        else:
            day_ret = 0.0
        day_ret += (close[i] / close[i - 1] - 1.0) if sig == 1 else cash
        nav.append(nav[-1] * (1 + day_ret))
    return np.array(nav)


def report(nav: np.ndarray, tag: str) -> None:
    total = nav[-1] / nav[0] - 1.0
    peak = np.maximum.accumulate(nav)
    mdd = np.min(nav / peak - 1.0)
    print("    {0:16s} 累计 {1:>9.1f}%   回撤 {2:>7.2f}%".format(tag, total * 100, mdd * 100))


def main() -> None:
    for code, fn in [("CSI300", "SH.000300_daily.csv"), ("CSI1000", "SH.000852_daily.csv")]:
        d, c = load(DATA / fn)
        print("{0}  {1} ~ {2}  首价 {3:.1f} 末价 {4:.1f}  涨跌 {5:+.1f}%".format(
            code, d[0], d[-1], c[0], c[-1], (c[-1] / c[0] - 1) * 100))
        for n in (60, 120, 200):
            print("  MA{0}:".format(n))
            report(ma_timing_explicit(c, n), "显式切片法")
            report(ma_timing_convolve(c, n), "卷积法(原脚本)")
        print()

    # 检查卷积尾部是否越界复用
    c = load(DATA / "SH.000852_daily.csv")[1]
    n = 60
    full = np.convolve(c, np.ones(n) / n, mode="full")
    print("len(close)={0}  len(convolve full)={1}".format(len(c), len(full)))
    print("convolve[i] 与显式均值核对（i=100, 1000, 2000）：")
    for i in (100, 1000, 2000):
        conv_val = full[i]
        expl_val = float(np.mean(c[i - n + 1 : i + 1]))
        print("  i={0:5d}  卷积 {1:10.3f}  显式 {2:10.3f}  差 {3:+.4f}".format(
            i, conv_val, expl_val, conv_val - expl_val))


if __name__ == "__main__":
    main()
