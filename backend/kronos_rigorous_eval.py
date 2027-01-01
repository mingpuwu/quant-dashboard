#!/usr/bin/env python3
"""Kronos 严格统计检验：拆穿「83% 方向准确率」是真本事还是市场偏态。

上一轮 12 个窗口里 9 个是下跌，模型也大多预测下跌，所以方向准确率高。
这里用 40 个窗口 + 三个对照基准来判断：
  1. 恒定预测下跌（因为样本期多为下跌）
  2. 朴素随机游走（预测价 = 最后收盘价）
  3. 用预测值与实际值的相关系数衡量真正的信息含量
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

KRONOS_DIR = Path(__file__).resolve().parent / "Kronos"
sys.path.insert(0, str(KRONOS_DIR))

DATA = Path(__file__).resolve().parent / "data"
LOOKBACK = 400
PRED_LEN = 20
N_WINDOWS = 40


def load_ohlcv(csv_path: Path) -> pd.DataFrame:
    import csv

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

    tokenizer = KronosTokenizer.from_pretrained("NeoQuasar/Kronos-Tokenizer-2k")
    model = Kronos.from_pretrained("NeoQuasar/Kronos-mini")
    predictor = KronosPredictor(model, tokenizer, max_context=512, device="cuda")

    max_start = len(df) - LOOKBACK - PRED_LEN
    starts = np.linspace(LOOKBACK, max_start, N_WINDOWS).astype(int)

    rec = []
    t0 = time.time()
    for k, s in enumerate(starts):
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
        rec.append(
            {
                "real_ret": (truth[-1] / last - 1) * 100,
                "pred_ret": (p[-1] / last - 1) * 100,
                "mae_k": float(np.mean(np.abs(p - truth))),
                "mae_rw": float(np.mean(np.abs(last - truth))),
                # 逐日点位相关性（衡量路径信息含量）
                "corr_path": float(np.corrcoef(p, truth)[0, 1]) if np.std(p) > 1e-9 else np.nan,
            }
        )
        if (k + 1) % 10 == 0:
            print("  完成 {0}/{1}（{2:.0f}s）".format(k + 1, len(starts), time.time() - t0))

    real = np.array([r["real_ret"] for r in rec])
    predr = np.array([r["pred_ret"] for r in rec])
    mae_k = np.array([r["mae_k"] for r in rec])
    mae_rw = np.array([r["mae_rw"] for r in rec])
    corr_path = np.array([r["corr_path"] for r in rec])
    n = len(rec)

    print("\n" + "=" * 78)
    print("【样本构成】{0} 个窗口，预测 {1} 日".format(n, PRED_LEN))
    down = int((real < 0).sum())
    print("  实际上涨 {0} 次 / 下跌 {1} 次（下跌占比 {2:.0f}%）".format(n - down, down, down / n * 100))

    print("\n【方向准确率——必须与偏态基准比较】")
    dir_kronos = float(np.mean((real > 0) == (predr > 0))) * 100
    dir_all_down = float(np.mean(real < 0)) * 100
    dir_all_up = float(np.mean(real > 0)) * 100
    best_naive = max(dir_all_down, dir_all_up)
    print("  Kronos 方向准确率        {0:.1f}%".format(dir_kronos))
    print("  恒定猜「跌」基准         {0:.1f}%".format(dir_all_down))
    print("  恒定猜「涨」基准         {0:.1f}%".format(dir_all_up))
    print("  最优朴素基准             {0:.1f}%".format(best_naive))
    print("  相对最优朴素基准         {0:+.1f} 个百分点".format(dir_kronos - best_naive))

    print("\n【点位误差——随机游走是最难打败的基准】")
    print("  Kronos 平均 MAE          {0:.2f}".format(mae_k.mean()))
    print("  随机游走平均 MAE         {0:.2f}".format(mae_rw.mean()))
    better = int((mae_k < mae_rw).sum())
    print("  Kronos 更优的窗口数      {0}/{1}（{2:.0f}%）".format(better, n, better / n * 100))
    ratio = mae_k.mean() / mae_rw.mean()
    print("  误差比                   {0:.3f}（<1 才有价值）".format(ratio))

    print("\n【信息含量】")
    if np.std(predr) > 1e-9 and np.std(real) > 1e-9:
        c = float(np.corrcoef(predr, real)[0, 1])
        print("  预测涨跌幅 vs 实际涨跌幅 相关系数 {0:+.3f}".format(c))
    valid_path = corr_path[np.isfinite(corr_path)]
    if len(valid_path):
        print("  逐日点位路径 相关系数    均值 {0:+.3f}（中位 {1:+.3f}）".format(
            valid_path.mean(), float(np.median(valid_path))))
    print("  预测涨跌幅标准差         {0:.2f}%（实际 {1:.2f}%）".format(predr.std(), real.std()))

    print("\n【结论】")
    if ratio >= 1.0:
        print("  ✗ Kronos 点位误差劣于随机游走，没有可用的点位预测能力。")
    else:
        print("  ✓ Kronos 点位误差优于随机游走 {0:.1f}%".format((1 - ratio) * 100))
    if dir_kronos <= best_naive + 2:
        print("  ✗ 方向准确率未显著超过朴素基准，不能作为择时依据。")
    else:
        print("  ✓ 方向准确率超过朴素基准 {0:.1f} 个百分点。".format(dir_kronos - best_naive))
    print("=" * 78)
    print("\n注：金融时序预测中，MAE 优于随机游走是硬指标；方向准确率容易被市场偏态污染。")


if __name__ == "__main__":
    main()
