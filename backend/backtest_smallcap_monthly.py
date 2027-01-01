#!/usr/bin/env python3
"""小市值异动策略 · 逐月滚动回测（稳健性检验）。

对 2026 年多个自然月分别做严格样本外回测：每个月只用该月之前的数据训练/校准，
避免用同一份统计结果反复调参造成的过拟合错觉。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fetch_smallcap_anomaly as eng  # noqa: E402
import backtest_smallcap_strategy as bt  # noqa: E402


def train_until(rows: List[Dict[str, Any]], cutoff: str):
    train = [r for r in rows if r["date"] <= cutoff]
    if len(train) < 5000:
        return None
    dates = sorted({r["date"] for r in train})
    cut = dates[int(len(dates) * 0.78)]
    core = [r for r in train if r["date"] < cut]
    cal = [r for r in train if r["date"] >= cut]
    yc = np.array([r["label"] for r in core], dtype=int)
    yv = np.array([r["label"] for r in cal], dtype=int)
    if len(np.unique(yc)) < 2 or len(np.unique(yv)) < 2:
        return None
    return eng.CalibratedGBDT().fit(eng.rows_to_matrix(core), yc, eng.rows_to_matrix(cal), yv)


def month_iter(rows, model, bars_by_sym, cache):
    """按月生成信号（不限制在 10 月）。"""
    name_map = {}
    univ = eng._load_universe_cache()
    for s in univ.get("stocks") or []:
        name_map[s["qq_sym"]] = s["name"]
    probs = model.predict_proba(eng.rows_to_matrix(rows))
    out: Dict[str, List[Dict[str, Any]]] = {}
    for i, r in enumerate(rows):
        bar = bars_by_sym.get(r["sym"], {}).get(r["date"])
        if not bar:
            continue
        amt = bar[5] * 100.0 * (bar[1] + bar[2]) / 2.0 / 1e8
        if amt < 0.5:
            continue
        out.setdefault(r["date"], []).append(
            {"sym": r["sym"], "prob": float(probs[i]), "name": name_map.get(r["sym"], r["sym"])}
        )
    for d in out:
        out[d].sort(key=lambda x: x["prob"], reverse=True)
    return out


MONTHS = [
    ("2025-08", "2025-07-18", "2025-08-01", "2025-08-29", "2025-09-12"),
    ("2025-09", "2025-08-20", "2025-09-01", "2025-09-30", "2025-10-17"),
    ("2025-10", "2025-09-19", "2025-10-01", "2025-10-31", "2025-11-14"),
    ("2025-11", "2025-10-20", "2025-11-01", "2025-11-28", "2025-12-12"),
    ("2025-12", "2025-11-20", "2025-12-01", "2025-12-31", "2026-01-16"),
    ("2026-01", "2025-12-19", "2026-01-01", "2026-01-30", "2026-02-13"),
    ("2026-02", "2026-01-20", "2026-02-01", "2026-02-27", "2026-03-13"),
    ("2026-03", "2026-02-20", "2026-03-01", "2026-03-31", "2026-04-15"),
    ("2026-04", "2026-03-20", "2026-04-01", "2026-04-30", "2026-05-15"),
    ("2026-05", "2026-04-20", "2026-05-01", "2026-05-31", "2026-06-15"),
    ("2026-06", "2026-05-20", "2026-06-01", "2026-06-30", "2026-07-15"),
    ("2026-07", "2026-06-19", "2026-07-01", "2026-07-31", "2026-08-14"),
    ("2026-08", "2026-07-20", "2026-08-01", "2026-08-31", "2026-09-14"),
    ("2026-09", "2026-08-20", "2026-09-01", "2026-09-30", "2026-10-15"),
    ("2026-10", "2026-09-23", "2026-10-01", "2026-10-31", "2026-11-12"),
]


def main() -> None:
    cache = bt.build_universe()
    bench_dates, bench_close, rows, bars_by_sym, date_seq = bt.prepare_data(cache)
    print("样本 {0} 条 / 标的 {1} 只".format(len(rows), len(bars_by_sym)))

    summary: List[Dict[str, Any]] = []
    for label, cutoff, m_start, m_end, sim_end in MONTHS:
        model = train_until(rows, cutoff)
        if model is None:
            print("{0} 训练样本不足，跳过".format(label))
            continue
        # 该月信号窗口：月初前一交易日 ~ 月末
        sig_rows = [r for r in rows if m_start <= r["date"] <= m_end]
        sigs = month_iter(sig_rows, model, bars_by_sym, cache)
        if not sigs:
            print("{0} 无信号".format(label))
            continue

        # 临时替换全局窗口
        r1 = bt.run_variant(
            "V1", sigs, bars_by_sym, date_seq, bench_dates, bench_close,
            take_profit=0.03, stop_loss=None, max_hold=5, swap_threshold=0.0,
            sim_start=m_start, sim_end=sim_end,
        )
        r2 = bt.run_variant(
            "V2", sigs, bars_by_sym, date_seq, bench_dates, bench_close,
            take_profit=0.03, stop_loss=None, max_hold=5, swap_threshold=0.02,
            sim_start=m_start, sim_end=sim_end,
        )

        summary.append(
            {
                "month": label,
                "bench": r1["bench_ret"],
                "v1_ret": r1["total_ret"],
                "v1_excess": r1["excess"],
                "v1_mdd": r1["mdd"],
                "v1_trades": r1["n_trades"],
                "v1_win": r1["win_rate"],
                "v2_ret": r2["total_ret"],
                "v2_excess": r2["excess"],
                "v2_mdd": r2["mdd"],
                "v2_trades": r2["n_trades"],
                "v2_win": r2["win_rate"],
            }
        )
        print(
            "{0} | 中证1000 {1:+6.2f}% | V1 {2:+6.2f}% (超额{3:+6.2f}%, {4}笔, 胜率{5:.0f}%) "
            "| V2 {6:+6.2f}% (超额{7:+6.2f}%, {8}笔, 胜率{9:.0f}%)".format(
                label, r1["bench_ret"], r1["total_ret"], r1["excess"], r1["n_trades"], r1["win_rate"],
                r2["total_ret"], r2["excess"], r2["n_trades"], r2["win_rate"]
            )
        )

    if summary:
        print("\n" + "=" * 96)
        print("月度平均：V1 超额 {0:+.2f}%（正超额月数 {1}/{2}）".format(
            float(np.mean([s["v1_excess"] for s in summary])),
            len([s for s in summary if s["v1_excess"] > 0]), len(summary)))
        print("月度平均：V2 超额 {0:+.2f}%（正超额月数 {1}/{2}）".format(
            float(np.mean([s["v2_excess"] for s in summary])),
            len([s for s in summary if s["v2_excess"] > 0]), len(summary)))
        print("=" * 96)

    path = eng.DATA_DIR / "smallcap_backtest_monthly.json"
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("已保存 {0}".format(path.name))


if __name__ == "__main__":
    main()
