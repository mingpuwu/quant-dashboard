#!/usr/bin/env python3
"""策略方向实测：用本地 2018 年以来的指数日线，检验几类主流策略家族的真实表现。

目的不是找最优参数，而是回答「哪一类方向的底层逻辑在 A 股真的站得住」。
所有指标严格因果计算，统一含 0.05% 单边成本，按月调仓或按信号日调仓。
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

FILES = {
    "CSI300": "SH.000300_daily.csv",
    "CSI500": "SH.000905_daily.csv",
    "CSI1000": "SH.000852_daily.csv",
    "NASDAQ": "US.IXIC_daily.csv",
    "HSI": "HK.HSI_daily.csv",
}


def load(path: Path) -> Tuple[List[str], np.ndarray]:
    dates: List[str] = []
    closes: List[float] = []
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


def stats(nav: np.ndarray, dates: List[str], name: str) -> Dict[str, float]:
    ret = nav[-1] / nav[0] - 1.0
    years = len(nav) / 250.0
    cagr = (nav[-1] / nav[0]) ** (1.0 / years) - 1.0 if years > 0.2 and nav[-1] > 0 else 0.0
    daily = nav[1:] / nav[:-1] - 1.0
    vol = float(np.std(daily) * math.sqrt(250)) if len(daily) > 1 else 0.0
    peak = np.maximum.accumulate(nav)
    dd = float(np.min(nav / peak - 1.0))
    sharpe = (cagr - 0.02) / vol if vol > 1e-9 else 0.0
    calmar = cagr / abs(dd) if abs(dd) > 1e-9 else 0.0
    return {
        "name": name,
        "total_ret": round(ret * 100, 1),
        "cagr": round(cagr * 100, 2),
        "vol": round(vol * 100, 2),
        "mdd": round(dd * 100, 2),
        "sharpe": round(sharpe, 2),
        "calmar": round(calmar, 2),
    }


def run_ma_timing(dates: List[str], close: np.ndarray, n: int, cost: float = COST) -> np.ndarray:
    """时序动量择时：收盘价在 N 日均线上持有，否则空仓（年化 2% 现金收益）。"""
    nav = [1.0]
    sig = 0
    ma = np.convolve(close, np.ones(n) / n, mode="full")[: len(close)]
    for i in range(1, len(close)):
        target = 1 if (ma[i] > 0 and close[i] > ma[i]) else 0
        day_ret = close[i] / close[i - 1] - 1.0 if sig == 1 else 0.02 / 250.0
        if target != sig:
            day_ret -= cost
            sig = target
        nav.append(nav[-1] * (1 + day_ret))
    return np.array(nav)


def run_momentum_rotation(
    all_dates: List[str],
    series: Dict[str, np.ndarray],
    lookback: int,
    top_n: int = 1,
    rebal: int = 20,
    cost: float = COST,
    use_abs_filter: bool = False,
) -> np.ndarray:
    """截面动量轮动：每 rebal 日按 lookback 日动量排序，持有前 top_n 名。"""
    keys = list(series.keys())
    aligned = np.full((len(all_dates), len(keys)), np.nan)
    for j, k in enumerate(keys):
        d0, c0 = series[k]  # type: ignore
        idx = {d: i for i, d in enumerate(d0)}
        for i, d in enumerate(all_dates):
            if d in idx:
                aligned[i, j] = c0[idx[d]]
    # 前值填充
    for j in range(len(keys)):
        last = np.nan
        for i in range(len(all_dates)):
            if np.isnan(aligned[i, j]):
                aligned[i, j] = last
            else:
                last = aligned[i, j]

    nav = [1.0]
    holding = -1
    for i in range(1, len(all_dates)):
        day_ret = 0.0
        if i >= lookback:
            if i % rebal == 0:
                mom = aligned[i] / aligned[i - lookback] - 1.0
                valid = ~np.isnan(mom)
                if valid.any():
                    order = np.argsort(np.where(valid, mom, -9e9))[::-1]
                    pick = int(order[0]) if top_n == 1 else -1
                    if use_abs_filter and mom[pick] <= 0:
                        pick = -1
                    if pick != holding:
                        day_ret -= cost
                    holding = pick
        if holding >= 0:
            day_ret += aligned[i, holding] / aligned[i - 1, holding] - 1.0
        else:
            day_ret += 0.02 / 250.0
        nav.append(nav[-1] * (1 + day_ret))
    return np.array(nav)


def run_reversal(dates: List[str], close: np.ndarray, n: int, cost: float = COST) -> np.ndarray:
    """短周期反转：过去 n 日跌幅超阈值则持有，涨回均值则离场。"""
    nav = [1.0]
    sig = 0
    for i in range(1, len(close)):
        day_ret = 0.0
        if i >= n:
            r = close[i - 1] / close[i - n] - 1.0
            target = 1 if r < -0.05 else 0
            if target != sig:
                day_ret -= cost
                sig = target
        if sig == 1:
            day_ret += close[i] / close[i - 1] - 1.0
        else:
            day_ret += 0.02 / 250.0
        nav.append(nav[-1] * (1 + day_ret))
    return np.array(nav)


def run_vol_target(dates: List[str], close: np.ndarray, target_vol: float = 0.15, n: int = 20) -> np.ndarray:
    """波动率目标化：按近 n 日实现波动调整仓位，使组合波动接近目标。"""
    nav = [1.0]
    rets = close[1:] / close[:-1] - 1.0
    for i in range(1, len(close)):
        if i <= n:
            nav.append(nav[-1] * (1 + rets[i - 1]))
            continue
        rv = float(np.std(rets[i - n : i]) * math.sqrt(250))
        lev = min(2.0, target_vol / rv) if rv > 1e-6 else 1.0
        nav.append(nav[-1] * (1 + rets[i - 1] * lev))
    return np.array(nav)


def main() -> None:
    data = {}
    for k, fn in FILES.items():
        p = DATA / fn
        if p.is_file():
            data[k] = load(p)
            print("{0:8s} {1} ~ {2}  {3} 根".format(k, data[k][0][0], data[k][0][-1], len(data[k][0])))

    print("\n" + "=" * 100)
    print("【基准：买入持有】")
    print("=" * 100)
    rows = []
    for k, (d, c) in data.items():
        nav = c / c[0]
        rows.append(stats(nav, d, k))
    print("{0:22s} {1:>9s} {2:>8s} {3:>8s} {4:>9s} {5:>8s}".format(
        "策略", "累计收益", "年化", "年化波动", "最大回撤", "夏普"))
    for r in rows:
        print("{0:22s} {1:>8.1f}% {2:>7.2f}% {3:>7.2f}% {4:>8.2f}% {5:>8.2f}".format(
            r["name"], r["total_ret"], r["cagr"], r["vol"], r["mdd"], r["sharpe"]))

    print("\n" + "=" * 100)
    print("【方向一：单指数趋势择时（均线系统）】")
    print("=" * 100)
    print("{0:26s} {1:>9s} {2:>8s} {3:>9s} {4:>8s} {5:>8s}".format(
        "策略", "累计收益", "年化", "最大回撤", "夏普", "卡玛"))
    for mkt in ("CSI300", "CSI1000", "NASDAQ"):
        if mkt not in data:
            continue
        d, c = data[mkt]
        for n in (60, 120, 200):
            nav = run_ma_timing(d, c, n)
            r = stats(nav, d, "{0} MA{1} 择时".format(mkt, n))
            print("{0:26s} {1:>8.1f}% {2:>7.2f}% {3:>8.2f}% {4:>8.2f} {5:>8.2f}".format(
                r["name"], r["total_ret"], r["cagr"], r["mdd"], r["sharpe"], r["calmar"]))
        bh = stats(c / c[0], d, "")
        print("{0:26s} {1:>8.1f}% {2:>7.2f}% {3:>8.2f}% {4:>8.2f} {5:>8.2f}".format(
            "  （对比：" + mkt + " 买入持有）", bh["total_ret"], bh["cagr"], bh["mdd"], bh["sharpe"], bh["calmar"]))
        print()

    print("=" * 100)
    print("【方向二：多指数截面动量轮动】")
    print("=" * 100)
    a = sorted(set(data["CSI300"][0]) & set(data["CSI500"][0]) & set(data["CSI1000"][0]))
    print("共同交易日 {0} 天（{1} ~ {2}）\n".format(len(a), a[0], a[-1]))
    pool = {
        "CSI300": (a, np.interp(np.arange(len(a)), np.arange(len(data["CSI300"][0])), data["CSI300"][1])),
        "CSI500": (a, np.interp(np.arange(len(a)), np.arange(len(data["CSI500"][0])), data["CSI500"][1])),
        "CSI1000": (a, np.interp(np.arange(len(a)), np.arange(len(data["CSI1000"][0])), data["CSI1000"][1])),
    }
    # 精确对齐（用日期映射而非插值）
    for k in pool:
        full_d, full_c = data[k]
        m = {d: v for d, v in zip(full_d, full_c)}
        pool[k] = (a, np.array([m[d] for d in a]))

    print("{0:34s} {1:>9s} {2:>8s} {3:>9s} {4:>8s} {5:>8s}".format(
        "策略", "累计收益", "年化", "最大回撤", "夏普", "卡玛"))
    for lb in (20, 60, 120):
        for rebal in (10, 20):
            nav = run_momentum_rotation(a, pool, lookback=lb, top_n=1, rebal=rebal)
            r = stats(nav, a, "三选一动量 LB{0} 每{1}日".format(lb, rebal))
            print("{0:34s} {1:>8.1f}% {2:>7.2f}% {3:>8.2f}% {4:>8.2f} {5:>8.2f}".format(
                r["name"], r["total_ret"], r["cagr"], r["mdd"], r["sharpe"], r["calmar"]))
        nav = run_momentum_rotation(a, pool, lookback=lb, top_n=1, rebal=20, use_abs_filter=True)
        r = stats(nav, a, "三选一 LB{0} + 绝对动量过滤".format(lb))
        print("{0:34s} {1:>8.1f}% {2:>7.2f}% {3:>8.2f}% {4:>8.2f} {5:>8.2f}".format(
            r["name"], r["total_ret"], r["cagr"], r["mdd"], r["sharpe"], r["calmar"]))

    print("\n" + "=" * 100)
    print("【方向三：短周期反转 / 波动率目标】")
    print("=" * 100)
    print("{0:30s} {1:>9s} {2:>8s} {3:>9s} {4:>8s}".format(
        "策略", "累计收益", "年化", "最大回撤", "夏普"))
    for mkt in ("CSI300", "CSI1000"):
        d, c = data[mkt]
        for n in (5, 10):
            nav = run_reversal(d, c, n)
            r = stats(nav, d, "{0} {1}日反转抄底".format(mkt, n))
            print("{0:30s} {1:>8.1f}% {2:>7.2f}% {3:>8.2f}% {4:>8.2f}".format(
                r["name"], r["total_ret"], r["cagr"], r["mdd"], r["sharpe"]))
    for mkt in ("CSI300", "CSI1000"):
        d, c = data[mkt]
        nav = run_vol_target(d, c, 0.15)
        r = stats(nav, d, "{0} 15%波动目标".format(mkt))
        print("{0:30s} {1:>8.1f}% {2:>7.2f}% {3:>8.2f}% {4:>8.2f}".format(
            r["name"], r["total_ret"], r["cagr"], r["mdd"], r["sharpe"]))


if __name__ == "__main__":
    main()
