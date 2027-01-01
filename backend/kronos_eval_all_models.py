#!/usr/bin/env python3
"""三模型滚动统计检验（本地权重版）。

单次预测无统计意义。这里在 40 个历史时点反复预测，对照必须打败的两个朴素基准：
  - 随机游走：预测未来价格 = 最后收盘价（点位预测的硬指标）
  - 市场偏态：恒定猜涨/猜跌（方向判断的硬指标）

同时测试多次采样（sample_count）是否能降低方差、改善效果。
"""

from __future__ import annotations

import csv
import sys
import time
import warnings
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from kronos_helper import load_kronos, predict_df  # noqa: E402

DATA = Path(__file__).resolve().parent / "data"
PRED_LEN = 20
N_WINDOWS = 40
LOOKBACK = 400  # 统一回看长度，三模型可比（均在其上下文上限内）


def load_daily(path: Path) -> pd.DataFrame:
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            d = (r.get("time") or "")[:10]
            if not d:
                continue
            try:
                rows.append({
                    "timestamps": pd.Timestamp(d),
                    "open": float(r["open"]), "high": float(r["high"]),
                    "low": float(r["low"]), "close": float(r["close"]),
                    "volume": float(r.get("volume") or 0),
                })
            except (KeyError, ValueError):
                continue
    return pd.DataFrame(rows).sort_values("timestamps").reset_index(drop=True)


def evaluate(predictor, max_ctx: int, df: pd.DataFrame, lookback: int,
             sample_count: int, N: int = N_WINDOWS) -> Dict[str, float]:
    # 统一回看长度，保证可容纳 N 个窗口，且不超过模型上限
    lb = min(lookback, max_ctx, len(df) // 3)
    max_start = len(df) - lb - PRED_LEN
    if max_start <= lb:
        return {}
    starts = np.linspace(lb, max_start, N).astype(int)

    dir_ok, mae_k, mae_rw, pr_list, rr_list = [], [], [], [], []
    for s in starts:
        hist = df.iloc[:s].copy()
        truth = df["close"].iloc[s : s + PRED_LEN].values
        try:
            pred = predict_df(predictor, hist, pred_len=PRED_LEN, lookback=lb,
                              T=1.0, top_p=0.9, sample_count=sample_count)
        except Exception:
            continue
        p = pred["close"].values
        last = float(hist["close"].iloc[-1])
        pr = (p[-1] / last - 1) * 100
        rr = (truth[-1] / last - 1) * 100
        pr_list.append(pr)
        rr_list.append(rr)
        dir_ok.append((pr > 0) == (rr > 0))
        mae_k.append(float(np.mean(np.abs(p - truth))))
        mae_rw.append(float(np.mean(np.abs(last - truth))))

    if not dir_ok:
        return {}
    pr_a, rr_a = np.array(pr_list), np.array(rr_list)
    mk, mr = float(np.mean(mae_k)), float(np.mean(mae_rw))
    naive = max(float((rr_a < 0).mean()), float((rr_a > 0).mean())) * 100
    corr = float(np.corrcoef(pr_a, rr_a)[0, 1]) if np.std(pr_a) > 1e-9 and np.std(rr_a) > 1e-9 else float("nan")
    return {
        "dir": float(np.mean(dir_ok)) * 100,
        "naive": naive,
        "mae_k": mk,
        "mae_rw": mr,
        "ratio": mk / mr if mr > 0 else float("nan"),
        "corr": corr,
        "n": len(dir_ok),
    }


def main() -> None:
    import torch

    df = load_daily(DATA / "SH.000852_daily.csv")
    print("数据: 中证1000 {0} 行（{1} ~ {2}）".format(
        len(df), df["timestamps"].iloc[0].date(), df["timestamps"].iloc[-1].date()))
    print("{0} 个窗口 × 预测 {1} 日，三模型统一回看 {2} 根（均在各自上下文上限内）\n".format(
        N_WINDOWS, PRED_LEN, LOOKBACK))

    print("{0:10s} {1:>22s} {2:>9s} {3:>9s} {4:>8s} {5:>9s} {6:>7s}".format(
        "模型", "采样设置", "方向准确", "朴素基准", "MAE比", "涨跌相关", "耗时"))
    print("-" * 84)

    summary: List[Dict] = []
    for size in ("mini", "small", "base"):
        t_load = time.time()
        try:
            predictor, max_ctx = load_kronos(size, device="cuda")
        except Exception as exc:
            print("{0:10s} 加载失败: {1}".format(size, str(exc)[:50]))
            continue
        print("  ({0} 加载 {1:.1f}s, max_context={2})".format(size, time.time() - t_load, max_ctx))

        for sc in (1, 5):
            t0 = time.time()
            r = evaluate(predictor, max_ctx, df, lookback=LOOKBACK, sample_count=sc)
            if not r:
                continue
            tag = "单次采样" if sc == 1 else "{0}次采样".format(sc)
            print("{0:10s} {1:>22s} {2:>8.1f}% {3:>8.1f}% {4:>8.3f} {5:>9.3f} {6:>6.1f}s".format(
                size, tag, r["dir"], r["naive"], r["ratio"], r["corr"], time.time() - t0))
            summary.append({"model": size, "sample": sc, **r})

        del predictor
        torch.cuda.empty_cache()

    print("\n" + "=" * 84)
    print("判读：MAE比<1 才优于随机游走；方向准确需超过朴素基准 3pct 以上才算有信息")
    print("=" * 84)
    if summary:
        good = [s for s in summary if s["ratio"] < 1.0 and s["dir"] > s["naive"] + 3]
        if good:
            print("达到双标准的组合：")
            for s in good:
                print("  {0} / {1}次采样  MAE比 {2:.3f}  方向 {3:.1f}% vs {4:.1f}%".format(
                    s["model"], s["sample"], s["ratio"], s["dir"], s["naive"]))
        else:
            print("没有任何组合同时满足两个标准。")


if __name__ == "__main__":
    main()
