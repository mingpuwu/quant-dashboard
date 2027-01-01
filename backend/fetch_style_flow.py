#!/usr/bin/env python3
"""同步风格桶代理 ETF 日级资金流（主力/全口径/中单/小单，支持窗口切换）。"""

from __future__ import annotations

import csv
import os
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from futu import OpenQuoteContext, PeriodType, RET_OK

HOST = "127.0.0.1"
PORT = 11111
# 覆盖约半年交易日；前端按 5 / 20 / 120 根聚合
HISTORY_START_DAYS = 200
SLEEP_SEC = 1.1

BUCKETS = [
    ("大盘", "SH.510300"),
    ("中盘", "SH.510500"),
    ("小盘", "SH.512100"),
    ("微盘", "SZ.159902"),
    ("科创", "SH.588000"),
]

WINDOWS = (("近一日", 1), ("近5日", 5), ("近一月", 20), ("近半年", 120))
# 落盘字段（旧 CSV 缺任一即触发补全重拉）
FLOW_FIELDS = ("main_in_flow", "in_flow", "mid_in_flow", "sml_in_flow")
METRICS = (
    ("主力净流入", "main_in_flow"),
    ("全口径净流入", "in_flow"),
    ("中单净流入", "mid_in_flow"),
    ("小单净流入", "sml_in_flow"),
)

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DASHBOARD_DATA_DIR", ROOT / "data"))
DAILY_CSV = DATA_DIR / "style_etf_flow_daily.csv"
DAILY_FIELDS = ["date", "bucket", "code", *FLOW_FIELDS]


def _norm_date(value) -> str:
    text = str(value).strip()
    return text[:10] if text else ""


def _parse_flow(row: dict, key: str):
    raw = row.get(key)
    if raw in (None, ""):
        return None
    return float(raw)


def read_daily(path: Path) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            d = _norm_date(row.get("date", ""))
            if not d:
                continue
            item = {
                "date": d,
                "bucket": row.get("bucket", ""),
                "code": row.get("code", ""),
            }
            for key in FLOW_FIELDS:
                item[key] = _parse_flow(row, key)
            rows.append(item)
    return rows


def write_daily(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows, key=lambda r: (r["date"], r["code"]))
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=DAILY_FIELDS)
        writer.writeheader()
        for r in rows:
            out = {
                "date": r["date"],
                "bucket": r["bucket"],
                "code": r["code"],
            }
            for key in FLOW_FIELDS:
                val = r.get(key)
                out[key] = 0 if val is None else val
            writer.writerow(out)


def merge_daily(old: list[dict], new: list[dict]) -> list[dict]:
    key = {(r["date"], r["code"]): r for r in old}
    for r in new:
        key[(r["date"], r["code"])] = r
    return [key[k] for k in sorted(key)]


def dates_for_code(rows: list[dict], code: str) -> list[str]:
    return sorted({r["date"] for r in rows if r["code"] == code})


def needs_full_refresh(rows: list[dict], code: str) -> bool:
    code_rows = [r for r in rows if r["code"] == code]
    if not code_rows:
        return False
    return any(r.get(field) is None for r in code_rows for field in FLOW_FIELDS)


def resolve_ranges(code_dates: list[str], history_start: str, today: str) -> list[tuple[str, str, str]]:
    """返回 (标签, start, end)。"""
    ranges: list[tuple[str, str, str]] = []
    if not code_dates:
        ranges.append(("全量", history_start, today))
        return ranges
    first, last = code_dates[0], code_dates[-1]
    if first > history_start:
        ranges.append(("往前补齐", history_start, first))
    if last <= today:
        ranges.append(("增量", last, today))
    return ranges


def fetch_etf_flow(ctx: OpenQuoteContext, code: str, start: str, end: str) -> list[dict]:
    ret, data = ctx.get_capital_flow(
        code,
        period_type=PeriodType.DAY,
        start=start,
        end=end,
    )
    if ret != RET_OK:
        raise RuntimeError(f"{code} get_capital_flow 失败: {data}")
    if data is None or len(data) == 0:
        return []
    out = []
    for _, row in data.iterrows():
        d = _norm_date(row.get("capital_flow_item_time", ""))
        if not d:
            continue
        item = {"date": d, "code": code}
        for key in FLOW_FIELDS:
            item[key] = float(row.get(key) or 0)
        out.append(item)
    return out


def summarize(daily: list[dict], bars: int, field: str) -> list[tuple[str, str, float, int, str]]:
    all_dates = sorted({r["date"] for r in daily})
    if not all_dates:
        return []
    window = set(all_dates[-bars:])
    asof = max(window)
    out = []
    for bucket, code in BUCKETS:
        vals = [float(r.get(field) or 0) for r in daily if r["code"] == code and r["date"] in window]
        out.append((bucket, code, sum(vals), len(vals), asof))
    return out


def main() -> int:
    today = date.today().isoformat()
    history_start = (date.today() - timedelta(days=HISTORY_START_DAYS)).isoformat()
    local = read_daily(DAILY_CSV)

    ctx = OpenQuoteContext(host=HOST, port=PORT)
    fetched: list[dict] = []
    try:
        for i, (bucket, code) in enumerate(BUCKETS):
            code_dates = dates_for_code(local, code)
            if needs_full_refresh(local, code):
                ranges = [("补全口径", history_start, today)]
            else:
                ranges = resolve_ranges(code_dates, history_start, today)
            if not ranges:
                print(f"跳过 {bucket} {code}（已覆盖 {history_start}～最新）")
                continue
            for label, start, end in ranges:
                print(f"{label} {bucket} {code} {start} → {end}")
                part = fetch_etf_flow(ctx, code, start, end)
                for row in part:
                    row["bucket"] = bucket
                print(f"  获取 {len(part)} 根")
                fetched.extend(part)
                time.sleep(SLEEP_SEC)
            if i < len(BUCKETS) - 1:
                time.sleep(SLEEP_SEC)
    except Exception as exc:
        print(f"错误: {exc}", file=sys.stderr)
        print("请确认 OpenD 已启动且具备对应 ETF 行情/资金流权限。", file=sys.stderr)
        return 1
    finally:
        ctx.close()

    merged = merge_daily(local, fetched)
    if not merged:
        print("无资金流数据", file=sys.stderr)
        return 1

    write_daily(DAILY_CSV, merged)
    uniq_dates = sorted({r["date"] for r in merged})
    print(
        f"已写入 {DAILY_CSV} | 行数 {len(merged)} | 交易日 {len(uniq_dates)} | "
        f"{uniq_dates[0]} ~ {uniq_dates[-1]} | "
        f"更新于 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    for metric, field in METRICS:
        print(f"## {metric}")
        for name, bars in WINDOWS:
            print(f"[{name}]")
            for bucket, code, net, days, asof in summarize(merged, bars, field):
                print(f"  {bucket}({code}): {net/1e8:+.2f} 亿 / {days}日 / asof={asof}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
