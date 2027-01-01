#!/usr/bin/env python3
"""小盘风格门控 · 参数网格检验。

思路：策略失效的月份（9/10 月）都是小盘情绪持续退潮期。用看板「情绪温度计」的
同一套公式逐日复算小盘温度，作为是否允许开新仓的开关，然后在 2026 年多个月度窗口
上做统一检验，看哪一组门控规则能同时提高收益并降低回撤。

门控维度：
1. 温度下限 score_lo：低于该值视为退潮，禁止开新仓。
2. 温度上限 score_hi：高于该值视为过热，禁止追高。
3. 中证1000 近 5 日涨跌下限 bench5_floor：指数短期急跌时禁止开新仓。

每个月度窗口都只用该月之前的数据训练，样本外逐月滚动，避免用后视镜挑参数。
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


def main() -> None:
    cache = bt.build_universe()
    bench_dates, bench_close, rows, bars_by_sym, date_seq = bt.prepare_data(cache)
    print("样本 {0} 条 / 标的 {1} 只".format(len(rows), len(bars_by_sym)))

    regime_map = regime.load_prevailing(bench_dates)
    print("小盘温度可用天数: {0}".format(len(regime_map)))

    bench_ret5: Dict[str, float] = {}
    for i, d in enumerate(bench_dates):
        if i >= 5 and bench_close[i - 5] > 0:
            bench_ret5[d] = float(bench_close[i] / bench_close[i - 5] - 1.0)

    rules: List[Tuple[str, Dict[str, Any]]] = [
        ("无门控 +3%止盈 -5%止损", dict(lo=-1.0, hi=101.0, tp=0.03, sl=0.05, hold=5)),
        ("门控40 +3%止盈 -5%止损", dict(lo=40.0, hi=101.0, tp=0.03, sl=0.05, hold=5)),
        ("门控48 +3%止盈 -5%止损", dict(lo=48.0, hi=101.0, tp=0.03, sl=0.05, hold=5)),
        ("门控48 持满5日(无止损)", dict(lo=48.0, hi=101.0, tp=None, sl=None, hold=5)),
        ("门控48 持满5日 -5%止损", dict(lo=48.0, hi=101.0, tp=None, sl=0.05, hold=5)),
        ("门控48 持满5日 -8%止损", dict(lo=48.0, hi=101.0, tp=None, sl=0.08, hold=5)),
        ("门控48 持满10日 -8%止损", dict(lo=48.0, hi=101.0, tp=None, sl=0.08, hold=10)),
        ("门控48 +8%止盈 -5%止损", dict(lo=48.0, hi=101.0, tp=0.08, sl=0.05, hold=5)),
        ("门控48 +10%止盈 -8%止损", dict(lo=48.0, hi=101.0, tp=0.10, sl=0.08, hold=5)),
        ("门控35 +10%止盈 -8%止损", dict(lo=35.0, hi=101.0, tp=0.10, sl=0.08, hold=5)),
    ]

    month_models: Dict[str, Tuple[Dict[str, List[Dict[str, Any]]], str, str]] = {}
    for label, cutoff, m_start, m_end, sim_end in monthly.MONTHS:
        model = monthly.train_until(rows, cutoff)
        if model is None:
            continue
        sig_rows = [r for r in rows if m_start <= r["date"] <= m_end]
        sigs = monthly.month_iter(sig_rows, model, bars_by_sym, cache)
        if sigs:
            month_models[label] = (sigs, m_start, sim_end)

    print("可回测月份: {0}".format(", ".join(month_models.keys())))

    all_results: List[Dict[str, Any]] = []
    for rule_name, kw in rules:
        month_rows = []
        labels = list(month_models.keys())
        for label in labels:
            sigs, m_start, sim_end = month_models[label]
            r = bt.run_variant(
                rule_name, sigs, bars_by_sym, date_seq, bench_dates, bench_close,
                take_profit=kw["tp"], stop_loss=kw["sl"], max_hold=kw["hold"], swap_threshold=0.0,
                sim_start=m_start, sim_end=sim_end,
                regime_map=regime_map, regime_lo=kw["lo"], regime_hi=kw["hi"],
                bench_ret5_map=bench_ret5, bench5_floor=-1.0,
            )
            month_rows.append(r)

        avg_ret = float(np.mean([x["total_ret"] for x in month_rows]))
        avg_exc = float(np.mean([x["excess"] for x in month_rows]))
        avg_mdd = float(np.mean([x["mdd"] for x in month_rows]))
        worst = min(x["total_ret"] for x in month_rows)
        pos_months = len([x for x in month_rows if x["excess"] > 0])

        all_results.append(
            {
                "rule": rule_name,
                "avg_ret": round(avg_ret, 2),
                "avg_excess": round(avg_exc, 2),
                "avg_mdd": round(avg_mdd, 2),
                "worst_month": round(worst, 2),
                "pos_months": pos_months,
                "total_months": len(month_rows),
                "trades": sum(x["n_trades"] for x in month_rows),
                "blocked_days": sum(x.get("gate_blocked", 0) for x in month_rows),
                "months": [
                    {"m": lb, "ret": x["total_ret"], "exc": x["excess"], "mdd": x["mdd"]}
                    for lb, x in zip(labels, month_rows)
                ],
            }
        )

    print("\n" + "=" * 120)
    print("{0:30s} {1:>9s} {2:>9s} {3:>9s} {4:>9s} {5:>8s} {6:>7s} {7:>7s}".format(
        "门控 × 出场规则", "月均收益", "月均超额", "月均回撤", "最差单月", "正超额月", "交易数", "拦截日"))
    print("-" * 120)
    for r in sorted(all_results, key=lambda x: x["avg_excess"], reverse=True):
        print("{0:30s} {1:>8.2f}% {2:>8.2f}% {3:>8.2f}% {4:>8.2f}% {5:>5d}/{6:<2d} {7:>7d} {8:>7d}".format(
            r["rule"], r["avg_ret"], r["avg_excess"], r["avg_mdd"], r["worst_month"],
            r["pos_months"], r["total_months"], r["trades"], r["blocked_days"]))
    print("=" * 120)

    best = sorted(all_results, key=lambda x: (x["avg_excess"], x["avg_mdd"]), reverse=True)[0]
    print("\n最优规则「{0}」逐月明细：".format(best["rule"]))
    for m in best["months"]:
        print("  {0}  收益 {1:+7.2f}%  超额 {2:+7.2f}%  回撤 {3:+7.2f}%".format(
            m["m"], m["ret"], m["exc"], m["mdd"]))

    base = next((x for x in all_results if x["rule"].startswith("无门控")), None)
    if base:
        print("\n基准 vs 最优：月均超额 {0:+.2f}% → {1:+.2f}%，月均回撤 {2:+.2f}% → {3:+.2f}%，最差单月 {4:+.2f}% → {5:+.2f}%".format(
            base["avg_excess"], best["avg_excess"], base["avg_mdd"], best["avg_mdd"],
            base["worst_month"], best["worst_month"]))

    out = eng.DATA_DIR / "smallcap_regime_grid.json"
    out.write_text(json.dumps(all_results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n已保存 {0}".format(out.name))


if __name__ == "__main__":
    main()
