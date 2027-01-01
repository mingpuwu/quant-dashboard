#!/usr/bin/env python3
"""2026 年 10 月：不同规则组合逐一对比，用于回答「按你的规则到底赚还是亏」。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import backtest_smallcap_strategy as bt  # noqa: E402
import backtest_smallcap_monthly as monthly  # noqa: E402
import smallcap_regime as regime  # noqa: E402
from backtest_regime_relative import rolling_percentile_rank  # noqa: E402


def main() -> None:
    cache = bt.build_universe()
    bench_dates, bench_close, rows, bars_by_sym, date_seq = bt.prepare_data(cache)
    raw = regime.load_prevailing(bench_dates)
    rel = rolling_percentile_rank(bench_dates, raw)

    model = monthly.train_until(rows, "2026-09-23")
    sig_rows = [r for r in rows if monthly.MONTHS[-1][2] <= r["date"] <= monthly.MONTHS[-1][3]]
    sigs = monthly.month_iter(sig_rows, model, bars_by_sym, cache)

    cases = [
        ("① 你的原始规则：+3%止盈 · 无止损 · 5日 · 满仓即换", dict(take_profit=0.03, stop_loss=None, max_hold=5, swap_threshold=0.0), False),
        ("② 原规则 + (-5%) 止损", dict(take_profit=0.03, stop_loss=0.05, max_hold=5, swap_threshold=0.0), False),
        ("③ 原规则 + (-8%) 止损", dict(take_profit=0.03, stop_loss=0.08, max_hold=5, swap_threshold=0.0), False),
        ("④ 去掉止盈：持满5日 · 不换股", dict(take_profit=None, stop_loss=None, max_hold=5, swap_threshold=9.9), False),
        ("⑤ 持满5日 + (-8%) 止损 · 不换股", dict(take_profit=None, stop_loss=0.08, max_hold=5, swap_threshold=9.9), False),
        ("⑥ 持满5日 + 相对分位≥30 风格门控", dict(take_profit=None, stop_loss=None, max_hold=5, swap_threshold=9.9), True),
        ("⑦ +10%止盈 + (-8%)止损 + 门控", dict(take_profit=0.10, stop_loss=0.08, max_hold=5, swap_threshold=9.9), True),
    ]

    print("\n【2026 年 10 月 · 初始资金 10 万】\n")
    for name, kw, use_gate in cases:
        extra = dict(regime_map=rel, regime_lo=30.0, regime_hi=101.0) if use_gate else {}
        r = bt.run_variant(
            name, sigs, bars_by_sym, date_seq, bench_dates, bench_close,
            sim_start="2026-10-01", sim_end="2026-11-12", **kw, **extra
        )
        print("{0}".format(name))
        print(
            "   期末 {0:>9,.0f} 元 | 收益 {1:>+7.2f}% | 超额 {2:>+7.2f}% | 回撤 {3:>+7.2f}% | "
            "{4:>2d} 笔 | 胜率 {5:>3.0f}% | 均盈 {6:>+.1f}% 均亏 {7:>+.1f}%".format(
                r["final_equity"], r["total_ret"], r["excess"], r["mdd"],
                r["n_trades"], r["win_rate"], r["avg_win"], r["avg_loss"]
            )
        )
        if r.get("gate_blocked"):
            print("   门控拦截 {0} 个交易日".format(r["gate_blocked"]))
        print()

    print("（中证1000 2026年10月：-8.42%）")


if __name__ == "__main__":
    main()
