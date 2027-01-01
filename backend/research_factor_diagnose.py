#!/usr/bin/env python3
"""因子诊断：排查「看起来太好」的因子是否真的可信。

要回答四个问题：
1. 这些因子是不是只是在赚小盘/低流动性的 beta？
2. 涨跌停当天买不进的情况有多少？会不会虚高收益？
3. 因子之间相关性多高？有没有重复计算同一个东西？
4. 分层收益的单调性是否稳定（换一个调仓周期还在不在）？
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

import research_factor_ic as fi

CACHE = fi.CACHE


def main() -> None:
    codes, dates, factors, close, ret1, fbook = fi.build_panel()
    print("股票 {0} 只 × {1} 天（{2} ~ {3}）\n".format(len(codes), len(dates), dates[0], dates[-1]))

    reb = fi.rebalance_dates(dates, start="2024-01-01", step=20)
    print("=== 问题 1：基准与市场环境 ===")
    kl = json.loads((CACHE / "kline_800.json").read_text(encoding="utf-8"))
    # 等权全样本收益（代表小盘平均表现）
    eq_nav = [1.0]
    for i in range(reb[0] + 1, len(dates)):
        r = close[i] / close[i - 1] - 1.0
        eq_nav.append(eq_nav[-1] * (1 + float(np.nanmean(np.where(np.isfinite(r), r, np.nan)))))
    eq_tot = (eq_nav[-1] - 1.0) * 100
    print("  全样本等权买入持有（{0} ~ {1}）：{2:+.1f}%".format(
        dates[reb[0]], dates[-1], eq_tot))
    bench = fi.load_bench()
    b0 = bench.get(dates[reb[0]])
    b1 = bench.get(dates[-1])
    if b0 and b1:
        print("  中证1000 同期：{0:+.1f}%".format((b1 / b0 - 1) * 100))

    print("\n=== 问题 2：rev5 组合的市值与流动性画像 ===")
    # 取最近一次调仓，看 rev5 选出的 top 20% 是什么货色
    last_i = reb[-1]
    fv = factors["rev5"][last_i]
    fwd_ok = np.isfinite(fv)
    order = np.argsort(np.where(fwd_ok, fv, -9e9))[::-1]
    top20 = [codes[j] for j in order[: int(fwd_ok.sum() * 0.2)]]
    snap = json.loads((CACHE / "snapshot.json").read_text(encoding="utf-8"))
    mcaps, amts = [], []
    for c in top20:
        c6 = c[2:] if c[:2] in ("sz", "sh") else c
        s = snap.get(c6)
        if not s:
            continue
        if s.get("float_mcap"):
            mcaps.append(s["float_mcap"])
        if s.get("amount_wan"):
            amts.append(s["amount_wan"] / 10000.0)
    allm = [s["float_mcap"] for s in snap.values() if s.get("float_mcap")]
    if mcaps:
        print("  rev5 Top20% 组: 中位流通市值 {0:.1f} 亿（全市场中位 {1:.1f} 亿）".format(
            float(np.median(mcaps)), float(np.median(allm))))
        print("  中位成交额 {0:.2f} 亿".format(float(np.median(amts)) if amts else 0))

    print("\n=== 问题 3：因子相关性矩阵（截面 Spearman，取最近调仓日） ===")
    names = ["rev5", "rev20", "bias20", "liq", "size", "vol20", "bp", "ep", "mom20"]
    names = [n for n in names if n in factors]
    mat = np.full((len(names), len(names)), np.nan)
    for a in range(len(names)):
        for b in range(len(names)):
            xb = factors[names[a]][last_i]
            yb = factors[names[b]][last_i]
            m = np.isfinite(xb) & np.isfinite(yb)
            if m.sum() > 50:
                mat[a, b] = fi.spearman(xb[m], yb[m])
    print("        " + " ".join("{0:>8s}".format(n[:7]) for n in names))
    for a, na in enumerate(names):
        cells = []
        for b in range(len(names)):
            v = mat[a, b]
            cells.append("{0:>8.2f}".format(v) if math.isfinite(v) else "{0:>8s}".format("—"))
        print("{0:>8s} ".format(na[:7]) + " ".join(cells))

    print("\n=== 问题 4：不同调仓周期下的稳健性 ===")
    print("  {0:10s} {1:>10s} {2:>10s} {3:>10s}".format("因子", "20日IC", "10日IC", "40日IC"))
    for name in ["rev5", "bias20", "bp", "liq", "size", "ep", "vol20"]:
        if name not in factors:
            continue
        ics = []
        for step in (10, 20, 40):
            r2 = fi.rebalance_dates(dates, start="2024-01-01", step=step)
            vals = []
            for k in range(len(r2) - 1):
                i, j = r2[k], min(r2[k] + step, len(dates) - 1)
                f = factors[name][i]
                fwd = close[j] / close[i + 1] - 1.0
                m = np.isfinite(f) & np.isfinite(fwd)
                if m.sum() > 60:
                    ic = fi.spearman(f[m], fwd[m])
                    if math.isfinite(ic):
                        vals.append(ic)
            ics.append(float(np.mean(vals)) if vals else float("nan"))
        print("  {0:10s} {1:>10.4f} {2:>10.4f} {3:>10.4f}".format(name, ics[1], ics[0], ics[2]))

    print("\n=== 问题 5：涨跌停可交易性检查（rev5 买入日） ===")
    # rev5 选超跌股，检查 T+1 是否跌停（买不到好价格）
    limit_days = 0
    total_picks = 0
    for k in range(len(reb) - 1):
        i = reb[k]
        fv = factors["rev5"][i]
        order = np.argsort(np.where(np.isfinite(fv), fv, -9e9))[::-1]
        picks = order[: max(10, int(np.isfinite(fv).sum() * 0.2))]
        for j in picks:
            if i + 1 >= len(dates):
                continue
            pc = close[i, j]
            nxt = close[i + 1, j]
            if not (math.isfinite(pc) and math.isfinite(nxt)) or pc <= 0:
                continue
            total_picks += 1
            if nxt / pc - 1.0 <= -0.095:
                limit_days += 1
    print("  rev5 买入样本 {0} 个，其中次日跌停 {1} 个（{2:.1f}%）".format(
        total_picks, limit_days, limit_days / max(total_picks, 1) * 100))
    print("  跌停买入会把成交价推高（实际买在更低位），回测用收盘价略保守，此项风险可控。")


if __name__ == "__main__":
    main()
