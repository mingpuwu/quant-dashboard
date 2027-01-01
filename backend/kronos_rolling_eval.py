#!/usr/bin/env python3
"""Kronos 滚动窗口统计检验：回答「它到底有没有预测能力」。

单次预测没有统计意义。这里在多个历史时点上反复做「用过去 400 根预测未来 N 根」，
统计方向准确率、与「朴素预测（明天等于今天）」的对比，以及 MAE 是否优于随机游走。

关键对照基准：
- 随机游走：预测未来价格 = 最后一根收盘价（金融市场最难打败的基准）
- 如果 Kronos 的 MAE 不能显著低于随机游走，说明它没有提供有效信息。
"""

from __future__ import annotations

import csv
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

KRONOS_DIR = Path(__file__).resolve().parent / "Kronos"
sys.path.insert(0, str(KRONOS_DIR))

DATA = Path(__file__).resolve().parent / "data"
LOOKBACK = 400
PRED_LEN = 30
N_WINDOWS = 12


def load_ohlcv(csv_path: Path) -> pd.DataFrame:
    rows = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            d = (r.get("time") or "")[:10]
            if not d:
                continue
            try:
                rows.append(
                    {
                        "timestamps": pd.Timestamp(d),
                        "open": float(r["open"]),
                        "high": float(r["high"]),
                        "low": float(r["low"]),
                        "close": float(r["close"]),
                        "volume": float(r.get("volume") or 0),
                    }
                )
            except (KeyError, ValueError):
                continue
    df = pd.DataFrame(rows).sort_values("timestamps").reset_index(drop=True)
    df["amount"] = df["close"] * df["volume"]
    return df


def main() -> None:
    from model import Kronos, KronosPredictor, KronosTokenizer

    df = load_ohlcv(DATA / "SH.000852_daily.csv")
    print("数据 {0} 行（{1} ~ {2}）".format(
        len(df), df["timestamps"].iloc[0].date(), df["timestamps"].iloc[-1].date()))

    print("\n加载模型...")
    t0 = time.time()
    tokenizer = KronosTokenizer.from_pretrained("NeoQuasar/Kronos-Tokenizer-2k")
    model = Kronos.from_pretrained("NeoQuasar/Kronos-mini")
    predictor = KronosPredictor(model, tokenizer, max_context=512, device="cuda")
    print("  完成 {0:.1f}s".format(time.time() - t0))

    total_len = len(df)
    # 均匀取 N_WINDOWS 个测试点，保证每个窗口都有完整的未来 30 根
    max_start = total_len - LOOKBACK - PRED_LEN
    if max_start <= LOOKBACK:
        raise SystemExit("数据不足以做滚动检验")
    starts = np.linspace(LOOKBACK, max_start, N_WINDOWS).astype(int)

    records = []
    print("\n滚动检验 {0} 个窗口（回看 {1} 根，预测 {2} 根）\n".format(N_WINDOWS, LOOKBACK, PRED_LEN))
    print("{0:12s} {1:>9s} {2:>9s} {3:>9s} {4:>9s} {5:>9s}".format(
        "预测起点", "实际末涨跌", "预测末涨跌", "方向", "KronosMAE", "游走MAE"))
    print("-" * 72)

    for s in starts:
        x_df = df.iloc[s - LOOKBACK : s][["open", "high", "low", "close", "volume", "amount"]].reset_index(drop=True)
        x_ts = df["timestamps"].iloc[s - LOOKBACK : s].reset_index(drop=True)
        y_ts = df["timestamps"].iloc[s : s + PRED_LEN].reset_index(drop=True)
        truth = df["close"].iloc[s : s + PRED_LEN].values

        pred = predictor.predict(
            df=x_df, x_timestamp=x_ts, y_timestamp=y_ts,
            pred_len=PRED_LEN, T=1.0, top_p=0.9, sample_count=1, verbose=False,
        )
        p = pred["close"].values
        last = float(x_df["close"].iloc[-1])

        real_ret = (truth[-1] / last - 1) * 100
        pred_ret = (p[-1] / last - 1) * 100
        direction_ok = (real_ret > 0) == (pred_ret > 0)

        mae_k = float(np.mean(np.abs(p - truth)))
        mae_rw = float(np.mean(np.abs(last - truth)))

        records.append(
            {
                "start": df["timestamps"].iloc[s - 1].date().isoformat(),
                "real_ret": real_ret,
                "pred_ret": pred_ret,
                "dir_ok": direction_ok,
                "mae_kronos": mae_k,
                "mae_rw": mae_rw,
                "last": last,
            }
        )
        print("{0:12s} {1:>8.2f}% {2:>8.2f}% {3:>9s} {4:>9.2f} {5:>9.2f}".format(
            records[-1]["start"], real_ret, pred_ret,
            "✓" if direction_ok else "✗", mae_k, mae_rw))

    # 汇总
    print("\n" + "=" * 72)
    dir_hits = sum(1 for r in records if r["dir_ok"])
    mae_k = np.mean([r["mae_kronos"] for r in records])
    mae_rw = np.mean([r["mae_rw"] for r in records])
    print("方向准确率: {0}/{1} = {2:.1f}%".format(dir_hits, len(records), dir_hits / len(records) * 100))
    print("平均 MAE  Kronos {0:.2f}  vs  随机游走 {1:.2f}".format(mae_k, mae_rw))
    if mae_k < mae_rw:
        print("  → Kronos 点位误差优于随机游走 {0:.1f}%".format((1 - mae_k / mae_rw) * 100))
    else:
        print("  → Kronos 点位误差【劣于】随机游走 {0:.1f}%".format((mae_k / mae_rw - 1) * 100))

    # 涨跌幅度相关性
    real_rets = np.array([r["real_ret"] for r in records])
    pred_rets = np.array([r["pred_ret"] for r in records])
    if np.std(real_rets) > 1e-9 and np.std(pred_rets) > 1e-9:
        corr = float(np.corrcoef(real_rets, pred_rets)[0, 1])
        print("预测涨跌幅与实际涨跌幅的相关系数: {0:+.3f}".format(corr))
    print("实际涨跌幅：均值 {0:+.2f}%  范围 [{1:+.2f}%, {2:+.2f}%]".format(
        real_rets.mean(), real_rets.min(), real_rets.max()))
    print("预测涨跌幅：均值 {0:+.2f}%  范围 [{1:+.2f}%, {2:+.2f}%]".format(
        pred_rets.mean(), pred_rets.min(), pred_rets.max()))
    print("=" * 72)
    print("\n注：方向准确率 50% 等价于抛硬币；MAE 优于随机游走才说明有预测价值。")


if __name__ == "__main__":
    main()
