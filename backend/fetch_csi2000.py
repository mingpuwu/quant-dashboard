#!/usr/bin/env python3
"""增量同步中证1000（SH.000852）日 K 到本地 CSV。"""

from __future__ import annotations

import csv
import os
import sys
from datetime import date, datetime
from pathlib import Path

from futu import AuType, KLType, OpenQuoteContext, RET_OK

CODE = "SH.000852"
NAME = "中证1000"
HOST = "127.0.0.1"
PORT = 11111
# 本地目标历史起点；已有 CSV 会往前补齐到该日，不删除已有行
HISTORY_START = "2018-01-01"
CSV_FIELDS = ["time", "open", "high", "low", "close", "volume"]

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DASHBOARD_DATA_DIR", ROOT / "data"))
CSV_PATH = DATA_DIR / "SH.000852_daily.csv"


def _norm_time(value) -> str:
    text = str(value).strip()
    if not text:
        return ""
    return text[:10]


def read_local_bars(path: Path) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    bars = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            t = _norm_time(row.get("time", ""))
            if not t:
                continue
            bars.append(
                {
                    "time": t,
                    "open": float(row["open"]),
                    "high": float(row["high"]),
                    "low": float(row["low"]),
                    "close": float(row["close"]),
                    "volume": float(row.get("volume") or 0),
                }
            )
    bars.sort(key=lambda x: x["time"])
    return bars


def write_local_bars(path: Path, bars: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for bar in bars:
            writer.writerow(
                {
                    "time": bar["time"],
                    "open": bar["open"],
                    "high": bar["high"],
                    "low": bar["low"],
                    "close": bar["close"],
                    "volume": int(bar["volume"]) if float(bar["volume"]).is_integer() else bar["volume"],
                }
            )


def merge_bars(old: list[dict], new: list[dict]) -> list[dict]:
    by_time = {b["time"]: b for b in old}
    for b in new:
        by_time[b["time"]] = b
    return [by_time[k] for k in sorted(by_time)]


def fetch_history(ctx: OpenQuoteContext, start: str, end: str) -> list[dict]:
    import pandas as pd

    all_parts = []
    page_req_key = None
    while True:
        ret, data, page_req_key = ctx.request_history_kline(
            CODE,
            start=start,
            end=end,
            ktype=KLType.K_DAY,
            autype=AuType.NONE,
            max_count=1000,
            page_req_key=page_req_key,
        )
        if ret != RET_OK:
            raise RuntimeError(f"request_history_kline 失败: {data}")
        if data is not None and len(data) > 0:
            all_parts.append(data)
        if page_req_key is None:
            break

    if not all_parts:
        return []

    frame = all_parts[0] if len(all_parts) == 1 else pd.concat(all_parts, ignore_index=True)
    frame = frame.drop_duplicates(subset=["time_key"]).sort_values("time_key")
    bars = []
    for _, row in frame.iterrows():
        t = _norm_time(row.get("time_key", ""))
        if not t:
            continue
        bars.append(
            {
                "time": t,
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": float(row.get("volume") or 0),
            }
        )
    return bars


def resolve_ranges(local: list[dict]) -> list[tuple[str, str, str]]:
    """返回待拉取区间列表：(标签, start, end)。已有数据保留，只补缺口。"""
    today = date.today().isoformat()
    ranges: list[tuple[str, str, str]] = []

    if not local:
        ranges.append(("全量", HISTORY_START, today))
        return ranges

    first = local[0]["time"]
    last = local[-1]["time"]

    # 2018-01-01 休市，首根为 1 月 2 日时无需重复请求。
    if first > "2018-01-02":
        # 往前补：拉到本地最早日（含），便于与首根对齐去重
        ranges.append(("往前补齐", HISTORY_START, first))

    if last <= today:
        # 从最后一根重拉到今天，覆盖新交易日和当日盘中更新
        ranges.append(("增量", last, today))

    return ranges


def main() -> int:
    local = read_local_bars(CSV_PATH)
    ranges = resolve_ranges(local)
    if not ranges:
        print(
            f"{NAME} ({CODE}) 已完整 | 起点>={HISTORY_START} | "
            f"最后交易日={local[-1]['time']} | 共 {len(local)} 根"
        )
        return 0

    ctx = OpenQuoteContext(host=HOST, port=PORT)
    fetched: list[dict] = []
    try:
        for label, start, end in ranges:
            print(f"{label}同步 {NAME} ({CODE}) {start} → {end}")
            part = fetch_history(ctx, start, end)
            print(f"  本段获取 {len(part)} 根")
            fetched.extend(part)
    except Exception as exc:
        print(f"错误: {exc}", file=sys.stderr)
        print("请确认 OpenD 已启动且具备 A 股指数行情权限。", file=sys.stderr)
        return 1
    finally:
        ctx.close()

    if not fetched and not local:
        print("未获取到任何 K 线数据", file=sys.stderr)
        return 1

    before = len(local)
    merged = merge_bars(local, fetched)
    write_local_bars(CSV_PATH, merged)
    added = len(merged) - before
    print(
        f"已写入 {CSV_PATH} | 本次拉取 {len(fetched)} 根 | 净增 {added} 根 | "
        f"合计 {len(merged)} 根 | 区间 {merged[0]['time']} ~ {merged[-1]['time']} | "
        f"更新于 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
