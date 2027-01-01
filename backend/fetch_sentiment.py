#!/usr/bin/env python3
"""同步 A 股七大宽基情绪温度计。

读数 = 价格趋势分位 40% + 量能分位 30% + 全市场杠杆分位 30%。
趋势 = 60 日涨跌幅，量能 = 20 日平均成交额，杠杆 = 60 日两融余额涨跌幅（余额取 T+1）。
分位窗口默认 2016-01-01 起；科创50 自 2021-01-01；中证A500 自发布日，仅列示。
"""

from __future__ import annotations

import bisect
import csv
import json
import os
import sys
import time
import urllib.request
from datetime import date, datetime
from pathlib import Path

from futu import AuType, KLType, OpenQuoteContext, RET_OK

HOST = "127.0.0.1"
PORT = 11111
SLEEP_SEC = 0.55
TREND_N = 60
VOLUME_N = 20
DEFAULT_WINDOW = "2016-01-01"
DEFAULT_FETCH_START = "2015-10-01"
MARGIN_URL = (
    "https://datacenter-web.eastmoney.com/api/data/v1/get"
    "?reportName=RPTA_RZRQ_LSHJ&columns=DIM_DATE,RZRQYE"
    "&pageSize=500&sortColumns=DIM_DATE&sortTypes=-1&source=WEB&client=WEB&pageNumber={page}"
)

INDICES = [
    {"name": "上证指数", "code": "SH.000001"},
    {"name": "创业板指", "code": "SZ.399006"},
    {"name": "沪深300", "code": "SH.000300"},
    {
        "name": "中证A500",
        "code": "SH.000510",
        "window_start": "2024-09-23",
        "fetch_start": "2024-09-01",
        "short_window": True,
        "row_note": "短窗仅列示",
    },
    {"name": "中证1000", "code": "SH.000852"},
    {"name": "国证2000", "code": "SZ.399303"},
    {
        "name": "科创50",
        "code": "SH.000688",
        "window_start": "2021-01-01",
        "fetch_start": "2020-07-01",
    },
    {
        "name": "恒生指数",
        "code": "HK.800000",
        "no_leverage": True,
        "row_note": "无两融",
    },
    {
        "name": "恒生科技",
        "code": "HK.800700",
        "window_start": "2021-01-01",
        "fetch_start": "2020-07-01",
        "no_leverage": True,
        "row_note": "无两融",
    },
]

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DASHBOARD_DATA_DIR", ROOT / "data"))
INDEX_CSV = DATA_DIR / "sentiment_index_daily.csv"
MARGIN_CSV = DATA_DIR / "sentiment_margin_daily.csv"
PANEL_JSON = DATA_DIR / "sentiment_panel.json"
INDEX_FIELDS = ["code", "time", "close", "turnover"]
MARGIN_FIELDS = ["date", "rzrqye"]


def _day(value) -> str:
    text = str(value).strip()
    return text[:10] if text else ""


def read_csv(path: Path) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_index(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows, key=lambda r: (r["code"], r["time"]))
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=INDEX_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def write_margin(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows, key=lambda r: r["date"])
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=MARGIN_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def fetch_kline(ctx: OpenQuoteContext, code: str, start: str, end: str) -> list[dict]:
    import pandas as pd

    parts = []
    page_key = None
    while True:
        ret, data, page_key = ctx.request_history_kline(
            code,
            start=start,
            end=end,
            ktype=KLType.K_DAY,
            autype=AuType.NONE,
            max_count=1000,
            page_req_key=page_key,
        )
        if ret != RET_OK:
            raise RuntimeError(f"{code} request_history_kline 失败: {data}")
        if data is not None and len(data) > 0:
            parts.append(data)
        if page_key is None:
            break
        time.sleep(SLEEP_SEC)

    if not parts:
        return []
    frame = parts[0] if len(parts) == 1 else pd.concat(parts, ignore_index=True)
    frame = frame.drop_duplicates(subset=["time_key"]).sort_values("time_key")
    rows = []
    for _, row in frame.iterrows():
        day = _day(row.get("time_key", ""))
        if not day:
            continue
        rows.append(
            {
                "code": code,
                "time": day,
                "close": float(row["close"]),
                "turnover": float(row.get("turnover") or 0),
            }
        )
    return rows


def sync_indices(local: list[dict]) -> list[dict]:
    by_code: dict[str, list[dict]] = {}
    for row in local:
        by_code.setdefault(row["code"], []).append(row)
    for rows in by_code.values():
        rows.sort(key=lambda r: r["time"])

    today = date.today().isoformat()
    ctx = OpenQuoteContext(host=HOST, port=PORT)
    try:
        for spec in INDICES:
            code = spec["code"]
            fetch_start = spec.get("fetch_start", DEFAULT_FETCH_START)
            rows = by_code.get(code, [])
            ranges = []
            if not rows:
                ranges.append((fetch_start, today))
            else:
                # 起点差一小段通常是长假或指数尚未上市，避免每次同步都重拉
                gap_days = (
                    datetime.fromisoformat(rows[0]["time"]) - datetime.fromisoformat(fetch_start)
                ).days
                if gap_days > 40:
                    ranges.append((fetch_start, rows[0]["time"]))
                if rows[-1]["time"] <= today:
                    ranges.append((rows[-1]["time"], today))
            if not ranges:
                print(f"{spec['name']} ({code}) 已是最新，{rows[0]['time']} ~ {rows[-1]['time']}")
                continue
            fetched: list[dict] = []
            for start, end in ranges:
                print(f"同步 {spec['name']} ({code}) {start} → {end}")
                part = fetch_kline(ctx, code, start, end)
                print(f"  获取 {len(part)} 根")
                fetched.extend(part)
                time.sleep(SLEEP_SEC)
            merged = {r["time"]: r for r in rows}
            for r in fetched:
                merged[r["time"]] = r
            by_code[code] = [merged[k] for k in sorted(merged)]
    finally:
        ctx.close()

    flat = [row for rows in by_code.values() for row in rows]
    return flat


def fetch_margin_remote(stop_before: str) -> list[dict]:
    rows = []
    page = 1
    direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    while page <= 20:
        url = MARGIN_URL.format(page=page)
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0",
                "Referer": "https://data.eastmoney.com/",
            },
        )
        try:
            with direct.open(req, timeout=12) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except (OSError, ValueError):
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        if not payload.get("success"):
            raise RuntimeError(payload.get("message") or "两融接口失败")
        result = payload.get("result") or {}
        batch = result.get("data") or []
        if not batch:
            break
        reached_old = False
        for item in batch:
            day = _day(item.get("DIM_DATE", ""))
            if not day or item.get("RZRQYE") in (None, ""):
                continue
            if day < stop_before:
                reached_old = True
                continue
            rows.append({"date": day, "rzrqye": float(item["RZRQYE"])})
        pages = int(result.get("pages") or page)
        if reached_old or page >= pages:
            break
        page += 1
        time.sleep(0.2)
    return rows


def sync_margin(local: list[dict]) -> list[dict]:
    by_date = {r["date"]: r for r in local if r.get("date") and r.get("rzrqye") not in ("", None)}
    newest = max(by_date) if by_date else ""
    # 已有历史时只补最近一段；首次从窗口前一年拉全量
    stop_before = newest if newest else "2015-01-01"
    if newest and newest >= date.today().isoformat():
        print(f"两融已是最新，截至 {newest}")
        return [{"date": d, "rzrqye": float(by_date[d]["rzrqye"])} for d in sorted(by_date)]
    print(f"同步全市场两融余额，本地最新 {newest or '无'}")
    remote = fetch_margin_remote(stop_before if newest else "2015-01-01")
    for row in remote:
        by_date[row["date"]] = row
    print(f"  两融合计 {len(by_date)} 天")
    return [{"date": d, "rzrqye": float(by_date[d]["rzrqye"])} for d in sorted(by_date)]


def expanding_percentile(values: list[float | None]) -> list[float | None]:
    """当日值在「窗口起点至当日」中的分位，0–100。最小值为 1/n。"""
    hist: list[float] = []
    out: list[float | None] = []
    for value in values:
        if value is None:
            out.append(None)
            continue
        bisect.insort(hist, value)
        rank = bisect.bisect_right(hist, value)
        out.append(rank / len(hist) * 100.0)
    return out


def rolling_return(closes: list[float], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(closes)
    for i in range(n, len(closes)):
        prev = closes[i - n]
        if prev:
            out[i] = closes[i] / prev - 1.0
    return out


def rolling_mean(values: list[float], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    if len(values) < n:
        return out
    total = sum(values[:n])
    out[n - 1] = total / n
    for i in range(n, len(values)):
        total += values[i] - values[i - n]
        out[i] = total / n
    return out


def align_leverage(index_dates: list[str], margin_dates: list[str], margin_values: list[float]) -> list[float | None]:
    """两融 T+1：指数日只用严格早于当日的最新两融余额。"""
    out = []
    for day in index_dates:
        pos = bisect.bisect_left(margin_dates, day) - 1
        out.append(margin_values[pos] if pos >= 0 else None)
    return out


def zone_of(score: float) -> str:
    if score < 20:
        return "冰点"
    if score < 40:
        return "恐慌边缘"
    if score < 60:
        return "中性"
    if score < 80:
        return "偏热"
    return "狂热"


def round1(value: float) -> float:
    return round(value + 1e-9, 1)


def build_panel(index_rows: list[dict], margin_rows: list[dict]) -> dict:
    bars: dict[str, list[dict]] = {}
    for row in index_rows:
        bars.setdefault(row["code"], []).append(
            {
                "time": row["time"],
                "close": float(row["close"]),
                "turnover": float(row["turnover"]),
            }
        )
    for rows in bars.values():
        rows.sort(key=lambda r: r["time"])

    margin_rows = sorted(margin_rows, key=lambda r: r["date"])
    margin_dates = [r["date"] for r in margin_rows]
    margin_values = [float(r["rzrqye"]) for r in margin_rows]

    items = []
    asof = ""
    for spec in INDICES:
        rows = bars.get(spec["code"], [])
        if len(rows) <= TREND_N:
            print(f"跳过 {spec['name']}：K 线不足")
            continue
        dates = [r["time"] for r in rows]
        closes = [r["close"] for r in rows]
        turns = [r["turnover"] for r in rows]
        trend = rolling_return(closes, TREND_N)
        volume = rolling_mean(turns, VOLUME_N)
        use_leverage = not spec.get("no_leverage")
        leverage: list[float | None] = [None] * len(dates)
        if use_leverage:
            leverage_level = align_leverage(dates, margin_dates, margin_values)
            for i in range(TREND_N, len(dates)):
                cur = leverage_level[i]
                prev = leverage_level[i - TREND_N]
                if cur and prev:
                    leverage[i] = cur / prev - 1.0
        window = spec.get("window_start", DEFAULT_WINDOW)
        picked = [
            i
            for i, day in enumerate(dates)
            if day >= window and trend[i] is not None and volume[i] is not None and (not use_leverage or leverage[i] is not None)
        ]
        if len(picked) < 2:
            print(f"跳过 {spec['name']}：有效样本不足")
            continue
        trend_pct = expanding_percentile([trend[i] for i in picked])
        volume_pct = expanding_percentile([volume[i] for i in picked])
        if use_leverage:
            leverage_pct = expanding_percentile([leverage[i] for i in picked])
            scores = [
                0.4 * trend_pct[i] + 0.3 * volume_pct[i] + 0.3 * leverage_pct[i]
                for i in range(len(picked))
            ]
            leverage_out = round1(leverage_pct[-1])
        else:
            # 港股没有两融。趋势、量能仍用 4:3，再除以 0.7，使读数仍落在 0–100。
            leverage_pct = None
            scores = [
                (0.4 * trend_pct[i] + 0.3 * volume_pct[i]) / 0.7
                for i in range(len(picked))
            ]
            leverage_out = None
        score = round1(scores[-1])
        prev = round1(scores[-2])
        asof = max(asof, dates[picked[-1]])
        items.append(
            {
                "name": spec["name"],
                "code": spec["code"],
                "score": score,
                "delta": round1(score - prev),
                "zone": zone_of(score),
                "trend": round1(trend_pct[-1]),
                "volume": round1(volume_pct[-1]),
                "leverage": leverage_out,
                "short_window": bool(spec.get("short_window")),
                "row_note": spec.get("row_note", ""),
                "window_start": dates[picked[0]],
                "samples": len(picked),
                "asof": dates[picked[-1]],
            }
        )

    return {
        "asof": asof,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "formula": "价格趋势分位 40% + 量能分位 30% + 全市场杠杆分位 30%",
        "indices": items,
    }


def main() -> int:
    try:
        index_rows = sync_indices(read_csv(INDEX_CSV))
        write_index(INDEX_CSV, index_rows)
        margin_rows = sync_margin(read_csv(MARGIN_CSV))
        write_margin(MARGIN_CSV, margin_rows)
        panel = build_panel(index_rows, margin_rows)
    except Exception as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1

    if not panel["indices"]:
        print("没有算出任何指数读数", file=sys.stderr)
        return 1

    PANEL_JSON.write_text(json.dumps(panel, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"情绪面板截至 {panel['asof']}，已写入 {PANEL_JSON.name}")
    for item in panel["indices"]:
        sign = "+" if item["delta"] > 0 else ""
        leverage_text = "—" if item["leverage"] is None else f"{item['leverage']:.1f}"
        print(
            f"  {item['name']:<8} {item['score']:5.1f}  {item['zone']:<6}  较昨 {sign}{item['delta']:.1f}"
            f"  趋势 {item['trend']:.1f}  量能 {item['volume']:.1f}  杠杆 {leverage_text}"
            f"  样本 {item['samples']}  窗 {item['window_start']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
