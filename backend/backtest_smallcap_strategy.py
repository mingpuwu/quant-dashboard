#!/usr/bin/env python3
"""小市值异动策略 · 2026 年 10 月回测（多方案对比）。

用户规则（V1）：
1. 每交易日收盘后，对当日全部触发异动的 20–100 亿小盘股打分，取校准概率最高者。
2. 次日开盘买入（剔除次日一字板买不到的）；持仓上限 3 只，等权分配。
3. 单只卖出条件：盘中触及买入成本 +3% 止盈；或持有满 5 个交易日收盘卖出。
4. 若已满仓且当日信号概率高于持仓中概率最低者，次日开盘换股。

同时回测若干对照方案，用于判断哪些规则真正在起正/负作用。

成本：佣金 0.025%（最低 5 元）+ 卖出印花税 0.05% + 过户费 0.001%（双边）+ 滑点 0.05%（双边）。
A 股 T+1：当日买入当日不可卖出；跌停无法卖出、涨停无法买入均按不可成交处理。
模型严格时间隔离：仅用 2026-09-23 及以前样本训练，10 月信号全部为样本外预测。
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fetch_smallcap_anomaly as eng  # noqa: E402

SIGNAL_START = "2026-09-25"
SIGNAL_END = "2026-10-31"  # 只在 10 月内产生新信号
SIM_END = "2026-11-12"  # 允许 10 月最后建仓的仓位自然到期
TRAIN_CUTOFF = "2026-09-23"
EXTRA_UNIVERSE_TARGET = 0  # 已固定样本池；设为 0 不再扩充，保证回测可复现

INITIAL_CAPITAL = 100000.0
MAX_POSITIONS = 3
MIN_LOT = 100

COMMISSION_RATE = 0.00025
COMMISSION_MIN = 5.0
STAMP_TAX_RATE = 0.0005
TRANSFER_RATE = 0.00001
SLIPPAGE = 0.0005


def buy_cost(amount: float) -> float:
    return max(amount * COMMISSION_RATE, COMMISSION_MIN) + amount * TRANSFER_RATE


def sell_cost(amount: float) -> float:
    return max(amount * COMMISSION_RATE, COMMISSION_MIN) + amount * STAMP_TAX_RATE + amount * TRANSFER_RATE


# ============ 数据准备 ============


def build_universe() -> Dict[str, Any]:
    cache = eng.load_kline_cache()
    print("已有缓存标的: {0}".format(len(cache)))
    if len(cache) < EXTRA_UNIVERSE_TARGET:
        snaps = eng.fetch_ashare_snapshot()
        pool = [
            s
            for s in snaps
            if s.get("total_mcap_yi") and 20 <= s["total_mcap_yi"] <= 100
            and not eng._is_excluded_name(s["name"])
            and (s.get("amount_yi") or 0) >= 0.5
        ]
        pool.sort(key=lambda s: (s["total_mcap_yi"], s["code"]))
        step = max(1, len(pool) // EXTRA_UNIVERSE_TARGET)
        need = [s for s in pool[::step][:EXTRA_UNIVERSE_TARGET] if s["qq_sym"] not in cache]
        print("待补充抓取: {0} 只".format(len(need)))
        if need:
            cache = eng.update_kline_cache(cache, [s["qq_sym"] for s in need], "2026-12-15")
            eng.save_kline_cache(cache, "2026-12-15")
    return cache


def prepare_data(cache: Dict[str, Any]):
    bench_map, _ = eng.fetch_benchmark_bars()
    bench_dates = sorted(bench_map.keys())
    b_open = np.array([bench_map[d][0] for d in bench_dates], dtype=float)
    b_close = np.array([bench_map[d][1] for d in bench_dates], dtype=float)
    b_idx = {d: i for i, d in enumerate(bench_dates)}
    b_r1 = np.zeros(len(bench_dates))
    b_r1[1:] = b_close[1:] / b_close[:-1] - 1.0
    b_r3 = np.zeros(len(bench_dates))
    b_r3[3:] = b_close[3:] / b_close[:-3] - 1.0
    b_r5 = np.zeros(len(bench_dates))
    b_r5[5:] = b_close[5:] / b_close[:-5] - 1.0
    b_r20 = np.zeros(len(bench_dates))
    b_r20[20:] = b_close[20:] / b_close[:-20] - 1.0
    b_v20 = np.array([float(np.std(b_r1[i - 20 : i])) if i >= 20 else 0.0 for i in range(len(bench_dates))])

    rows: List[Dict[str, Any]] = []
    bars_by_sym: Dict[str, Dict[str, List[float]]] = {}
    date_seq: Dict[str, List[str]] = {}
    for sym, bars in cache.items():
        if len(bars) < eng.MIN_HISTORY_BARS:
            continue
        h, _ = eng.build_stock_feature_rows(
            sym, bars, bench_dates, b_open, b_close, b_idx, b_r1, b_r3, b_r5, b_r20, b_v20, False
        )
        if h:
            rows.extend(h)
            bars_by_sym[sym] = {b[0]: b for b in bars}
            date_seq[sym] = [b[0] for b in bars]
    eng.fill_cross_sectional_ranks(rows)
    return bench_dates, b_close, rows, bars_by_sym, date_seq


def train_model(rows: List[Dict[str, Any]]):
    train = [r for r in rows if r["date"] <= TRAIN_CUTOFF]
    dates = sorted({r["date"] for r in train})
    cut = dates[int(len(dates) * 0.78)]
    core = [r for r in train if r["date"] < cut]
    cal = [r for r in train if r["date"] >= cut]
    Xc, yc = eng.rows_to_matrix(core), np.array([r["label"] for r in core], dtype=int)
    Xv, yv = eng.rows_to_matrix(cal), np.array([r["label"] for r in cal], dtype=int)
    model = eng.CalibratedGBDT().fit(Xc, yc, Xv, yv)
    print("模型就绪：核心训练 {0} 条 / 校准 {1} 条".format(len(core), len(cal)))
    return model


def build_signals(rows, model, bars_by_sym, cache):
    name_map = {}
    univ = eng._load_universe_cache()
    for s in univ.get("stocks") or []:
        name_map[s["qq_sym"]] = s["name"]

    sig_rows = [r for r in rows if SIGNAL_START <= r["date"] <= SIGNAL_END]
    probs = model.predict_proba(eng.rows_to_matrix(sig_rows))
    out: Dict[str, List[Dict[str, Any]]] = {}
    for i, r in enumerate(sig_rows):
        bar = bars_by_sym.get(r["sym"], {}).get(r["date"])
        if not bar:
            continue
        amt_yi = bar[5] * 100.0 * (bar[1] + bar[2]) / 2.0 / 1e8
        if amt_yi < 0.5:
            continue
        out.setdefault(r["date"], []).append(
            {"sym": r["sym"], "prob": float(probs[i]), "name": name_map.get(r["sym"], r["sym"])}
        )
    for d in out:
        out[d].sort(key=lambda x: x["prob"], reverse=True)
    return out


# ============ 回测引擎 ============


def run_variant(
    label: str,
    signals: Dict[str, List[Dict[str, Any]]],
    bars_by_sym: Dict[str, Dict[str, List[float]]],
    date_seq: Dict[str, List[str]],
    bench_dates: List[str],
    bench_close: np.ndarray,
    take_profit: Optional[float],
    stop_loss: Optional[float],
    max_hold: int,
    swap_threshold: float,
    verbose: bool = False,
    sim_start: str = "2026-10-08",
    sim_end: Optional[str] = None,
    regime_map: Optional[Dict[str, float]] = None,
    regime_lo: float = -1.0,
    regime_hi: float = 101.0,
    bench_ret5_map: Optional[Dict[str, float]] = None,
    bench5_floor: float = -1.0,
    allow_swap_when_gated: bool = False,
) -> Dict[str, Any]:
    end_date = sim_end or SIM_END
    trade_dates = [d for d in bench_dates if sim_start <= d <= end_date]

    if bench_ret5_map is None:
        bmap: Dict[str, float] = {}
        for i, dd in enumerate(bench_dates):
            if i >= 5 and bench_close[i - 5] > 0:
                bmap[dd] = float(bench_close[i] / bench_close[i - 5] - 1.0)
        bench_ret5_map = bmap
    pos_of = {d: i for i, d in enumerate(trade_dates)}

    def bar_of(sym, d):
        return bars_by_sym.get(sym, {}).get(d)

    def prev_close(sym, d):
        seq = date_seq.get(sym) or []
        if d not in seq:
            return None
        k = seq.index(d)
        return bars_by_sym[sym][seq[k - 1]][2] if k > 0 else None

    def limit_down(sym, d):
        b = bar_of(sym, d)
        pc = prev_close(sym, d)
        if not b or not pc:
            return False
        return b[2] / pc - 1.0 <= -0.095 and abs(b[2] - b[4]) <= 1e-9

    def limit_up_open(sym, d):
        b = bar_of(sym, d)
        if not b:
            return True
        return abs(b[1] - b[3]) <= 1e-9 and abs(b[3] - b[4]) <= 1e-9

    cash = INITIAL_CAPITAL
    positions: List[Dict[str, Any]] = []
    pending_buy = None
    pending_sell = None
    trades: List[Dict[str, Any]] = []
    curve: List[Dict[str, Any]] = []
    gate_blocked = 0

    def close_pos(pos, d, px, reason):
        nonlocal cash
        gross = px * pos["shares"]
        fee = sell_cost(gross)
        cash += gross - fee
        trades.append(
            {
                "sym": pos["sym"],
                "name": pos["name"],
                "entry_date": pos["entry_date"],
                "exit_date": d,
                "entry_px": round(pos["entry_raw"], 3),
                "exit_px": round(px, 3),
                "shares": pos["shares"],
                "pnl": round(gross - fee - pos["cost"], 2),
                "ret": round((gross - fee) / pos["cost"] - 1.0, 4),
                "reason": reason,
                "days": pos_of[d] - pos["entry_idx"],
                "prob": round(pos["prob"] * 100, 1),
            }
        )
        positions.remove(pos)

    for d in trade_dates:
        i_today = pos_of[d]

        # 1) 开盘换股卖出
        if pending_sell:
            pos = next((p for p in positions if p["sym"] == pending_sell), None)
            if pos and bar_of(pos["sym"], d) and bar_of(pos["sym"], d)[5] > 0 and not limit_down(pos["sym"], d):
                close_pos(pos, d, bar_of(pos["sym"], d)[1] * (1 - SLIPPAGE), "换股")
            pending_sell = None

        # 2) 开盘买入
        if pending_buy and len(positions) < MAX_POSITIONS:
            sym = pending_buy["sym"]
            b = bar_of(sym, d)
            if b and b[5] > 0 and not limit_up_open(sym, d):
                px = b[1] * (1 + SLIPPAGE)
                mv = sum(p["shares"] * (bar_of(p["sym"], d) or [0, 0, p["entry_raw"]])[2] for p in positions)
                budget = min(cash, (cash + mv) / MAX_POSITIONS)
                shares = int(budget / (px * MIN_LOT)) * MIN_LOT
                if shares >= MIN_LOT and px * shares + buy_cost(px * shares) <= cash:
                    gross = px * shares
                    fee = buy_cost(gross)
                    cash -= gross + fee
                    positions.append(
                        {
                            "sym": sym,
                            "name": pending_buy["name"],
                            "shares": shares,
                            "entry_raw": px,
                            "cost": gross + fee,
                            "entry_date": d,
                            "entry_idx": i_today,
                            "prob": pending_buy["prob"],
                        }
                    )
        pending_buy = None

        # 3) 盘中：止损优先，其次止盈（T+1 当日买入不卖）
        for pos in list(positions):
            if pos["entry_idx"] >= i_today:
                continue
            b = bar_of(pos["sym"], d)
            if not b or b[5] <= 0 or limit_down(pos["sym"], d):
                continue
            if stop_loss is not None:
                sl_px = pos["entry_raw"] * (1 - stop_loss)
                if b[4] <= sl_px:
                    fill = min(sl_px, b[1]) if b[1] < sl_px else sl_px
                    close_pos(pos, d, fill * (1 - SLIPPAGE), "止损{0:.0%}".format(stop_loss))
                    continue
            if take_profit is not None:
                tp_px = pos["entry_raw"] * (1 + take_profit)
                if b[3] >= tp_px:
                    fill = max(tp_px, b[1])
                    close_pos(pos, d, fill * (1 - SLIPPAGE), "止盈{0:.0%}".format(take_profit))
                    continue

        # 4) 收盘：持有到期
        for pos in list(positions):
            if pos_of[d] - pos["entry_idx"] < max_hold:
                continue
            b = bar_of(pos["sym"], d)
            if not b or b[5] <= 0 or limit_down(pos["sym"], d):
                continue
            close_pos(pos, d, b[2] * (1 - SLIPPAGE), "持有{0}日到期".format(max_hold))

        # 5) 收盘：生成次日信号（含小盘风格门控）
        sigs = signals.get(d, [])
        gated = False
        if sigs and regime_map:
            sc = regime_map.get(d, 50.0)
            b5 = (bench_ret5_map or {}).get(d, 0.0)
            if not (regime_lo <= sc < regime_hi) or b5 < bench5_floor:
                gated = True
                gate_blocked += 1
        if gated:
            pending_buy = None
            pending_sell = None
        elif sigs:
            top = sigs[0]
            held = {p["sym"] for p in positions}
            if top["sym"] not in held:
                if len(positions) < MAX_POSITIONS:
                    pending_buy = top
                else:
                    weakest = min(positions, key=lambda p: p["prob"])
                    if top["prob"] - weakest["prob"] >= swap_threshold:
                        pending_sell = weakest["sym"]
                        pending_buy = top

        mv = sum(p["shares"] * ((bar_of(p["sym"], d) or [0, 0, p["entry_raw"]])[2]) for p in positions)
        curve.append(
            {"date": d, "equity": round(cash + mv, 2), "cash": round(cash, 2), "n": len(positions)}
        )

    # 统计
    final = curve[-1]["equity"] if curve else INITIAL_CAPITAL
    total = final / INITIAL_CAPITAL - 1.0
    b0 = bench_close[bench_dates.index(trade_dates[0])]
    b1 = bench_close[bench_dates.index(curve[-1]["date"])]
    bench_ret = b1 / b0 - 1.0

    peak = INITIAL_CAPITAL
    mdd = 0.0
    for pt in curve:
        peak = max(peak, pt["equity"])
        mdd = min(mdd, pt["equity"] / peak - 1.0)

    wins = [t for t in trades if t["pnl"] > 0]
    losses = [t for t in trades if t["pnl"] <= 0]
    win_days = sum(t["days"] for t in wins)
    loss_days = sum(t["days"] for t in losses)

    result = {
        "label": label,
        "final_equity": final,
        "total_ret": round(total * 100, 2),
        "bench_ret": round(bench_ret * 100, 2),
        "excess": round((total - bench_ret) * 100, 2),
        "mdd": round(mdd * 100, 2),
        "n_trades": len(trades),
        "win_rate": round(len(wins) / len(trades) * 100, 1) if trades else 0.0,
        "avg_win": round(float(np.mean([t["ret"] for t in wins])) * 100, 2) if wins else 0.0,
        "avg_loss": round(float(np.mean([t["ret"] for t in losses])) * 100, 2) if losses else 0.0,
        "avg_hold_win": round(win_days / len(wins), 1) if wins else 0.0,
        "avg_hold_loss": round(loss_days / len(losses), 1) if losses else 0.0,
        "tp": len([t for t in trades if t["reason"].startswith("止盈")]),
        "sl": len([t for t in trades if t["reason"].startswith("止损")]),
        "expire": len([t for t in trades if "到期" in t["reason"]]),
        "swap": len([t for t in trades if t["reason"] == "换股"]),
        "gate_blocked": gate_blocked,
        "trades": trades,
        "curve": curve,
    }
    if verbose:
        print("\n--- {0} ---".format(label))
        for t in trades:
            print(
                "  {0}→{1} {2:6s} {3:>5.2f}→{4:>5.2f} {5:+7.2f}% {6:+9.2f}元 {7} ({8}日)".format(
                    t["entry_date"][5:], t["exit_date"][5:], t["name"], t["entry_px"],
                    t["exit_px"], t["ret"] * 100, t["pnl"], t["reason"], t["days"]
                )
            )
    return result


def main() -> None:
    cache = build_universe()
    bench_dates, bench_close, rows, bars_by_sym, date_seq = prepare_data(cache)
    print("样本总数: {0}（可用标的 {1}）".format(len(rows), len(bars_by_sym)))
    model = train_model(rows)
    signals = build_signals(rows, model, bars_by_sym, cache)
    sig_days = sorted(signals)
    print("信号日 {0} 个（{1} ~ {2}）".format(len(sig_days), sig_days[0], sig_days[-1]))
    avg_anom = np.mean([len(v) for v in signals.values()])
    print("日均异动候选: {0:.1f} 只".format(avg_anom))

    variants = [
        ("V1 用户原始规则（+3%止盈/5日/满仓即换）", dict(take_profit=0.03, stop_loss=None, max_hold=5, swap_threshold=0.0)),
        ("V2 换股需概率高≥2pct（降无谓换手）", dict(take_profit=0.03, stop_loss=None, max_hold=5, swap_threshold=0.02)),
        ("V3 V2 + -5% 止损", dict(take_profit=0.03, stop_loss=0.05, max_hold=5, swap_threshold=0.02)),
        ("V4 V2 + -3% 止损", dict(take_profit=0.03, stop_loss=0.03, max_hold=5, swap_threshold=0.02)),
        ("V5 纯持有5日（不止盈不止损不换股）", dict(take_profit=None, stop_loss=None, max_hold=5, swap_threshold=9.9)),
        ("V6 +3%止盈 + 永不换股（满仓即停）", dict(take_profit=0.03, stop_loss=None, max_hold=5, swap_threshold=9.9)),
    ]

    results = []
    for label, kw in variants:
        r = run_variant(label, signals, bars_by_sym, date_seq, bench_dates, bench_close, verbose=False, **kw)
        results.append(r)

    print("\n" + "=" * 112)
    print("{0:44s} {1:>9s} {2:>9s} {3:>9s} {4:>7s} {5:>7s} {6:>7s} {7:>6s}".format(
        "方案", "期末权益", "总收益", "超额", "回撤", "胜率", "笔数", "盈/亏"))
    print("-" * 112)
    for r in results:
        print("{0:44s} {1:>9,.0f} {2:>8.2f}% {3:>8.2f}% {4:>6.2f}% {5:>6.1f}% {6:>7d} {7:>3d}/{8:<3d}".format(
            r["label"], r["final_equity"], r["total_ret"], r["excess"], r["mdd"],
            r["win_rate"], r["n_trades"], len([t for t in r["trades"] if t["pnl"] > 0]),
            len([t for t in r["trades"] if t["pnl"] <= 0])))
    print("=" * 112)
    print("中证1000 同期: {0:+.2f}%".format(results[0]["bench_ret"]))

    print("\n盈亏结构明细：")
    print("{0:44s} {1:>8s} {2:>8s} {3:>7s} {4:>7s} {5:>6s} {6:>6s} {7:>6s}".format(
        "方案", "均盈利", "均亏损", "盈持天", "亏持天", "止盈", "止损", "到期"))
    print("-" * 112)
    for r in results:
        print("{0:44s} {1:>7.2f}% {2:>7.2f}% {3:>7.1f} {4:>7.1f} {5:>6d} {6:>6d} {7:>6d}".format(
            r["label"], r["avg_win"], r["avg_loss"], r["avg_hold_win"], r["avg_hold_loss"],
            r["tp"], r["sl"], r["expire"]))

    print("\n【V1 用户原始规则 ● 逐笔交易】")
    run_variant("V1", signals, bars_by_sym, date_seq, bench_dates, bench_close,
                take_profit=0.03, stop_loss=None, max_hold=5, swap_threshold=0.0, verbose=True)

    out = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "signal_window": [SIGNAL_START, SIGNAL_END],
        "sim_window": ["2026-10-08", SIM_END],
        "initial_capital": INITIAL_CAPITAL,
        "universe": len(bars_by_sym),
        "daily_anomaly_avg": round(avg_anom, 1),
        "bench_ret": results[0]["bench_ret"],
        "results": results,
    }
    path = eng.DATA_DIR / "smallcap_backtest_202610.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n已保存 {0}".format(path.name))


if __name__ == "__main__":
    main()
