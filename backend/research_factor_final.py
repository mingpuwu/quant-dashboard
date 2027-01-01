#!/usr/bin/env python3
"""最终确认：把「每年都为正」的因子组合起来，并检验参数敏感性。

已验证每年都正的因子只有三个：
  小市值(size)  /  低流动性(liq)  /  20日反转(rev20)
其余因子（BP、EP、低波动）在 2025 年出现大幅负超额，不稳定。

本脚本检查：
1. 这三者组合后的风险调整收益（不只是收益，还要看波动和回撤）
2. 换不同持仓数（Top 5%/10%/20%/30%）是否依然有效
3. 换不同调仓周期（10/20/40 日）是否依然有效
4. 用日频净值算真实夏普与最大回撤
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

import research_factor_ic as fi
import research_factor_composite as fc

CACHE = fi.CACHE


def run_with_daily_nav(
    factors: Dict[str, np.ndarray],
    close: np.ndarray,
    dates: List[str],
    weights: Dict[str, float],
    top_frac: float = 0.1,
    step: int = 20,
    start: str = "2024-01-01",
    end: str = "2026-12-31",
) -> Dict[str, Any]:
    """用逐日盯市的方式构造净值曲线，得到真实的波动与回撤。"""
    reb = [i for i in fi.rebalance_dates(dates, start=start, step=step) if dates[i] <= end]
    if len(reb) < 3:
        return {}

    # 记录每个调仓周期持有的股票索引
    holdings: List[Tuple[int, int, List[int]]] = []
    for k in range(len(reb) - 1):
        i = reb[k]
        j = min(reb[k] + step, len(dates) - 1)
        score = fc.build_composite(factors, weights, i)
        fwd_ok = np.isfinite(close[j])
        mask = np.isfinite(score) & fwd_ok
        if mask.sum() < 100:
            continue
        idx = np.where(mask)[0]
        order = idx[np.argsort(score[idx])[::-1]]
        n_pick = max(10, int(len(order) * top_frac))
        holdings.append((i, j, list(order[:n_pick])))

    if not holdings:
        return {}

    # 日频等权持有组合净值
    nav_port = [1.0]
    nav_base = [1.0]
    for i, j, picks in holdings:
        for t in range(i + 1, j + 1):
            if t >= len(dates):
                break
            r = close[t] / close[t - 1] - 1.0
            pr = float(np.nanmean(r[picks]))
            allfin = np.isfinite(r)
            br = float(np.nanmean(r[allfin])) if allfin.sum() > 0 else 0.0
            nav_port.append(nav_port[-1] * (1 + pr))
            nav_base.append(nav_base[-1] * (1 + br))

    p = np.array(nav_port)
    b = np.array(nav_base)
    years = len(p) / 250.0

    def metrics(nav: np.ndarray) -> Tuple[float, float, float, float]:
        tot = (nav[-1] - 1) * 100
        cagr = ((nav[-1]) ** (1 / years) - 1) * 100 if years > 0.2 and nav[-1] > 0 else 0.0
        d = nav[1:] / nav[:-1] - 1.0
        vol = float(np.std(d) * math.sqrt(250)) * 100
        pk = np.maximum.accumulate(nav)
        mdd = float(np.min(nav / pk - 1.0)) * 100
        return tot, cagr, vol, mdd

    pt, pc, pv, pm = metrics(p)
    bt, bc, bv, bm = metrics(b)
    sharpe_p = (pc - 2.0) / pv if pv > 1e-6 else 0.0
    sharpe_b = (bc - 2.0) / bv if bv > 1e-6 else 0.0

    return {
        "port_tot": round(pt, 1),
        "port_cagr": round(pc, 2),
        "port_vol": round(pv, 2),
        "port_mdd": round(pm, 1),
        "port_sharpe": round(sharpe_p, 2),
        "base_tot": round(bt, 1),
        "base_cagr": round(bc, 2),
        "base_vol": round(bv, 2),
        "base_mdd": round(bm, 1),
        "base_sharpe": round(sharpe_b, 2),
        "excess_cagr": round(pc - bc, 2),
    }


def main() -> None:
    codes, dates, factors, close, ret1, fbook = fi.build_panel()
    print("股票 {0} 只 × {1} 天\n".format(len(codes), len(dates)))

    schemes: List[Tuple[str, Dict[str, float]]] = [
        ("纯小市值", {"size": 1.0}),
        ("纯低流动性", {"liq": 1.0}),
        ("纯20日反转", {"rev20": 1.0}),
        ("小市值+反转", {"size": 0.6, "rev20": 0.4}),
        ("小市值+低流动", {"size": 0.5, "liq": 0.5}),
        ("三者等权", {"size": 0.34, "liq": 0.33, "rev20": 0.33}),
        ("小市值+反转+低流动(4:4:2)", {"size": 0.4, "rev20": 0.4, "liq": 0.2}),
    ]

    print("=" * 118)
    print("【风险调整后表现 2024-01 ~ 2026-12，Top10% 等权，20日调仓】")
    print("=" * 118)
    print("{0:24s} {1:>8s} {2:>8s} {3:>8s} {4:>8s} {5:>8s} {6:>9s} {7:>9s}".format(
        "方案", "组合收益", "组合年化", "组合波动", "组合回撤", "组合夏普", "基准回撤", "超额年化"))
    print("-" * 118)
    rows = []
    for name, w in schemes:
        r = run_with_daily_nav(factors, close, dates, w)
        if not r:
            continue
        rows.append((name, w, r))
        print("{0:24s} {1:>7.1f}% {2:>7.2f}% {3:>7.2f}% {4:>7.1f}% {5:>8.2f} {6:>8.1f}% {7:>8.2f}%".format(
            name, r["port_tot"], r["port_cagr"], r["port_vol"], r["port_mdd"],
            r["port_sharpe"], r["base_mdd"], r["excess_cagr"]))
    print("=" * 118)

    # 参数敏感性
    print("\n" + "=" * 118)
    print("【参数敏感性：最优方案换持仓比例与调仓周期】")
    print("=" * 118)
    best_name, best_w, _ = max(rows, key=lambda x: x[2]["port_sharpe"]) if rows else ("", {}, {})
    print("测试方案：{0}\n".format(best_name))
    print("{0:12s} {1:>10s} {2:>10s} {3:>10s} {4:>10s} {5:>10s}".format(
        "调仓周期", "Top5%", "Top10%", "Top20%", "Top30%", "基准年化"))
    print("-" * 118)
    for step in (10, 20, 40):
        cells = []
        for tf in (0.05, 0.10, 0.20, 0.30):
            r = run_with_daily_nav(factors, close, dates, best_w, top_frac=tf, step=step)
            cells.append("{0:+.1f}%".format(r["excess_cagr"]) if r else "—")
        rb = run_with_daily_nav(factors, close, dates, best_w, top_frac=0.1, step=step)
        base = "{0:+.1f}%".format(rb["base_cagr"]) if rb else "—"
        print("{0:12s} {1:>10s} {2:>10s} {3:>10s} {4:>10s} {5:>10s}".format(
            "{0}日".format(step), cells[0], cells[1], cells[2], cells[3], base))

    print("\n说明：表格内为「相对等权基准的年化超额」，正数表示跑赢。")

    out = CACHE / "final_factor_summary.json"
    out.write_text(
        json.dumps([{"name": n, "weights": w, **r} for n, w, r in rows], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("\n已保存 {0}".format(out.name))


if __name__ == "__main__":
    main()
