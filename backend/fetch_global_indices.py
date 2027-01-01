#!/usr/bin/env python3
"""增量同步纳斯达克综合、恒生指数、沪深300 日 K 到本地 CSV。

主源使用腾讯日线接口（覆盖美股/港股/A股，无需 OpenD）；
纳斯达克备用新浪接口，恒生指数与沪深300 备用本地 OpenD。
"""

from __future__ import annotations

import csv
import json
import os
import sys
import time
import urllib.request
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DASHBOARD_DATA_DIR", ROOT / "data"))
HISTORY_START = "2018-01-01"
CSV_FIELDS = ["time", "open", "high", "low", "close", "volume"]
UA = "Mozilla/5.0"
_DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))

INDICES = [
    {
        "key": "IXIC",
        "name": "纳斯达克综合",
        "code": "US.IXIC",
        "tx_symbol": "us.IXIC",
        "sina_symbol": ".IXIC",
        "futu_code": None,
        "csv": DATA_DIR / "US.IXIC_daily.csv",
    },
    {
        "key": "HSI",
        "name": "恒生指数",
        "code": "HK.HSI",
        "tx_symbol": "hkHSI",
        "sina_symbol": None,
        "futu_code": "HK.800000",
        "csv": DATA_DIR / "HK.HSI_daily.csv",
    },
    {
        "key": "HS300",
        "name": "沪深300",
        "code": "SH.000300",
        "tx_symbol": "sh000300",
        "sina_symbol": None,
        "futu_code": "SH.000300",
        "csv": DATA_DIR / "SH.000300_daily.csv",
    },
    {
        "key": "CSI500",
        "name": "中证500",
        "code": "SH.000905",
        "tx_symbol": "sh000905",
        "sina_symbol": None,
        "futu_code": "SH.000905",
        "csv": DATA_DIR / "SH.000905_daily.csv",
    },
]


def _norm_time(value) -> str:
    text = str(value).strip()
    return text[:10] if text else ""


def read_local_bars(path: Path) -> list:
    if not path.exists() or path.stat().st_size == 0:
        return []
    bars = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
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


def write_local_bars(path: Path, bars: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for bar in bars:
            vol = bar["volume"]
            writer.writerow(
                {
                    "time": bar["time"],
                    "open": bar["open"],
                    "high": bar["high"],
                    "low": bar["low"],
                    "close": bar["close"],
                    "volume": int(vol) if float(vol).is_integer() else vol,
                }
            )


def merge_bars(old: list, new: list) -> list:
    by_time = {b["time"]: b for b in old}
    for b in new:
        by_time[b["time"]] = b
    return [by_time[k] for k in sorted(by_time)]


def _http_text(url: str, referer: str = "", timeout: int = 20) -> str:
    headers = {"User-Agent": UA}
    if referer:
        headers["Referer"] = referer
    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=headers)
            open_url = _DIRECT.open if attempt == 0 else urllib.request.urlopen
            with open_url(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception as exc:
            last_err = exc
            if attempt < 2:
                time.sleep(1.0 * (attempt + 1))
    raise RuntimeError(str(last_err))


def fetch_tx_range(tx_symbol: str, start: str, end: str) -> list:
    """按年分段拉取腾讯日 K（避免单次条数截断）。"""
    start_year = int(start[:4])
    end_year = int(end[:4])
    bars = []
    for year in range(start_year, end_year + 1):
        seg_start = start if year == start_year else f"{year}-01-01"
        seg_end = end if year == end_year else f"{year}-12-31"
        url = (
            "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
            f"?param={tx_symbol},day,{seg_start},{seg_end},500,"
        )
        payload = json.loads(_http_text(url, "https://gu.qq.com/"))
        node = (payload.get("data") or {}).get(tx_symbol) or {}
        rows = node.get("day") or node.get("qfqday") or []
        for row in rows:
            if not isinstance(row, list) or len(row) < 5:
                continue
            t = _norm_time(row[0])
            if not t or t < start or t > end:
                continue
            o, c, h, l = float(row[1]), float(row[2]), float(row[3]), float(row[4])
            v = float(row[5]) if len(row) > 5 and row[5] not in ("", None) else 0.0
            if o <= 0 or h <= 0 or l <= 0 or c <= 0:
                continue
            bars.append({"time": t, "open": o, "high": h, "low": l, "close": c, "volume": v})
        time.sleep(0.15)
    return bars


def fetch_sina_us(sina_symbol: str, start: str, end: str) -> list:
    url = (
        "https://stock.finance.sina.com.cn/usstock/api/jsonp_v2.php/"
        f"var%20_d=/US_MinKService.getDailyK?symbol={sina_symbol}&___qn=3"
    )
    text = _http_text(url, "https://finance.sina.com.cn/", timeout=30)
    left = text.find("[")
    right = text.rfind("]")
    if left < 0 or right <= left:
        raise RuntimeError("新浪美股指数返回格式异常")
    rows = json.loads(text[left : right + 1])
    bars = []
    for row in rows:
        t = _norm_time(row.get("d", ""))
        if not t or t < start or t > end:
            continue
        bars.append(
            {
                "time": t,
                "open": float(row["o"]),
                "high": float(row["h"]),
                "low": float(row["l"]),
                "close": float(row["c"]),
                "volume": float(row.get("v") or 0),
            }
        )
    return bars


def fetch_futu(futu_code: str, start: str, end: str) -> list:
    import pandas as pd
    from futu import AuType, KLType, OpenQuoteContext, RET_OK

    ctx = OpenQuoteContext(host="127.0.0.1", port=11111)
    parts = []
    page_key = None
    try:
        while True:
            ret, data, page_key = ctx.request_history_kline(
                futu_code,
                start=start,
                end=end,
                ktype=KLType.K_DAY,
                autype=AuType.NONE,
                max_count=1000,
                page_req_key=page_key,
            )
            if ret != RET_OK:
                raise RuntimeError(f"futu {futu_code} 失败: {data}")
            if data is not None and len(data) > 0:
                parts.append(data)
            if page_key is None:
                break
    finally:
        ctx.close()

    if not parts:
        return []
    frame = parts[0] if len(parts) == 1 else pd.concat(parts, ignore_index=True)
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


def resolve_ranges(local: list) -> list:
    today = date.today().isoformat()
    if not local:
        return [("全量", HISTORY_START, today)]
    ranges = []
    first = local[0]["time"]
    last = local[-1]["time"]
    if first > "2018-01-15":
        ranges.append(("往前补齐", HISTORY_START, first))
    if last <= today:
        ranges.append(("增量", last, today))
    return ranges


def sync_one(spec: dict) -> bool:
    path = spec["csv"]
    local = read_local_bars(path)
    ranges = resolve_ranges(local)
    if not ranges:
        print(
            f"{spec['name']} ({spec['code']}) 已是最新 | "
            f"{local[0]['time']} ~ {local[-1]['time']} | 共 {len(local)} 根"
        )
        return True

    fetched = []
    for label, start, end in ranges:
        print(f"{label}同步 {spec['name']} ({spec['code']}) {start} → {end}")
        part = None
        try:
            part = fetch_tx_range(spec["tx_symbol"], start, end)
            source = "腾讯"
        except Exception as exc:
            print(f"  腾讯源失败({exc})，尝试备用源…", file=sys.stderr)
            if spec.get("sina_symbol"):
                part = fetch_sina_us(spec["sina_symbol"], start, end)
                source = "新浪"
            elif spec.get("futu_code") and not os.environ.get("DASHBOARD_SKIP_OPEND"):
                part = fetch_futu(spec["futu_code"], start, end)
                source = "富途"
            else:
                raise
        print(f"  [{source}] 获取 {len(part)} 根")
        fetched.extend(part)

    if not fetched and not local:
        print(f"{spec['name']} 未获取到任何 K 线数据", file=sys.stderr)
        return False

    before = len(local)
    merged = merge_bars(local, fetched)
    write_local_bars(path, merged)
    added = len(merged) - before
    print(
        f"已写入 {path.name} | 净增 {added} 根 | 合计 {len(merged)} 根 | "
        f"{merged[0]['time']} ~ {merged[-1]['time']} | 最新收盘 {merged[-1]['close']:.2f}"
    )
    return True


def main() -> int:
    ok_all = True
    for spec in INDICES:
        try:
            ok = sync_one(spec)
            ok_all = ok_all and ok
        except Exception as exc:
            print(f"同步 {spec['name']} 失败: {exc}", file=sys.stderr)
            ok_all = False
    print(f"完成于 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
