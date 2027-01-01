#!/usr/bin/env python3
"""多市场配置检验（严格 T+1 生效）：截面动量轮动、风险平价、双市场组合。"""

from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

DATA = Path(__file__).resolve().parent / "data"
COST = 0.0005
CASH_DAILY = 0.02 / 250.0


def load(fn: str) -> Tuple[List[str], np.ndarray]:
    dates, closes = [], []
    with (DATA / fn).open("r", encoding="utf-8-sig", newline="") as f:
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


def stats(nav: np.ndarray) -> Dict[str, float]:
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
    }


def align(series: Dict[str, Tuple[List[str], np.ndarray]]) -> Tuple[List[str], np.ndarray]:
    common = None
    for _k, (d, _c) in series.items():
        s = set(d)
        common = s if common is None else (common & s)
    dates = sorted(common)
    keys = sorted(series)
    mat = np.zeros((len(dates), len(keys)))
    for j, k in enumerate(keys):
        m = {d: v for d, v in zip(series[k][0], series[k][1])}
        mat[:, j] = [m[d] for d in dates]
    return dates, mat


def rotation(mat: np.ndarray, lb: int, rebal: int, top_k: int = 1, abs_filter: bool = False):
    """T 日收盘按动量排序，T+1 日起持有 top_k 等权。"""
    n, m = mat.shape
    nav = [1.0]
    cur = np.zeros(m)
    for i in range(1, n):
        if i >= lb + 1 and (i - lb) % rebal == 0:
            mom = mat[i - 1] / mat[i - 1 - lb] - 1.0
            order = np.argsort(mom)[::-1]
            tgt = np.zeros(m)
            for j in order[:top_k]:
                if abs_filter and mom[j] <= 0:
                    continue
                tgt[j] = 1.0 / top_k
            if abs_filter:
                s = tgt.sum()
                if s > 0:
                    tgt /= s
            turnover = np.abs(tgt - cur).sum() / 2.0
            day_ret = -turnover * COST
            cur = tgt
        else:
            day_ret = 0.0
        if cur.sum() > 0:
            rets = mat[i] / mat[i - 1] - 1.0
            day_ret += float((cur * rets).sum())
            day_ret += (1.0 - cur.sum()) * CASH_DAILY
        else:
            day_ret += CASH_DAILY
        nav.append(nav[-1] * (1 + day_ret))
    return np.array(nav)


def risk_parity(mat: np.ndarray, n_vol: int = 60, rebal: int = 20):
    """按近 n_vol 日波动倒数分配权重，简单风险平价。"""
    n, m = mat.shape
    rets = np.zeros((n, m))
    rets[1:] = mat[1:] / mat[:-1] - 1.0
    nav = [1.0]
    w = np.ones(m) / m
    for i in range(1, n):
        if i > n_vol and (i - n_vol) % rebal == 0:
            vols = np.std(rets[i - n_vol : i], axis=0) + 1e-9
            inv = 1.0 / vols
            w_new = inv / inv.sum()
            turnover = np.abs(w_new - w).sum() / 2.0
            day_ret = -turnover * COST
            w = w_new
        else:
            day_ret = 0.0
        day_ret += float((w * rets[i]).sum())
        nav.append(nav[-1] * (1 + day_ret))
    return np.array(nav)


def main() -> None:
    series = {
        "沪深300": load("SH.000300_daily.csv"),
        "中证500": load("SH.000905_daily.csv"),
        "中证1000": load("SH.000852_daily.csv"),
        "纳斯达克": load("US.IXIC_daily.csv"),
        "恒生": load("HK.HSI_daily.csv"),
    }
    dates, mat = align(series)
    keys = sorted(series)
    print("共同交易日 {0} 天（{1} ~ {2}）".format(len(dates), dates[0], dates[-1]))
    print("列顺序: {0}\n".format(" / ".join(keys)))

    print("=" * 100)
    print("【单市场买入持有】")
    print("=" * 100)
    print("{0:14s} {1:>10s} {2:>9s} {3:>9s} {4:>9s}".format("标的", "累计", "年化", "最大回撤", "夏普"))
    for j, k in enumerate(keys):
        nav = mat[:, j] / mat[0, j]
        s = stats(nav)
        print("{0:14s} {1:>9.1f}% {2:>8.2f}% {3:>8.2f}% {4:>8.2f}".format(
            k, s["total"], s["cagr"], s["mdd"], s["sharpe"]))

    print("\n" + "=" * 100)
    print("【多市场截面动量轮动（严格 T+1）】")
    print("=" * 100)
    print("{0:34s} {1:>10s} {2:>9s} {3:>9s} {4:>8s}".format("策略", "累计", "年化", "最大回撤", "夏普"))
    best = None
    for lb in (20, 60, 120):
        for rebal in (10, 20, 40):
            for af in (False, True):
                nav = rotation(mat, lb, rebal, 1, af)
                s = stats(nav)
                tag = "动量 LB{0} 每{1}日{2}".format(lb, rebal, "+过滤" if af else "")
                print("{0:34s} {1:>9.1f}% {2:>8.2f}% {3:>8.2f}% {4:>8.2f}".format(
                    tag, s["total"], s["cagr"], s["mdd"], s["sharpe"]))
                if best is None or s["sharpe"] > best[1]["sharpe"]:
                    best = (tag, s)

    print("\n" + "=" * 100)
    print("【风险平价组合】")
    print("=" * 100)
    print("{0:34s} {1:>10s} {2:>9s} {3:>9s} {4:>8s}".format("策略", "累计", "年化", "最大回撤", "夏普"))
    for nv in (20, 60, 120):
        nav = risk_parity(mat, nv, 20)
        s = stats(nav)
        print("{0:34s} {1:>9.1f}% {2:>8.2f}% {3:>8.2f}% {4:>8.2f}".format(
            "5资产风险平价 波动窗{0}".format(nv), s["total"], s["cagr"], s["mdd"], s["sharpe"]))

    # 等权
    nav = np.cumprod(1 + (mat[1:] / mat[:-1] - 1).mean(axis=1))
    nav = np.concatenate([[1.0], nav])
    s = stats(nav)
    print("{0:34s} {1:>9.1f}% {2:>8.2f}% {3:>8.2f}% {4:>8.2f}".format(
        "5资产等权（每月再平衡省略成本）", s["total"], s["cagr"], s["mdd"], s["sharpe"]))

    if best:
        print("\n动量类最优：{0}（夏普 {1}）".format(best[0], best[1]["sharpe"]))


if __name__ == "__main__":
    main()
