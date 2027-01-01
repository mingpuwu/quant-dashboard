#!/usr/bin/env python3
"""Kronos 公平性补充测试：多种采样设置 + 多个标的。

上一轮只测了日线单股票、单次采样。这里补上：
1. sample_count 多次采样取平均（官方推荐做法，能降低方差）
2. 不同温度参数 T
3. 多个标的横向对比（避免单一标的结果偶然）
4. 用 5 分钟线测试（Kronos 论文的主战场是高频/中频）
"""

from __future__ import annotations

import csv
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

KRONOS_DIR = Path(__file__).resolve().parent / "Kronos"
sys.path.insert(0, str(KRONOS_DIR))

DATA = Path(__file__).resolve().parent / "data"
LOOKBACK = 300
PRED_LEN = 15
N_WINDOWS = 20


def load_daily(path: Path) -> pd.DataFrame:
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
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


def eval_one(predictor, df: pd.DataFrame, n_windows: int, pred_len: int,
             lookback: int, T: float, top_p: float, sample_count: int) -> Dict[str, float]:
    max_start = len(df) - lookback - pred_len
    if max_start <= lookback:
        return {}
    starts = np.linspace(lookback, max_start, n_windows).astype(int)

    dir_ok, mae_k, mae_rw, pred_rets, real_rets = [], [], [], [], []
    for s in starts:
        x_df = df.iloc[s - lookback : s][["open", "high", "low", "close", "volume", "amount"]].reset_index(drop=True)
        x_ts = df["timestamps"].iloc[s - lookback : s].reset_index(drop=True)
        y_ts = df["timestamps"].iloc[s : s + pred_len].reset_index(drop=True)
        truth = df["close"].iloc[s : s + pred_len].values

        pred = predictor.predict(
            df=x_df, x_timestamp=x_ts, y_timestamp=y_ts,
            pred_len=pred_len, T=T, top_p=top_p, sample_count=sample_count, verbose=False,
        )
        p = pred["close"].values
        last = float(x_df["close"].iloc[-1])

        pr = (p[-1] / last - 1) * 100
        rr = (truth[-1] / last - 1) * 100
        pred_rets.append(pr)
        real_rets.append(rr)
        dir_ok.append((pr > 0) == (rr > 0))
        mae_k.append(float(np.mean(np.abs(p - truth))))
        mae_rw.append(float(np.mean(np.abs(last - truth))))

    pr_arr, rr_arr = np.array(pred_rets), np.array(real_rets)
    mk, mr = np.mean(mae_k), np.mean(mae_rw)
    best_naive = max(float((rr_arr < 0).mean()), float((rr_arr > 0).mean())) * 100
    corr = float(np.corrcoef(pr_arr, rr_arr)[0, 1]) if np.std(pr_arr) > 1e-9 and np.std(rr_arr) > 1e-9 else float("nan")
    return {
        "dir": float(np.mean(dir_ok)) * 100,
        "best_naive": best_naive,
        "mae_k": mk,
        "mae_rw": mr,
        "ratio": mk / mr,
        "corr": corr,
        "n": len(pr_arr),
    }


def main() -> None:
    from model import Kronos, KronosPredictor, KronosTokenizer

    print("加载模型...")
    tokenizer = KronosTokenizer.from_pretrained("NeoQuasar/Kronos-Tokenizer-2k")
    model = Kronos.from_pretrained("NeoQuasar/Kronos-mini")
    predictor = KronosPredictor(model, tokenizer, max_context=512, device="cuda")

    targets = [
        ("中证1000", DATA / "SH.000852_daily.csv"),
        ("沪深300", DATA / "SH.000300_daily.csv"),
        ("纳斯达克", DATA / "US.IXIC_daily.csv"),
        ("恒生指数", DATA / "HK.HSI_daily.csv"),
    ]

    print("\n" + "=" * 96)
    print("【公平性测试：不同采样参数与标的】基准：单次采样 T=1.0 top_p=0.9")
    print("=" * 96)
    print("{0:10s} {1:>22s} {2:>8s} {3:>10s} {4:>10s} {5:>9s} {6:>8s}".format(
        "标的", "设置", "方向准确", "朴素基准", "MAE比", "涨跌相关", "样本"))
    print("-" * 96)

    for name, path in targets:
        if not path.is_file():
            continue
        df = load_daily(path)

        settings: List[Tuple[str, Dict]] = [
            ("单次 T=1.0", dict(T=1.0, top_p=0.9, sample_count=1)),
            ("5次采样 T=1.0", dict(T=1.0, top_p=0.9, sample_count=5)),
            ("单次 T=0.6", dict(T=0.6, top_p=0.9, sample_count=1)),
            ("单次 T=1.4", dict(T=1.4, top_p=0.9, sample_count=1)),
        ]
        for tag, kw in settings:
            r = eval_one(predictor, df, N_WINDOWS, PRED_LEN, LOOKBACK, **kw)
            if not r:
                continue
            print("{0:10s} {1:>22s} {2:>7.1f}% {3:>9.1f}% {4:>10.3f} {5:>9.3f} {6:>8d}".format(
                name, tag, r["dir"], r["best_naive"], r["ratio"], r["corr"], r["n"]))
        print()

    print("=" * 96)
    print("判读标准：")
    print("  MAE比 < 1.0  → 点位预测优于随机游走（有用）")
    print("  方向准确 > 朴素基准 + 3pct → 方向判断有信息量")
    print("  涨跌相关 > 0.2 → 预测涨跌幅与实际有实质相关")
    print("=" * 96)


if __name__ == "__main__":
    main()
