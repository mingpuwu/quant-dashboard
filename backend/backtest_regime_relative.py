#!/usr/bin/env python3
"""小盘风格门控 · 相对阈值检验。

问题：绝对温度阈值（如 >=48）受扩张窗口分位基准影响，2026 年 8 月后永久低于阈值，
等价于「某个时间点后完全停止交易」，并非真正的状态门控，容易把运气误判为有效。

改进：改用「相对自身历史分位」作为门控，即当前温度在过去 250 个交易日（约一年）
中的分位。这样无论分数绝对水平在哪一档，都能识别「当下是否处于退潮」。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fetch_smallcap_anomaly as eng  # noqa: E402
import backtest_smallcap_strategy as bt  # noqa: E402
import backtest_smallcap_monthly as monthly  # noqa: E402
import smallcap_regime as regime  # noqa: E402

ROLL_N = 250


def rolling_percentile_rank(bench_dates: List[str], raw: Dict[str, float]) -> Dict[str, float]:
    """每个交易日，其温度在过去 ROLL_N 个交易日中的分位（0-100），严格因果。"""
    out: Dict[str, float] = {}
    hist: List[float] = []
    for d in bench_dates:
        if d not in raw:
            continue
        v = raw[d]
        window = hist[-ROLL_N:] if len(hist) > ROLL_N else hist
        if len(window) < 60:
            out[d] = 50.0
        else:
            arr = np.array(window)
            out[d] = float((arr < v).mean() * 100.0)
        hist.append(v)
    return out


def main() -> None:
    cache = bt.build_universe()
    bench_dates, bench_close, rows, bars_by_sym, date_seq = bt.prepare_data(cache)
    print("样本 {0} 条 / 标的 {1} 只".format(len(rows), len(bars_by_sym)))

    raw_score = regime.load_prevailing(bench_dates)
    rel_rank = rolling_percentile_rank(bench_dates, raw_score)
    print("相对分位可用天数: {0}".format(len(rel_rank)))

    month_models: Dict[str, Tuple[Dict[str, List[Dict[str, Any]]], str, str]] = {}
    for label, cutoff, m_start, m_end, sim_end in monthly.MONTHS:
        model = monthly.train_until(rows, cutoff)
        if model is None:
            continue
        sig_rows = [r for r in rows if m_start <= r["date"] <= m_end]
        sigs = monthly.month_iter(sig_rows, model, bars_by_sym, cache)
        if sigs:
            month_models[label] = (sigs, m_start, sim_end)
    labels = list(month_models.keys())
    print("可回测 {0} 个月: {1}".format(len(labels), ", ".join(labels)))

    rules: List[Tuple[str, Dict[str, Any]]] = [
        ("A 无门控 +3%止盈-5%止损", dict(lo=-1.0, tp=0.03, sl=0.05, hold=5)),
        ("B 无门控 持满5日无止损", dict(lo=-1.0, tp=None, sl=None, hold=5)),
        ("C 相对分位>=20 +3%止盈-5%止损", dict(lo=20.0, tp=0.03, sl=0.05, hold=5)),
        ("D 相对分位>=20 持满5日无止损", dict(lo=20.0, tp=None, sl=None, hold=5)),
        ("E 相对分位>=30 持满5日无止损", dict(lo=30.0, tp=None, sl=None, hold=5)),
        ("F 相对分位>=40 持满5日无止损", dict(lo=40.0, tp=None, sl=None, hold=5)),
        ("G 相对分位>=30 +3%止盈-5%止损", dict(lo=30.0, tp=0.03, sl=0.05, hold=5)),
        ("H 相对分位>=30 +10%止盈-8%止损", dict(lo=30.0, tp=0.10, sl=0.08, hold=5)),
    ]

    results: List[Dict[str, Any]] = []
    for name, kw in rules:
        month_out = []
        for label in labels:
            sigs, m_start, sim_end = month_models[label]
            r = bt.run_variant(
                name, sigs, bars_by_sym, date_seq, bench_dates, bench_close,
                take_profit=kw["tp"], stop_loss=kw["sl"], max_hold=kw["hold"], swap_threshold=0.0,
                sim_start=m_start, sim_end=sim_end,
                regime_map=rel_rank, regime_lo=kw["lo"], regime_hi=101.0,
            )
            month_out.append((label, r))

        results.append(
            {
                "rule": name,
                "avg_ret": round(float(np.mean([r["total_ret"] for _, r in month_out])), 2),
                "avg_excess": round(float(np.mean([r["excess"] for _, r in month_out])), 2),
                "avg_mdd": round(float(np.mean([r["mdd"] for _, r in month_out])), 2),
                "worst": round(min(r["total_ret"] for _, r in month_out), 2),
                "pos": len([1 for _, r in month_out if r["excess"] > 0]),
                "n_months": len(month_out),
                "trades": sum(r["n_trades"] for _, r in month_out),
                "blocked": sum(r.get("gate_blocked", 0) for _, r in month_out),
                "months": [
                    {"m": lb, "ret": r["total_ret"], "exc": r["excess"], "mdd": r["mdd"], "t": r["n_trades"]}
                    for lb, r in month_out
                ],
            }
        )

    print("\n" + "=" * 118)
    print("{0:34s} {1:>9s} {2:>9s} {3:>9s} {4:>9s} {5:>8s} {6:>7s} {7:>7s}".format(
        "方案", "月均收益", "月均超额", "月均回撤", "最差单月", "正超额月", "交易数", "拦截日"))
    print("-" * 118)
    for r in sorted(results, key=lambda x: x["avg_excess"], reverse=True):
        print("{0:34s} {1:>8.2f}% {2:>8.2f}% {3:>8.2f}% {4:>8.2f}% {5:>5d}/{6:<2d} {7:>7d} {8:>7d}".format(
            r["rule"], r["avg_ret"], r["avg_excess"], r["avg_mdd"], r["worst"],
            r["pos"], r["n_months"], r["trades"], r["blocked"]))
    print("=" * 118)

    best = sorted(results, key=lambda x: x["avg_excess"], reverse=True)[0]
    print("\n最优「{0}」逐月：".format(best["rule"]))
    print("  {0:10s} {1:>9s} {2:>9s} {3:>9s} {4:>5s}".format("月份", "收益", "超额", "回撤", "笔数"))
    for m in best["months"]:
        print("  {0:10s} {1:>8.2f}% {2:>8.2f}% {3:>8.2f}% {4:>5d}".format(
            m["m"], m["ret"], m["exc"], m["mdd"], m["t"]))

    out = eng.DATA_DIR / "smallcap_regime_relative.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n已保存 {0}".format(out.name))


if __name__ == "__main__":
    main()
