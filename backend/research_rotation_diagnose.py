#!/usr/bin/env python3
"""拆穿最优动量参数：检查它是不是只是在长期持有纳斯达克。"""

from __future__ import annotations

from typing import Dict, List

import numpy as np

import research_multi_market as mm


def rotation_track(mat: np.ndarray, keys: List[str], lb: int, rebal: int, top_k: int = 1, abs_filter: bool = True):
    n, m = mat.shape
    nav = [1.0]
    cur = np.zeros(m)
    hold_counts = np.zeros(m)
    switches = 0
    last_pick = -1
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
            pick = int(np.argmax(tgt)) if tgt.sum() > 0 else -1
            if pick != last_pick:
                switches += 1
                last_pick = pick
            turnover = np.abs(tgt - cur).sum() / 2.0
            day_ret = -turnover * mm.COST
            cur = tgt
        else:
            day_ret = 0.0
        if cur.sum() > 0:
            day_ret += float((cur * (mat[i] / mat[i - 1] - 1.0)).sum())
            day_ret += (1.0 - cur.sum()) * mm.CASH_DAILY
            hold_counts[int(np.argmax(cur))] += 1
        else:
            day_ret += mm.CASH_DAILY
        nav.append(nav[-1] * (1 + day_ret))
    return np.array(nav), hold_counts, switches


def main() -> None:
    series = {
        "沪深300": mm.load("SH.000300_daily.csv"),
        "中证500": mm.load("SH.000905_daily.csv"),
        "中证1000": mm.load("SH.000852_daily.csv"),
        "纳斯达克": mm.load("US.IXIC_daily.csv"),
        "恒生": mm.load("HK.HSI_daily.csv"),
    }
    dates, mat = mm.align(series)
    keys = sorted(series)
    total_days = len(mat) - 1

    print("最优参数拆解：动量 LB20 每10日 + 绝对动量过滤\n")
    nav, holds, sw = rotation_track(mat, keys, 20, 10, 1, True)
    s = mm.stats(nav)
    print("累计 {0:+.1f}%  年化 {1:+.2f}%  回撤 {2:.2f}%  夏普 {3:.2f}  调仓 {4} 次".format(
        s["total"], s["cagr"], s["mdd"], s["sharpe"], sw))
    print("\n各标的持有天数占比：")
    for j, k in enumerate(keys):
        print("  {0:10s} {1:>5d} 天  {2:>5.1f}%".format(k, int(holds[j]), holds[j] / total_days * 100))
    cash_days = total_days - int(holds.sum())
    print("  {0:10s} {1:>5d} 天  {2:>5.1f}%".format("空仓", cash_days, cash_days / total_days * 100))

    print("\n参数邻域稳定性（同为每10日调仓）：")
    print("{0:24s} {1:>9s} {2:>9s} {3:>8s} {4:>10s}".format("参数", "年化", "最大回撤", "夏普", "纳指占比"))
    for lb in (10, 15, 20, 25, 30, 40):
        for rb in (5, 10, 15):
            nv, hd, _ = rotation_track(mat, keys, lb, rb, 1, True)
            st = mm.stats(nv)
            nas = hd[keys.index("纳斯达克")] / total_days * 100
            print("LB{0:<3d} 每{1:<3d}日{2:8s} {3:>8.2f}% {4:>8.2f}% {5:>8.2f} {6:>9.1f}%".format(
                lb, rb, "", st["cagr"], st["mdd"], st["sharpe"], nas))

    print("\n对照：单纯长期持有纳斯达克")
    j = keys.index("纳斯达克")
    st = mm.stats(mat[:, j] / mat[0, j])
    print("  年化 {0:+.2f}%  回撤 {1:.2f}%  夏普 {2:.2f}".format(st["cagr"], st["mdd"], st["sharpe"]))


if __name__ == "__main__":
    main()
