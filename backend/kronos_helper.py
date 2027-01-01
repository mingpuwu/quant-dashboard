#!/usr/bin/env python3
"""Kronos 统一调用封装。

权重已下载到 Kronos/weights/，此模块提供便捷加载与预测接口，无需联网。

用法：
    from kronos_helper import load_kronos, predict_df

    predictor = load_kronos("small")           # mini / small / base
    pred = predict_df(predictor, df, pred_len=30)
"""

from __future__ import annotations

import os
import sys
import warnings
from pathlib import Path
from typing import Any, Dict, Optional

warnings.filterwarnings("ignore")
os.environ.setdefault("HF_HUB_OFFLINE", "1")

KRONOS_DIR = Path(__file__).resolve().parent / "Kronos"
WEIGHTS_DIR = KRONOS_DIR / "weights"

sys.path.insert(0, str(KRONOS_DIR))

# 模型 -> (tokenizer 目录, 模型目录, 最大上下文)
MODEL_SPECS: Dict[str, tuple] = {
    "mini": ("Kronos-Tokenizer-2k", "Kronos-mini", 2048),
    "small": ("Kronos-Tokenizer-base", "Kronos-small", 512),
    "base": ("Kronos-Tokenizer-base", "Kronos-base", 512),
}


def load_kronos(size: str = "small", device: Optional[str] = None):
    """加载指定规模的 Kronos，返回 (predictor, max_context)。"""
    from model import Kronos, KronosPredictor, KronosTokenizer  # noqa: E402

    size = size.lower()
    if size not in MODEL_SPECS:
        raise ValueError("size 必须是 {0} 之一".format(list(MODEL_SPECS)))

    tok_name, mdl_name, max_ctx = MODEL_SPECS[size]
    tok_path = WEIGHTS_DIR / tok_name
    mdl_path = WEIGHTS_DIR / mdl_name

    for p in (tok_path, mdl_path):
        if not p.is_dir():
            raise FileNotFoundError(
                "缺少权重 {0}，请先运行: python kronos_download_weights.py".format(p)
            )

    if device is None:
        try:
            import torch

            device = "cuda" if torch.cuda.is_available() else "cpu"
        except Exception:
            device = "cpu"

    tokenizer = KronosTokenizer.from_pretrained(str(tok_path))
    model = Kronos.from_pretrained(str(mdl_path))
    predictor = KronosPredictor(model, tokenizer, max_context=max_ctx, device=device)
    return predictor, max_ctx


def predict_df(
    predictor,
    df,
    pred_len: int = 30,
    lookback: Optional[int] = None,
    T: float = 1.0,
    top_p: float = 0.9,
    sample_count: int = 5,
    verbose: bool = False,
):
    """对 DataFrame 做预测。

    df 需包含列: timestamps, open, high, low, close, volume（amount 可选）
    lookback 为 None 时自动使用全部可用历史。
    """
    import pandas as pd  # noqa: E402

    df = df.copy()
    if "timestamps" in df.columns:
        df["timestamps"] = pd.to_datetime(df["timestamps"])
    if "amount" not in df.columns:
        df["amount"] = df["close"] * df["volume"]

    n = len(df)
    lb = lookback if lookback is not None else n
    lb = min(lb, n)

    x_df = df.iloc[n - lb : n][["open", "high", "low", "close", "volume", "amount"]].reset_index(drop=True)
    x_ts = df["timestamps"].iloc[n - lb : n].reset_index(drop=True)

    # 按最后一个交易日往后推（跳过周末，仅作时间轴占位）
    import numpy as np

    last = x_ts.iloc[-1]
    future = pd.bdate_range(start=last + pd.Timedelta(days=1), periods=pred_len)
    y_ts = pd.Series(future)

    return predictor.predict(
        df=x_df,
        x_timestamp=x_ts,
        y_timestamp=y_ts,
        pred_len=pred_len,
        T=T,
        top_p=top_p,
        sample_count=sample_count,
        verbose=verbose,
    )


if __name__ == "__main__":
    import pandas as pd

    print("可用模型:", ", ".join(MODEL_SPECS))
    for s in MODEL_SPECS:
        p = WEIGHTS_DIR / MODEL_SPECS[s][1]
        ok = (p / "model.safetensors").is_file()
        print("  {0:6s} {1}".format(s, "✓ 已就绪" if ok else "✗ 缺少权重"))
