#!/usr/bin/env python3
"""Kronos 最小可用性验证：下载模型并对 A 股真实 K 线做一次预测。

用最小的 Kronos-mini（4.1M 参数）验证整条链路，再用 Kronos-small（24.7M）对比。
数据直接用看板已有的中证1000 日线，避免依赖仓库里缺失的示例 CSV。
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


def load_ohlcv(csv_path: Path, n: int = 600) -> pd.DataFrame:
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
    # 成交额用 收盘价×成交量 近似（Kronos 可选字段）
    df["amount"] = df["close"] * df["volume"]
    return df.tail(n).reset_index(drop=True)


def main() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from model import Kronos, KronosPredictor, KronosTokenizer

    csv_path = DATA / "SH.000852_daily.csv"
    if not csv_path.is_file():
        raise SystemExit("缺少 {0}".format(csv_path))

    df = load_ohlcv(csv_path, n=600)
    print("数据: {0} 行（{1} ~ {2}）".format(
        len(df), df["timestamps"].iloc[0].date(), df["timestamps"].iloc[-1].date()))

    lookback = 400
    pred_len = 30
    x_df = df.loc[: lookback - 1, ["open", "high", "low", "close", "volume", "amount"]]
    x_ts = df.loc[: lookback - 1, "timestamps"]
    y_ts = df.loc[lookback : lookback + pred_len - 1, "timestamps"]
    truth = df.loc[lookback : lookback + pred_len - 1, ["open", "high", "low", "close", "volume"]].reset_index(drop=True)

    print("回看 {0} 根，预测未来 {1} 根".format(lookback, pred_len))

    results = {}
    for tag, tok_name, mdl_name in [
        ("mini", "NeoQuasar/Kronos-Tokenizer-2k", "NeoQuasar/Kronos-mini"),
        ("small", "NeoQuasar/Kronos-Tokenizer-base", "NeoQuasar/Kronos-small"),
    ]:
        print("\n=== {0} ===".format(tag))
        t0 = time.time()
        try:
            tokenizer = KronosTokenizer.from_pretrained(tok_name)
            model = Kronos.from_pretrained(mdl_name)
            n_params = sum(p.numel() for p in model.parameters())
            print("  模型加载完成 {0:.1f}s，参数量 {1:,.0f}".format(time.time() - t0, n_params))
        except Exception as exc:
            print("  加载失败: {0}".format(exc))
            continue

        predictor = KronosPredictor(model, tokenizer, max_context=512, device="cuda")
        t1 = time.time()
        pred = predictor.predict(
            df=x_df,
            x_timestamp=x_ts,
            y_timestamp=y_ts,
            pred_len=pred_len,
            T=1.0,
            top_p=0.9,
            sample_count=1,
            verbose=False,
        )
        elapsed = time.time() - t1
        print("  预测完成 {0:.1f}s".format(elapsed))

        p = pred["close"].values
        t = truth["close"].values
        last = float(x_df["close"].iloc[-1])
        mae = float(np.mean(np.abs(p - t)))
        mape = float(np.mean(np.abs((p - t) / t)) * 100)
        # 方向准确率：预测涨跌方向 vs 实际
        pred_dir = np.sign(np.diff(np.concatenate([[last], p])))
        real_dir = np.sign(np.diff(np.concatenate([[last], t])))
        hit = float(np.mean(pred_dir == real_dir) * 100)

        print("  最后实际价 {0:.2f}".format(last))
        print("  预测末价 {0:.2f}（实际 {1:.2f}）".format(p[-1], t[-1]))
        print("  MAE {0:.2f}  MAPE {1:.2f}%  方向准确率 {2:.1f}%".format(mae, mape, hit))

        results[tag] = {
            "pred": p,
            "truth": t,
            "last": last,
            "mae": mae,
            "mape": mape,
            "hit": hit,
            "sec": elapsed,
            "params": n_params,
        }

        # 绘图
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True,
                                       gridspec_kw={"height_ratios": [3, 1]})
        hist_tail = x_df["close"].values[-60:]
        ax1.plot(range(-59, 1), hist_tail, color="#2f7f78", lw=1.4, label="历史收盘")
        ax1.plot(range(1, pred_len + 1), t, color="#263740", lw=1.4, label="实际")
        ax1.plot(range(1, pred_len + 1), p, color="#c75c68", lw=1.4, ls="--", label="Kronos 预测")
        ax1.set_title("Kronos-{0} 预测中证1000 后 {1} 日收盘（方向准确率 {2:.1f}%）".format(tag, pred_len, hit))
        ax1.legend(loc="best", fontsize=9)
        ax1.grid(alpha=0.25)

        vol_truth = truth["volume"].values
        vol_pred = pred["volume"].values
        ax2.bar(range(1, pred_len + 1), vol_truth, width=0.4, color="#8ba1ac", label="实际成交量")
        ax2.bar([i + 0.4 for i in range(1, pred_len + 1)], vol_pred, width=0.4, color="#e0a3a9", label="预测成交量")
        ax2.legend(fontsize=8)
        ax2.grid(alpha=0.25)
        plt.tight_layout()
        out_png = DATA / "kronos_test_{0}.png".format(tag)
        plt.savefig(out_png, dpi=110)
        plt.close()
        print("  图表: {0}".format(out_png))

        del model, tokenizer, predictor
        try:
            import torch
            torch.cuda.empty_cache()
        except Exception:
            pass

    print("\n" + "=" * 70)
    print("{0:8s} {1:>10s} {2:>10s} {3:>10s} {4:>9s}".format("模型", "MAE", "MAPE", "方向准确率", "耗时"))
    for tag, r in results.items():
        print("{0:8s} {1:>10.2f} {2:>9.2f}% {3:>9.1f}% {4:>8.1f}s".format(
            tag, r["mae"], r["mape"], r["hit"], r["sec"]))
    print("=" * 70)


if __name__ == "__main__":
    main()
