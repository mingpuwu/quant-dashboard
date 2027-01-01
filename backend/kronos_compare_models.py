#!/usr/bin/env python3
"""三模型横向对比：Kronos-mini / small / base 在同一数据上的表现与资源占用。

权重已本地化，完全离线运行。
"""

from __future__ import annotations

import csv
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

sys.path.insert(0, str(Path(__file__).resolve().parent))

from kronos_helper import load_kronos, predict_df  # noqa: E402

DATA = Path(__file__).resolve().parent / "data"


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
    return pd.DataFrame(rows).sort_values("timestamps").reset_index(drop=True)


def gpu_mem() -> str:
    try:
        import torch

        if torch.cuda.is_available():
            return "{0:.0f} MB".format(torch.cuda.memory_allocated() / 1024 / 1024)
    except Exception:
        pass
    return "—"


def main() -> None:
    import torch

    df = load_daily(DATA / "SH.000852_daily.csv")
    print("数据: 中证1000 {0} 行（{1} ~ {2}）\n".format(
        len(df), df["timestamps"].iloc[0].date(), df["timestamps"].iloc[-1].date()))

    # 用倒数第 31 根为界，留 30 根做真值对照
    pred_len = 30
    split = len(df) - pred_len
    hist = df.iloc[:split].copy()
    truth = df["close"].iloc[split : split + pred_len].values
    last = float(hist["close"].iloc[-1])

    print("回看 {0} 根，预测未来 {1} 根，最后实际收盘 {2:.2f}\n".format(len(hist), pred_len, last))
    print("{0:8s} {1:>10s} {2:>10s} {3:>10s} {4:>10s} {5:>9s} {6:>10s}".format(
        "模型", "预测末价", "实际末价", "MAE", "MAPE", "耗时", "显存"))
    print("-" * 82)

    results = {}
    for size in ("mini", "small", "base"):
        t0 = time.time()
        try:
            predictor, max_ctx = load_kronos(size, device="cuda")
            lb = min(len(hist), max_ctx)
            t1 = time.time()
            pred = predict_df(predictor, hist, pred_len=pred_len, lookback=lb,
                              T=1.0, top_p=0.9, sample_count=1)
            elapsed = time.time() - t1
            p = pred["close"].values

            mae = float(np.mean(np.abs(p - truth)))
            mape = float(np.mean(np.abs((p - truth) / truth)) * 100)
            results[size] = {"pred": p, "mae": mae, "mape": mape, "sec": elapsed}

            print("{0:8s} {1:>10.2f} {2:>10.2f} {3:>10.2f} {4:>9.2f}% {5:>8.1f}s {6:>10s}".format(
                size, p[-1], truth[-1], mae, mape, elapsed, gpu_mem()))

            del predictor
            torch.cuda.empty_cache()
        except Exception as exc:
            print("{0:8s} 失败: {1}".format(size, str(exc)[:60]))

    if results:
        print("\n=== 预测路径对比（每 10 日采样）===")
        print("{0:6s} {1}".format("", "  ".join("{0:>8s}".format("第{0}日".format(i)) for i in (5, 10, 15, 20, 25, 30))))
        print("{0:6s} {1}".format("实际", "  ".join("{0:>8.2f}".format(truth[i - 1]) for i in (5, 10, 15, 20, 25, 30))))
        for size, r in results.items():
            print("{0:6s} {1}".format(size, "  ".join("{0:>8.2f}".format(r["pred"][i - 1]) for i in (5, 10, 15, 20, 25, 30))))

        best = min(results.items(), key=lambda x: x[1]["mae"])
        print("\nMAE 最低: {0}（{1:.2f}）".format(best[0], best[1]["mae"]))
        rw_mae = float(np.mean(np.abs(last - truth)))
        print("随机游走 MAE 基准: {0:.2f}".format(rw_mae))
        for size, r in results.items():
            verdict = "优于游走" if r["mae"] < rw_mae else "劣于游走"
            print("  {0:6s} {1}（{2:+.1f}%）".format(
                size, verdict, (r["mae"] / rw_mae - 1) * 100))


if __name__ == "__main__":
    main()
