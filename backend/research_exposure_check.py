#!/usr/bin/env python3
"""检验上一轮策略的「真实市场暴露」：避免把「八成时间空仓 + 现金利息」误读成 alpha。

同时补充：
1. 分层对比（2018-2020 / 2021-2023 / 2024-2026），看是否只在某一段有效。
2. 用本地已有的国家队 ETF 与风格资金流数据做增量验证。
"""

from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

DATA = Path(__file__).resolve().parent / "data"
COST = 0.0005
CASH = 0.02 / 250.0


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
    }


def run_reversal_exposed(close: np.ndarray, n: int, drop: float = 0.05):
    """反转抄底，同时返回每日持仓状态，用于统计市场暴露。"""
    nav = [1.0]
    sig = 0
    exposure = []
    for i in range(1, len(close)):
        day_ret = 0.0
        if i >= n:
            r = close[i - 1] / close[i - n] - 1.0
            target = 1 if r < -drop else 0
            if target != sig:
                day_ret -= COST
                sig = target
        day_ret += (close[i] / close[i - 1] - 1.0) if sig == 1 else CASH
        exposure.append(sig)
        nav.append(nav[-1] * (1 + day_ret))
    return np.array(nav), np.array(exposure)


def run_ma_exposed(close: np.ndarray, n: int):
    nav = [1.0]
    sig = 0
    exposure = []
    ma = np.convolve(close, np.ones(n) / n, mode="full")[: len(close)]
    for i in range(1, len(close)):
        day_ret = 0.0
        target = 1 if (ma[i] > 0 and close[i] > ma[i]) else 0
        if target != sig:
            day_ret -= COST
            sig = target
        day_ret += (close[i] / close[i - 1] - 1.0) if sig == 1 else CASH
        exposure.append(sig)
        nav.append(nav[-1] * (1 + day_ret))
    return np.array(nav), np.array(exposure)


def main() -> None:
    csi300_d, csi300_c = load(DATA / "SH.000300_daily.csv")
    csi1000_d, csi1000_c = load(DATA / "SH.000852_daily.csv")
    nas_d, nas_c = load(DATA / "US.IXIC_daily.csv")

    print("=" * 104)
    print("【关键检验：持仓时间占比】——空仓期只赚现金利息，不能算真本事")
    print("=" * 104)
    print("{0:32s} {1:>8s} {2:>9s} {3:>8s} {4:>9s} {5:>8s}".format(
        "策略", "持仓占比", "累计收益", "年化", "最大回撤", "夏普"))
    for name, dates, close, kind, param in [
        ("CSI300 5日反转(跌5%)", csi300_d, csi300_c, "rev", 5),
        ("CSI300 10日反转(跌5%)", csi300_d, csi300_c, "rev", 10),
        ("CSI1000 5日反转(跌5%)", csi1000_d, csi1000_c, "rev", 5),
        ("CSI1000 10日反转(跌5%)", csi1000_d, csi1000_c, "rev", 10),
        ("CSI300 MA60 择时", csi300_d, csi300_c, "ma", 60),
        ("CSI1000 MA60 择时", csi1000_d, csi1000_c, "ma", 60),
        ("NASDAQ MA200 择时", nas_d, nas_c, "ma", 200),
    ]:
        if kind == "rev":
            nav, exp = run_reversal_exposed(close, param)
        else:
            nav, exp = run_ma_exposed(close, param)
        s = nav_stats(nav)
        print("{0:32s} {1:>7.1f}% {2:>8.1f}% {3:>8.2f}% {4:>8.2f}% {5:>8.2f}".format(
            name, exp.mean() * 100, s["total"], s["cagr"], s["mdd"], s["sharpe"]))

    print("\n结论提示：持仓占比 < 40% 的策略，收益主要来自「躲过了下跌」，")
    print("而不是选股或择时能力。这类策略在单边下跌的样本期天然占优。")

    print("\n" + "=" * 104)
    print("【分层检验：分段看是否只在某一段有效】")
    print("=" * 104)
    segs = [("2018-01-02", "2020-12-31"), ("2021-01-01", "2023-12-31"), ("2024-01-01", "2026-12-15")]
    print("{0:28s} {1:>14s} {2:>14s} {3:>14s}".format("策略", "2018-2020", "2021-2023", "2024-2026"))
    print("-" * 104)

    for name, dates, close, kind, param in [
        ("CSI300 买入持有", csi300_d, csi300_c, "bh", 0),
        ("CSI300 MA60 择时", csi300_d, csi300_c, "ma", 60),
        ("CSI300 10日反转", csi300_d, csi300_c, "rev", 10),
        ("CSI1000 买入持有", csi1000_d, csi1000_c, "bh", 0),
        ("CSI1000 MA60 择时", csi1000_d, csi1000_c, "ma", 60),
        ("CSI1000 10日反转", csi1000_d, csi1000_c, "rev", 10),
        ("NASDAQ 买入持有", nas_d, nas_c, "bh", 0),
        ("NASDAQ MA200 择时", nas_d, nas_c, "ma", 200),
    ]:
        if kind == "bh":
            nav, _ = close / close[0], None
        elif kind == "ma":
            nav, _ = run_ma_exposed(close, param)
        else:
            nav, _ = run_reversal_exposed(close, param)
        cells = []
        for s, e in segs:
            idx = [i for i, d in enumerate(dates) if s <= d <= e]
            if len(idx) < 40:
                cells.append("—")
                continue
            sub = nav[idx[0] : idx[-1] + 1]
            ret = sub[-1] / sub[0] - 1.0
            cells.append("{0:+.1f}%".format(ret * 100))
        print("{0:28s} {1:>14s} {2:>14s} {3:>14s}".format(name, cells[0], cells[1], cells[2]))

    # 国家队 ETF 数据
    nt = DATA / "national_team_csi500.csv"
    if nt.is_file():
        print("\n" + "=" * 104)
        print("【本地已有数据：国家队持仓指数（中证500）】")
        print("=" * 104)
        rows = []
        with nt.open("r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                d = (r.get("date") or "")[:10]
                try:
                    v = float(r["close"])
                except (KeyError, ValueError, TypeError):
                    continue
                if d and v > 0:
                    rows.append((d, v))
        if len(rows) > 60:
            ds = [x[0] for x in rows]
            cs = np.array([x[1] for x in rows])
            s = nav_stats(cs / cs[0])
            print("区间 {0} ~ {1}（{2} 天）".format(ds[0], ds[-1], len(ds)))
            print("买入持有：累计 {0:+.1f}%  年化 {1:+.2f}%  回撤 {2:+.2f}%  夏普 {3:+.2f}".format(
                s["total"], s["cagr"], s["mdd"], s["sharpe"]))
            for n in (20, 60):
                nav, exp = run_ma_exposed(cs, n)
                s2 = nav_stats(nav)
                print("MA{0} 择时：累计 {1:+.1f}%  年化 {2:+.2f}%  回撤 {3:+.2f}%  夏普 {4:+.2f}  持仓占比 {5:.0f}%".format(
                    n, s2["total"], s2["cagr"], s2["mdd"], s2["sharpe"], exp.mean() * 100))

    # 风格资金流
    sf = DATA / "style_etf_flow_daily.csv"
    if sf.is_file():
        print("\n" + "=" * 104)
        print("【本地已有数据：风格 ETF 资金流】")
        print("=" * 104)
        buckets: Dict[str, List[float]] = {}
        with sf.open("r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                b = r.get("bucket") or ""
                try:
                    v = float(r.get("main_in_flow") or 0)
                except ValueError:
                    continue
                buckets.setdefault(b, []).append(v)
        for b, vals in sorted(buckets.items()):
            arr = np.array(vals)
            print("  {0:6s} 记录 {1:5d} 条  日均主力净流入 {2:>12,.0f} 元  累计 {3:>15,.0f} 元".format(
                b, len(arr), arr.mean(), arr.sum()))


if __name__ == "__main__":
    main()
