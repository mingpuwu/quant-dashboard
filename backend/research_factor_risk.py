#!/usr/bin/env python3
"""风险体检：小市值+低流动组合的真实回撤过程与极端期表现。

重点回答：
1. -43% 回撤发生在什么时候，持续多久？
2. 2024 年初微盘股流动性危机时，组合跌了多少？
3. 这个样本期（2024-2026）是不是特殊的小盘牛市？拉长看会怎样？
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

import numpy as np

import research_factor_ic as fi
import research_factor_composite as fc


def build_nav(factors, close, dates, weights, top_frac=0.1, step=20):
    reb = fi.rebalance_dates(dates, start="2024-01-01", step=step)
    holdings = []
    for k in range(len(reb) - 1):
        i = reb[k]
        j = min(reb[k] + step, len(dates) - 1)
        score = fc.build_composite(factors, weights, i)
        mask = np.isfinite(score) & np.isfinite(close[j])
        if mask.sum() < 100:
            continue
        idx = np.where(mask)[0]
        order = idx[np.argsort(score[idx])[::-1]]
        holdings.append((i, j, list(order[: max(10, int(len(order) * top_frac))])))

    nav = [1.0]
    navb = [1.0]
    dlist = [dates[holdings[0][0]]]
    for i, j, picks in holdings:
        for t in range(i + 1, j + 1):
            if t >= len(dates):
                break
            r = close[t] / close[t - 1] - 1.0
            nav.append(nav[-1] * (1 + float(np.nanmean(r[picks]))))
            allf = np.isfinite(r)
            navb.append(navb[-1] * (1 + float(np.nanmean(r[allf]))))
            dlist.append(dates[t])
    return np.array(nav), np.array(navb), dlist


def main() -> None:
    codes, dates, factors, close, ret1, fbook = fi.build_panel()
    w = {"size": 0.5, "liq": 0.5}
    nav, navb, dlist = build_nav(factors, close, dates, w)
    print("净值曲线长度 {0} 天（{1} ~ {2}）\n".format(len(nav), dlist[0], dlist[-1]))

    # 回撤过程
    pk = np.maximum.accumulate(nav)
    dd = nav / pk - 1.0
    worst_i = int(np.argmin(dd))
    pk_i = int(np.argmax(nav[: worst_i + 1]))
    print("=== 最大回撤 ===")
    print("  最深回撤 {0:.2f}%，发生在 {1}".format(dd[worst_i] * 100, dlist[worst_i]))
    print("  前高出现在 {0}，从高点到低点历时 {1} 个交易日".format(dlist[pk_i], worst_i - pk_i))
    # 恢复时间
    recover_i = None
    for t in range(worst_i, len(nav)):
        if nav[t] >= nav[pk_i]:
            recover_i = t
            break
    if recover_i:
        print("  恢复到前高用了 {0} 个交易日（{1}）".format(recover_i - worst_i, dlist[recover_i]))
    else:
        print("  截至样本末仍未恢复前高")

    # 基准对比
    pkb = np.maximum.accumulate(navb)
    ddb = navb / pkb - 1.0
    print("\n=== 同期基准（等权） ===")
    print("  最深回撤 {0:.2f}%，发生在 {1}".format(ddb.min() * 100, dlist[int(np.argmin(ddb))]))

    # 极端月份
    print("\n=== 关键时段表现 ===")
    segs = [
        ("2024-01-02", "2024-02-29", "2024年初微盘股流动性危机"),
        ("2024-09-20", "2024-10-15", "2024年9月底暴力反弹"),
        ("2025-01-01", "2025-02-15", "2025年初"),
        ("2026-06-01", "2026-07-31", "2026年6-7月调整"),
        ("2026-09-20", "2026-11-30", "2026年9-11月小盘退潮"),
    ]
    for s, e, label in segs:
        idx = [i for i, d in enumerate(dlist) if s <= d <= e]
        if len(idx) < 2:
            continue
        pr = (nav[idx[-1]] / nav[idx[0]] - 1) * 100
        br = (navb[idx[-1]] / navb[idx[0]] - 1) * 100
        print("  {0:22s} 组合 {1:>+8.2f}%  基准 {2:>+8.2f}%  超额 {3:>+8.2f}%".format(
            label, pr, br, pr - br))

    # 月度胜率
    print("\n=== 逐月超额分布 ===")
    monthly: Dict[str, Tuple[float, float]] = {}
    for t in range(1, len(dlist)):
        m = dlist[t][:7]
        pr = nav[t] / nav[t - 1] - 1.0
        br = navb[t] / navb[t - 1] - 1.0
        if m in monthly:
            monthly[m] = (monthly[m][0] * (1 + pr), monthly[m][1] * (1 + br))
        else:
            monthly[m] = (1 + pr, 1 + br)
    wins = 0
    total = 0
    worst_months = []
    for m in sorted(monthly):
        p, b = monthly[m]
        ex = ((p - 1) - (b - 1)) * 100
        total += 1
        if ex > 0:
            wins += 1
        worst_months.append((ex, m))
    worst_months.sort()
    print("  月超额为正 {0}/{1}（{2:.0f}%）".format(wins, total, wins / total * 100))
    print("  最差 5 个月：")
    for ex, m in worst_months[:5]:
        print("    {0}  超额 {1:+.2f}%".format(m, ex))
    print("  最好 3 个月：")
    for ex, m in worst_months[-3:][::-1]:
        print("    {0}  超额 {1:+.2f}%".format(m, ex))

    print("\n=== 样本期性质判断 ===")
    years = len(nav) / 250.0
    base_cagr = (navb[-1] ** (1 / years) - 1) * 100
    print("  基准（小盘等权）年化 {0:+.2f}%".format(base_cagr))
    if base_cagr > 12:
        print("  ⚠ 这是明显的小盘牛市样本期，超额收益在其他市场环境下会大幅缩水。")
    print("  组合年化 {0:+.2f}%，波动放大，回撤 {1:.1f}%".format(
        (nav[-1] ** (1 / years) - 1) * 100, dd.min() * 100))


if __name__ == "__main__":
    main()
