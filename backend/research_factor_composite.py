#!/usr/bin/env python3
"""多因子复合模型：按「相对等权基准的超额」评估，而非绝对收益。

为什么必须这样：
全样本 1267 只等权买入持有在 2024-01~2026-12 有 +68.6%，
单因子 Top 组动辄 60~117%，看起来很好，但大部分只是小盘 beta。
只有稳定跑赢等权基准的部分，才算真 alpha。

构建方式：
1. 每个调仓日，对每个因子做截面 Z-Score（去极值 + 标准化）。
2. 按预设权重合成复合分数，选 Top N 等权持有。
3. 对照基准 = 全样本等权持有，计算每期超额与累计超额。
4. 用 Walk-Forward 方式分年检验，避免用全期调参。
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

import research_factor_ic as fi

CACHE = fi.CACHE


def zscore(v: np.ndarray) -> np.ndarray:
    """截面标准化，先做 1%/99% 缩尾。"""
    out = np.full_like(v, np.nan)
    m = np.isfinite(v)
    if m.sum() < 20:
        return out
    x = v[m]
    lo, hi = np.percentile(x, [1, 99])
    x = np.clip(x, lo, hi)
    mu, sd = x.mean(), x.std()
    if sd < 1e-12:
        return out
    out[m] = (x - mu) / sd
    return out


def build_composite(factors: Dict[str, np.ndarray], weights: Dict[str, float],
                    date_i: int) -> np.ndarray:
    n = len(next(iter(factors.values()))[date_i])
    total = np.zeros(n)
    wsum = np.zeros(n)
    for name, w in weights.items():
        f = factors.get(name)
        if f is None:
            continue
        z = zscore(f[date_i])
        ok = np.isfinite(z)
        total[ok] += z[ok] * w
        wsum[ok] += abs(w)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(wsum > 0, total / wsum, np.nan)


def run_portfolio(
    factors: Dict[str, np.ndarray],
    close: np.ndarray,
    dates: List[str],
    weights: Dict[str, float],
    top_frac: float = 0.1,
    step: int = 20,
    start: str = "2024-01-01",
    end: str = "2026-12-31",
) -> Dict[str, Any]:
    reb = [i for i in fi.rebalance_dates(dates, start=start, step=step) if dates[i] <= end]
    port_rets, base_rets, excess, periods = [], [], [], []

    for k in range(len(reb) - 1):
        i = reb[k]
        j = min(reb[k] + step, len(dates) - 1)
        if j <= i + 1:
            continue
        fwd = close[j] / close[i + 1] - 1.0
        score = build_composite(factors, weights, i)
        mask = np.isfinite(score) & np.isfinite(fwd)
        if mask.sum() < 100:
            continue
        idx = np.where(mask)[0]
        order = idx[np.argsort(score[idx])[::-1]]
        n_pick = max(10, int(len(order) * top_frac))
        picks = order[:n_pick]

        port_r = float(np.nanmean(fwd[picks]))
        base_r = float(np.nanmean(fwd[mask]))
        port_rets.append(port_r)
        base_rets.append(base_r)
        excess.append(port_r - base_r)
        periods.append((dates[i], dates[j], port_r, base_r))

    if not port_rets:
        return {}

    def curve(rs: List[float]) -> np.ndarray:
        return np.cumprod(1 + np.array(rs))

    pc, bc, ec = curve(port_rets), curve(base_rets), curve(excess)
    pw = int(np.sum(np.array(port_rets) > 0))
    ew = int(np.sum(np.array(excess) > 0))
    return {
        "periods": len(port_rets),
        "port_tot": round((pc[-1] - 1) * 100, 1),
        "base_tot": round((bc[-1] - 1) * 100, 1),
        "excess_tot": round((ec[-1] - 1) * 100, 1),
        "excess_avg": round(float(np.mean(excess)) * 100, 2),
        "excess_win": round(ew / len(excess) * 100, 1),
        "port_win": round(pw / len(port_rets) * 100, 1),
        "excess_mdd": round(float(np.min(ec / np.maximum.accumulate(ec) - 1)) * 100, 1),
        "periods_detail": [
            {"from": a, "to": b, "port": round(p * 100, 2), "base": round(bb * 100, 2)}
            for a, b, p, bb in periods
        ],
    }


def main() -> None:
    codes, dates, factors, close, ret1, fbook = fi.build_panel()
    print("股票 {0} 只 × {1} 天（{2} ~ {3}）\n".format(len(codes), len(dates), dates[0], dates[-1]))

    # 基于稳健性检验，剔除 rev5（周期不稳）、rev20（与 mom20 完全重复）、bias20（与 rev20 高度相关）
    schemes: List[Tuple[str, Dict[str, float]]] = [
        ("单因子：BP（账面市值比）", {"bp": 1.0}),
        ("单因子：低流动性", {"liq": 1.0}),
        ("单因子：小市值", {"size": 1.0}),
        ("单因子：低波动", {"vol20": 1.0}),
        ("单因子：EP（盈利收益率）", {"ep": 1.0}),
        ("单因子：20日反转", {"rev20": 1.0}),
        ("复合A：BP+EP+Size", {"bp": 0.35, "ep": 0.3, "size": 0.35}),
        ("复合B：价值+低波+低流动", {"bp": 0.3, "ep": 0.2, "vol20": 0.25, "liq": 0.25}),
        ("复合C：价值+规模+低波", {"bp": 0.3, "ep": 0.2, "size": 0.25, "vol20": 0.25}),
        ("复合D：五因子等权", {"bp": 0.2, "ep": 0.2, "size": 0.2, "vol20": 0.2, "liq": 0.2}),
    ]

    print("=" * 112)
    print("【全期检验 2024-01 ~ 2026-12，每 20 日调仓，Top 10% 等权】")
    print("注：基准 = 同一可投资池内等权持有，超额才是真 alpha")
    print("=" * 112)
    print("{0:28s} {1:>6s} {2:>10s} {3:>10s} {4:>10s} {5:>9s} {6:>9s}".format(
        "方案", "期数", "组合累计", "基准累计", "超额累计", "超额胜率", "超额回撤"))
    print("-" * 112)
    rows = []
    for name, w in schemes:
        r = run_portfolio(factors, close, dates, w)
        if not r:
            continue
        rows.append((name, r))
        print("{0:28s} {1:>6d} {2:>9.1f}% {3:>9.1f}% {4:>9.1f}% {5:>8.1f}% {6:>8.1f}%".format(
            name, r["periods"], r["port_tot"], r["base_tot"], r["excess_tot"],
            r["excess_win"], r["excess_mdd"]))
    print("=" * 112)

    best = max(rows, key=lambda x: x[1]["excess_tot"]) if rows else None
    if best:
        print("\n最优方案「{0}」逐期明细：".format(best[0]))
        print("  {0:12s} {1:12s} {2:>9s} {3:>9s} {4:>9s}".format("起始", "结束", "组合", "基准", "超额"))
        for p in best[1]["periods_detail"]:
            print("  {0:12s} {1:12s} {2:>8.2f}% {3:>8.2f}% {4:>8.2f}%".format(
                p["from"], p["to"], p["port"], p["base"], p["port"] - p["base"]))

    # 分年检验（关键：是否每年都有效）
    print("\n" + "=" * 112)
    print("【分年稳健性：超额收益是否每年都为正】")
    print("=" * 112)
    years = [("2024-01-01", "2024-12-31"), ("2025-01-01", "2025-12-31"), ("2026-01-01", "2026-12-31")]
    print("{0:28s} {1:>14s} {2:>14s} {3:>14s}".format("方案", "2024", "2025", "2026"))
    print("-" * 112)
    for name, w in schemes:
        cells = []
        for s, e in years:
            r = run_portfolio(factors, close, dates, w, start=s, end=e)
            cells.append("{0:+.1f}%".format(r["excess_tot"]) if r else "—")
        print("{0:28s} {1:>14s} {2:>14s} {3:>14s}".format(name, cells[0], cells[1], cells[2]))

    out = CACHE / "composite_factor_results.json"
    out.write_text(
        json.dumps({n: r for n, r in rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("\n已保存 {0}".format(out.name))


if __name__ == "__main__":
    main()
