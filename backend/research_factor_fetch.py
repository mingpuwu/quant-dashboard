#!/usr/bin/env python3
"""全 A 股截面多因子研究 · 数据抓取与缓存。

数据源：
1. 股票列表与上市日期：本地 Futu OpenD
2. 前复权日 K（最多 800 根，约 2023-08 起）：腾讯行情
3. 实时快照（市值、换手）：腾讯批量报价
4. 季度财务（ROE/EP/BP/营收增速/利润增速/毛利率），带 NOTICE_DATE 公告日：东方财富数据中心

所有数据落盘到 data/factor_research/ 下，后续因子计算脚本直接复用缓存。
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

CACHE_DIR = Path(__file__).resolve().parent / "data" / "factor_research"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

KLINE_CACHE = CACHE_DIR / "kline_800.json"
FIN_CACHE = CACHE_DIR / "fundamentals.json"
UNIV_CACHE = CACHE_DIR / "universe.json"

OPEND_HOST = "127.0.0.1"
OPEND_PORT = 11111

KLINE_BARS = 800
TARGET_STOCKS = 1300

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Referer": "https://data.eastmoney.com/",
}


def http_json(url: str, timeout: float = 12.0, retries: int = 3) -> Any:
    last: Optional[Exception] = None
    for attempt in range(retries):
        try:
            with _OPENER.open(urllib.request.Request(url, headers=_HEADERS), timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", errors="ignore"))
        except Exception as exc:
            last = exc
            if attempt + 1 < retries:
                time.sleep(0.3 * (attempt + 1))
    raise RuntimeError("请求失败 {0}: {1}".format(url[:80], last))


def to_float(v: Any) -> Optional[float]:
    if v is None or v in ("", "-"):
        return None
    try:
        f = float(v)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


# ---------- 1. 股票列表 ----------

def fetch_universe() -> List[Dict[str, Any]]:
    from futu import Market, OpenQuoteContext, RET_OK, SecurityType  # type: ignore

    ctx = OpenQuoteContext(host=OPEND_HOST, port=OPEND_PORT)
    out: List[Dict[str, Any]] = []
    try:
        for mkt in (Market.SH, Market.SZ):
            ret, df = ctx.get_stock_basicinfo(mkt, SecurityType.STOCK)
            if ret != RET_OK or df is None or df.empty:
                continue
            for _, row in df.iterrows():
                std = str(row["code"] or "").strip()
                parts = std.split(".")
                if len(parts) != 2 or len(parts[1]) != 6 or not parts[1].isdigit():
                    continue
                code = parts[1]
                if not code.startswith(("60", "68", "00", "30")):
                    continue
                out.append(
                    {
                        "code": code,
                        "std_code": std,
                        "qq_sym": parts[0].lower() + code,
                        "name": str(row["name"] or "").strip(),
                        "listing_date": str(row.get("listing_date") or "")[:10],
                    }
                )
    finally:
        ctx.close()
    return out


def fetch_snapshot(universe: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """腾讯批量报价，取市值/换手/最新价。"""
    out: Dict[str, Dict[str, Any]] = {}
    chunks = [universe[i : i + 80] for i in range(0, len(universe), 80)]

    def one(chunk: List[Dict[str, Any]]) -> List[str]:
        q = ",".join(x["qq_sym"] for x in chunk)
        for attempt in range(3):
            try:
                with _OPENER.open(
                    urllib.request.Request("https://qt.gtimg.cn/q=" + q, headers=_HEADERS), timeout=10
                ) as r:
                    txt = r.read().decode("gbk", errors="ignore")
                return [ln.strip() for ln in txt.split(";") if "~" in ln]
            except Exception:
                time.sleep(0.2 * (attempt + 1))
        return []

    lines: List[str] = []
    with ThreadPoolExecutor(max_workers=12) as ex:
        for fut in as_completed([ex.submit(one, c) for c in chunks]):
            lines.extend(fut.result())

    by_sym = {x["qq_sym"]: x for x in universe}
    for line in lines:
        eq = line.find("=")
        if eq <= 2:
            continue
        sym = line[:eq].replace("v_", "").strip().lower()
        meta = by_sym.get(sym)
        if not meta:
            continue
        f = line[eq + 1 :].strip().strip('"').split("~")
        if len(f) < 50:
            continue
        out[meta["code"]] = {
            "price": to_float(f[3]),
            "turnover": to_float(f[38]),
            "amount_wan": to_float(f[37]),
            "float_mcap": to_float(f[44]),
            "total_mcap": to_float(f[45]),
            "pct": to_float(f[32]),
        }
    return out


# ---------- 2. K 线 ----------

def fetch_kline(sym: str) -> List[List[Any]]:
    url = "https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get?param={0},day,,,{1},qfq".format(
        sym, KLINE_BARS
    )
    try:
        d = http_json(url, timeout=12.0, retries=2)
        node = ((d or {}).get("data") or {}).get(sym) or {}
        raw = node.get("qfqday") or node.get("day") or []
        out = []
        for row in raw:
            if not isinstance(row, list) or len(row) < 6:
                continue
            o, c, h, l, v = (to_float(row[1]), to_float(row[2]), to_float(row[3]),
                             to_float(row[4]), to_float(row[5]))
            dt = str(row[0])[:10]
            if not dt or None in (o, c, h, l, v) or min(o, c, h, l) <= 0:
                continue
            out.append([dt, o, c, h, l, v])
        out.sort(key=lambda x: x[0])
        return out
    except Exception:
        return []


def sync_klines(universe: List[Dict[str, Any]]) -> Dict[str, List[List[Any]]]:
    cache: Dict[str, List[List[Any]]] = {}
    if KLINE_CACHE.is_file():
        try:
            cache = json.loads(KLINE_CACHE.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    todo = [u["qq_sym"] for u in universe if len(cache.get(u["qq_sym"]) or []) < 400]
    print("  待抓取 K 线: {0} 只（已有 {1}）".format(len(todo), len(cache)))
    if not todo:
        return cache

    done = 0
    with ThreadPoolExecutor(max_workers=16) as ex:
        futs = {ex.submit(fetch_kline, s): s for s in todo}
        for fut in as_completed(futs):
            sym = futs[fut]
            bars = fut.result()
            if len(bars) >= 400:
                cache[sym] = bars
            done += 1
            if done % 200 == 0:
                print("    {0}/{1}".format(done, len(todo)))
    return cache


# ---------- 3. 财务 ----------

FIN_REPORTS = [
    "2022-12-31", "2023-03-31", "2023-06-30", "2023-09-30", "2023-12-31",
    "2024-03-31", "2024-06-30", "2024-09-30", "2024-12-31",
    "2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31",
    "2026-03-31", "2026-06-30", "2026-09-30",
]

FIN_COLS = (
    "SECURITY_CODE,REPORTDATE,NOTICE_DATE,WEIGHTAVG_ROE,BPS,BASIC_EPS,"
    "TOTAL_OPERATE_INCOME,PARENT_NETPROFIT,XSMLL,YSTZ,SJLTZ,MGJYXJJE"
)


def fetch_fin_for_report(report_date: str) -> List[Dict[str, Any]]:
    flt = urllib.parse.quote("(REPORTDATE='{0}')".format(report_date), safe="()='")
    base = (
        "https://datacenter-web.eastmoney.com/api/data/v1/get"
        "?reportName=RPT_LICO_FN_CPD&columns=" + FIN_COLS +
        "&pageSize=500&pageNumber={0}&filter=" + flt + "&source=WEB&client=WEB"
    )
    rows: List[Dict[str, Any]] = []
    page = 1
    while page <= 14:
        try:
            d = http_json(base.format(page), timeout=15.0, retries=2)
        except Exception:
            break
        res = (d or {}).get("result") or {}
        batch = res.get("data") or []
        if not batch:
            break
        rows.extend(batch)
        if page >= int(res.get("pages") or 1):
            break
        page += 1
    return rows


def sync_fundamentals() -> Dict[str, List[Dict[str, Any]]]:
    cache: Dict[str, List[Dict[str, Any]]] = {}
    if FIN_CACHE.is_file():
        try:
            cache = json.loads(FIN_CACHE.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    print("  已有财务报告期: {0}".format(len(cache)))
    missing = [r for r in FIN_REPORTS if r not in cache]
    print("  待抓取报告期: {0}".format(len(missing)))
    if not missing:
        return cache

    def work(rd: str):
        return rd, fetch_fin_for_report(rd)

    with ThreadPoolExecutor(max_workers=4) as ex:
        for fut in as_completed([ex.submit(work, rd) for rd in missing]):
            rd, rows = fut.result()
            cache[rd] = rows
            print("    {0}: {1} 条".format(rd, len(rows)))
    return cache


# ---------- 主流程 ----------

def select_universe(universe: List[Dict[str, Any]], snap: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """按流通市值分层抽样，保留有流动性的标的，控制在大约 TARGET_STOCKS 只。"""
    pool = []
    for u in universe:
        s = snap.get(u["code"])
        if not s:
            continue
        fm = s.get("float_mcap")
        amt = s.get("amount_wan")
        if not fm or fm <= 0:
            continue
        if not amt or amt < 2000:  # 日成交额 < 2000 万剔除
            continue
        nm = (u["name"] or "").upper()
        if "ST" in nm or "退" in nm or nm.startswith(("N", "C")):
            continue
        pool.append({**u, "float_mcap_yi": fm, "amount_yi": amt / 10000.0})

    pool.sort(key=lambda x: x["float_mcap_yi"])
    if len(pool) <= TARGET_STOCKS:
        return pool
    step = len(pool) / float(TARGET_STOCKS)
    picked = [pool[int(i * step)] for i in range(TARGET_STOCKS)]
    seen, uniq = set(), []
    for p in picked:
        if p["code"] in seen:
            continue
        seen.add(p["code"])
        uniq.append(p)
    return uniq


def main() -> None:
    t0 = time.time()
    print("[1/4] 获取股票列表...")
    if UNIV_CACHE.is_file():
        universe = json.loads(UNIV_CACHE.read_text(encoding="utf-8"))
    else:
        universe = fetch_universe()
        UNIV_CACHE.write_text(json.dumps(universe, ensure_ascii=False), encoding="utf-8")
    print("  全 A 股 {0} 只".format(len(universe)))

    print("[2/4] 获取实时快照...")
    snap = fetch_snapshot(universe)
    print("  快照 {0} 只".format(len(snap)))
    (CACHE_DIR / "snapshot.json").write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")

    selected = select_universe(universe, snap)
    print("  分层抽样后研究池: {0} 只".format(len(selected)))
    for u in selected:
        s = snap.get(u["code"], {})
        u["float_mcap_yi"] = s.get("float_mcap")
        u["total_mcap_yi"] = s.get("total_mcap")

    print("[3/4] 抓取前复权日 K（最多 {0} 根）...".format(KLINE_BARS))
    klines = sync_klines(selected)
    KLINE_CACHE.write_text(json.dumps(klines, ensure_ascii=False), encoding="utf-8")
    lens = [len(v) for v in klines.values()]
    print("  完成 {0} 只，中位长度 {1}，最早日期 {2}".format(
        len(klines), int(sorted(lens)[len(lens) // 2]) if lens else 0,
        min((v[0][0] for v in klines.values() if v), default="—")))

    print("[4/4] 抓取季度财务...")
    fins = sync_fundamentals()
    FIN_CACHE.write_text(json.dumps(fins, ensure_ascii=False), encoding="utf-8")
    total = sum(len(v) for v in fins.values())
    print("  完成 {0} 个报告期，共 {1} 条记录".format(len(fins), total))

    meta = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "stocks": len(klines),
        "reports": len(fins),
        "elapsed_sec": round(time.time() - t0, 1),
    }
    (CACHE_DIR / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("全部完成，耗时 {0:.1f}s".format(time.time() - t0))


if __name__ == "__main__":
    main()
