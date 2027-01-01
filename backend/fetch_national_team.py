#!/usr/bin/env python3
"""国家队宽基 ETF 持仓份额 vs 中证500。

校准值：半年报、年报「前十名基金份额持有人」里点名的
中央汇金投资、中央汇金资产管理、中国证券金融，份额按报告期末做阶梯。
报告期之间持仓保持不变。

最后一个报告日之后标为未校准：
持有比例不低于 50% 的基金，把之后的总份额增减全部记到国家队；
其余基金按最后一次报告的持有比例，随总份额同比例变化。
沪市总份额用交易所每日公布数。深市历史只公布当前规模，季报之间按期末份额线性填充。
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DASHBOARD_DATA_DIR", ROOT / "data"))
CACHE_PATH = DATA_DIR / "national_team_cache.json"
SHARE_CSV = DATA_DIR / "national_team_shares.csv"
INDEX_CSV = DATA_DIR / "national_team_csi500.csv"
PANEL_PATH = DATA_DIR / "national_team_panel.json"
PARSER_VERSION = 4
CHART_START = "2023-09-01"
FIRST_PERIOD = "2023-06-30"
LAST_PERIOD = "2026-06-30"
DOMINANT_RATIO = 0.50
WORKERS = 3

# 普通宽基。增强、红利、低波不放进来。名称以公告为准，对不上再跳过。
CANDIDATES = [
    ("510300", "SH"),
    ("510310", "SH"),
    ("510330", "SH"),
    ("159919", "SZ"),
    ("159673", "SZ"),
    ("510050", "SH"),
    ("510100", "SH"),
    ("510180", "SH"),
    ("510500", "SH"),
    ("512500", "SH"),
    ("510580", "SH"),
    ("159922", "SZ"),
    ("159820", "SZ"),
    ("512100", "SH"),
    ("159845", "SZ"),
    ("159633", "SZ"),
    ("512050", "SH"),
    ("563360", "SH"),
    ("563220", "SH"),
    ("560610", "SH"),
    ("560530", "SH"),
    ("560510", "SH"),
    ("159361", "SZ"),
    ("159338", "SZ"),
    ("159352", "SZ"),
    ("159351", "SZ"),
    ("159353", "SZ"),
]

SKIP_NAME = ("增强", "红利", "低波", "龙头", "指增")
UA = "Mozilla/5.0"
NUM_RE = re.compile(
    r"(?<![\d,.])((?:\d\s?){1,3}(?:,(?:\d\s?){3})+\.(?:\d\s?){2}|(?:\d\s?){7,}\.(?:\d\s?){2})(?!\d)"
)
_DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_RATE_LOCK = threading.Lock()
_HTTP_SLOTS = threading.Semaphore(2)
_NEXT_AT = 0.0


def http_bytes(url: str, referer: str, timeout: int = 60) -> bytes:
    global _NEXT_AT
    last = None
    for attempt in range(5):
        with _RATE_LOCK:
            wait = _NEXT_AT - time.time()
            _NEXT_AT = max(time.time(), _NEXT_AT) + 0.35
        if wait > 0:
            time.sleep(wait)
        try:
            with _HTTP_SLOTS:
                req = urllib.request.Request(
                    url,
                    headers={"User-Agent": UA, "Referer": referer},
                )
                # 国内公告站优先直连，连接失败时使用系统网络设置重试。
                open_url = _DIRECT.open if attempt % 2 == 0 else urllib.request.urlopen
                with open_url(req, timeout=min(timeout, 12) if attempt == 0 else timeout) as resp:
                    raw = resp.read()
            if not raw:
                raise RuntimeError("empty body")
            return raw
        except Exception as exc:
            last = exc
            if attempt < 4:
                time.sleep(min(12, 1.5 * (2 ** attempt)))
    raise RuntimeError(str(last))


def http_text(url: str, referer: str, timeout: int = 50) -> str:
    return http_bytes(url, referer, timeout).decode("utf-8", "replace")


def classify_holder(before: str) -> str:
    compact = re.sub(r"\s+", "", before)
    if "中央汇金资产管理" in compact:
        return "中央汇金资产管理有限责任公司"
    if "中央汇金投资" in compact:
        return "中央汇金投资有限责任公司"
    if "中国证券金融" in compact:
        return "中国证券金融股份有限公司"
    return ""


def normalize_text(text: str) -> str:
    return text.replace("\u3000", " ")


def parse_holders(text: str):
    """返回持有人份额（份）。正文里没有前十名表时返回 None。"""
    text = normalize_text(text)
    if "持有人名称" not in text or "持有份额" not in text:
        return None
    found = {}
    matches = [
        match
        for match in NUM_RE.finditer(text)
        if "持有份额" in text[max(0, match.start() - 1600) : match.start()]
        or "持有人名称" in text[max(0, match.start() - 1600) : match.start()]
    ]
    for index, match in enumerate(matches):
        left = matches[index - 1].end() if index else max(0, match.start() - 140)
        segment = text[left : match.start()]
        if len(segment) > 140:
            segment = segment[-140:]
        label = classify_holder(segment)
        if not label:
            continue
        shares = float(re.sub(r"\s+", "", match.group(1)).replace(",", ""))
        zone = text[max(0, match.start() - 1600) : match.start()]
        header = zone[zone.rfind("持有份额") :] if "持有份额" in zone else zone
        if "万份" in header[:24]:
            shares *= 10000.0
        if shares < 1_000_000:
            continue
        found[(label, int(round(shares)))] = int(round(shares))
    out = {}
    for (label, _shares), shares in found.items():
        out[label] = out.get(label, 0) + shares
    return out


def list_reports(code: str) -> list:
    rows = []
    for page in range(1, 8):
        url = (
            "https://api.fund.eastmoney.com/f10/JJGG?fundcode=%s&pageIndex=%s&pageSize=20&type=3"
            % (code, page)
        )
        try:
            payload = json.loads(http_text(url, "https://fundf10.eastmoney.com/"))
        except Exception as exc:
            print("  公告列表失败", code, exc)
            break
        batch = payload.get("Data") or []
        if not batch:
            break
        rows.extend(batch)
        # 公告按披露时间倒序排列，更早披露的报告不会落在展示窗口内。
        oldest = str(batch[-1].get("PUBLISHDATEDesc") or "")[:10]
        if len(batch) < 20 or (re.fullmatch(r"\d{4}-\d{2}-\d{2}", oldest) and oldest < FIRST_PERIOD):
            break
    return rows


def period_of(title: str) -> str:
    if any(word in title for word in ("摘要", "季度")):
        return ""
    match = re.search(r"(20\d{2})年(中期报告|年度报告)", title)
    if not match:
        return ""
    year, kind = match.group(1), match.group(2)
    period = "%s-06-30" % year if kind == "中期报告" else "%s-12-31" % year
    if period < FIRST_PERIOD or period > LAST_PERIOD:
        return ""
    return period


def choose_reports(rows: list) -> tuple:
    """同一报告期若有修订稿，留披露更晚的那一份。返回 (name, {period: row})。"""
    name = ""
    chosen = {}
    for row in rows:
        title = str(row.get("TITLE") or "")
        period = period_of(title)
        if not period:
            continue
        short = str(row.get("ShortTitle") or "")
        if short:
            name = short
        prev = chosen.get(period)
        publish = str(row.get("PUBLISHDATEDesc") or "")
        if prev is None or publish >= str(prev.get("PUBLISHDATEDesc") or ""):
            chosen[period] = row
    return name, chosen


def load_report_text(art_code: str) -> str:
    url = "https://pdf.dfcfw.com/pdf/H2_%s_1.pdf" % art_code
    raw = http_bytes(url, "https://data.eastmoney.com/")
    reader = PdfReader(io.BytesIO(raw))
    pages = reader.pages
    chunks = []
    for index in range(len(pages) - 1, -1, -1):
        chunks.append(pages[index].extract_text() or "")
        blob = "\n".join(reversed(chunks))
        if "持有人名称" in blob and "持有份额" in blob:
            if index > 0:
                blob = (pages[index - 1].extract_text() or "") + "\n" + blob
            return blob
    return "\n".join(reversed(chunks))


def load_cache() -> dict:
    if not CACHE_PATH.exists():
        return {"version": PARSER_VERSION, "reports": {}}
    try:
        data = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"version": PARSER_VERSION, "reports": {}}
    if data.get("version") != PARSER_VERSION:
        return {"version": PARSER_VERSION, "reports": {}}
    data.setdefault("reports", {})
    return data


def save_cache(cache: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temp = CACHE_PATH.with_suffix(".json.tmp")
    temp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    temp.replace(CACHE_PATH)


def fetch_one_report(code: str, period: str, row: dict, cache: dict, lock: threading.Lock) -> dict:
    art = str(row.get("ID") or "")
    publish = str(row.get("PUBLISHDATEDesc") or "")
    with lock:
        cached = cache["reports"].get(art)
    if cached and "saw_table" in cached:
        return cached
    text = load_report_text(art)
    holders = parse_holders(text)
    if holders is None:
        print("  未找到持有人表", code, period, art)
        item = {
            "code": code,
            "period": period,
            "art_code": art,
            "publish": publish,
            "saw_table": False,
            "holders": {},
            "nt_shares": None,
        }
        with lock:
            cache["reports"][art] = item
            save_cache(cache)
        return item
    item = {
        "code": code,
        "period": period,
        "art_code": art,
        "publish": publish,
        "saw_table": True,
        "holders": holders,
        "nt_shares": int(sum(holders.values())),
    }
    with lock:
        cache["reports"][art] = item
        save_cache(cache)
    return item


def collect_fund(code: str, market: str, cache: dict, lock: threading.Lock) -> dict:
    rows = list_reports(code)
    name, chosen = choose_reports(rows)
    # 公告列表可能只返回前几页，保留已解析的历史报告，避免漏掉已知持仓。
    with lock:
        for item in cache["reports"].values():
            period = item.get("period") or ""
            if item.get("code") != code or not FIRST_PERIOD <= period <= LAST_PERIOD:
                continue
            if (item.get("publish") or "") > (chosen.get(period, {}).get("PUBLISHDATEDesc") or ""):
                chosen[period] = {"ID": item["art_code"], "PUBLISHDATEDesc": item["publish"]}
    if any(word in name for word in SKIP_NAME):
        print("跳过非普通宽基", code, name)
        return {"code": code, "market": market, "name": name, "anchors": [], "skip": True}
    anchors = []
    jobs = sorted(chosen.items())
    for period, row in jobs:
        try:
            item = fetch_one_report(code, period, row, cache, lock)
        except Exception as exc:
            print("  报告失败", code, period, exc)
            continue
        if not item.get("saw_table"):
            continue
        anchors.append(
            {
                "period": period,
                "publish": item.get("publish") or "",
                "art_code": item.get("art_code") or "",
                "nt_shares": int(item.get("nt_shares") or 0),
                "holders": item.get("holders") or {},
            }
        )
    anchors.sort(key=lambda x: x["period"])
    kept = [a for a in anchors if a["nt_shares"] > 0]
    print(
        "%s %s 报告 %d 份，有国家队 %d 份%s"
        % (
            code,
            name or "-",
            len(anchors),
            len(kept),
            "" if not kept else "，最近 %s %.2f亿份" % (kept[-1]["period"], kept[-1]["nt_shares"] / 1e8),
        )
    )
    return {"code": code, "market": market, "name": name or code, "anchors": anchors, "skip": not kept}


def assert_known_anchor(fund: dict) -> None:
    if fund["code"] != "510300":
        return
    hit = [a for a in fund["anchors"] if a["period"] == "2025-12-31"]
    if not hit:
        raise SystemExit("510300 的 2025 年报没有解析出持有人，停止以免画出错误曲线")
    yi = hit[0]["nt_shares"] / 1e8
    print("校验 510300 2025-12-31 国家队 %.2f 亿份 %s" % (yi, hit[0]["holders"]))
    if not 700 <= yi <= 770:
        raise SystemExit("510300 2025 年报份额 %.2f 亿份，与已知的约 735 亿份不符" % yi)


def read_index() -> list:
    if not INDEX_CSV.exists():
        return []
    bars = []
    with INDEX_CSV.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("date") and row.get("close"):
                bars.append({"date": row["date"][:10], "close": float(row["close"])})
    bars.sort(key=lambda item: item["date"])
    return bars


def write_index(bars: list) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with INDEX_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["date", "close"])
        writer.writeheader()
        for bar in bars:
            writer.writerow({"date": bar["date"], "close": bar["close"]})


def fetch_index() -> list:
    """中证500日线走富途。东财行情接口在批量下载公告后容易被断开。"""
    from futu import AuType, KLType, OpenQuoteContext, RET_OK

    cached = read_index()
    today = datetime.now().strftime("%Y-%m-%d")
    start = cached[-1]["date"] if cached else CHART_START
    fetched = []
    if not cached or cached[-1]["date"] <= today or cached[0]["date"] > CHART_START:
        ctx = OpenQuoteContext(host="127.0.0.1", port=11111)
        page_key = None
        try:
            while True:
                ret, data, page_key = ctx.request_history_kline(
                    "SH.000905",
                    start=start,
                    end=today,
                    ktype=KLType.K_DAY,
                    autype=AuType.NONE,
                    max_count=1000,
                    page_req_key=page_key,
                )
                if ret != RET_OK:
                    raise RuntimeError(str(data))
                if data is not None and len(data):
                    for _, row in data.iterrows():
                        fetched.append({"date": str(row["time_key"])[:10], "close": float(row["close"])})
                if page_key is None:
                    break
        finally:
            ctx.close()
    merged = {bar["date"]: bar for bar in cached}
    for bar in fetched:
        merged[bar["date"]] = bar
    bars = [merged[key] for key in sorted(merged) if key >= CHART_START]
    if len(bars) < 100:
        raise SystemExit("中证500日线过短: %d" % len(bars))
    write_index(bars)
    print("中证500 %s → %s 共 %d 根，最新 %.2f" % (bars[0]["date"], bars[-1]["date"], len(bars), bars[-1]["close"]))
    return bars


def load_shares() -> dict:
    found = {}
    if not SHARE_CSV.exists():
        return found
    with SHARE_CSV.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            found.setdefault(row["date"], {})[row["code"]] = int(float(row["shares"]))
    return found


def save_shares(found: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with SHARE_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["date", "code", "shares"])
        writer.writeheader()
        for day in sorted(found):
            for code in sorted(found[day]):
                writer.writerow({"date": day, "code": code, "shares": found[day][code]})


def sse_shares(day: str) -> dict:
    query = urllib.parse.urlencode(
        {
            "sqlId": "COMMON_SSE_ZQPZ_ETFZL_XXPL_ETFGM_SEARCH_L",
            "STAT_DATE": day,
            "pageHelp.pageSize": "2000",
            "pageHelp.pageNo": "1",
        }
    )
    payload = json.loads(http_text("https://query.sse.com.cn/commonQuery.do?" + query, "https://www.sse.com.cn/"))
    out = {}
    for row in payload.get("result") or []:
        code = str(row.get("SEC_CODE") or "")
        raw = str(row.get("TOT_VOL") or "").replace(",", "")
        if code and raw:
            out[code] = int(round(float(raw) * 10000))
    return out


GMBD_RE = re.compile(
    r"<td>(\d{4}-\d{2}-\d{2})</td><td[^>]*>[\d,.\-]*</td><td[^>]*>[\d,.\-]*</td><td[^>]*>([\d,.]+)</td>"
)


def quarter_shares(code: str) -> list:
    """深市基金季报期末份额，单位份。深交所页面只给当前规模，不给历史。"""
    url = "https://fundf10.eastmoney.com/FundArchivesDatas.aspx?type=gmbd&code=%s" % code
    text = http_text(url, "https://fundf10.eastmoney.com/")
    points = []
    for day, raw in GMBD_RE.findall(text):
        points.append((day, int(round(float(raw.replace(",", "")) * 1e8))))
    points.sort()
    return points


def interpolate_shares(points: list, day: str) -> int:
    if not points:
        raise ValueError("empty")
    if day <= points[0][0]:
        return points[0][1]
    if day >= points[-1][0]:
        return points[-1][1]
    for (left_day, left_value), (right_day, right_value) in zip(points, points[1:]):
        if left_day <= day <= right_day:
            span = (datetime.strptime(right_day, "%Y-%m-%d") - datetime.strptime(left_day, "%Y-%m-%d")).days
            moved = (datetime.strptime(day, "%Y-%m-%d") - datetime.strptime(left_day, "%Y-%m-%d")).days
            if span <= 0:
                return left_value
            return int(round(left_value + (right_value - left_value) * moved / float(span)))
    return points[-1][1]


def szse_shares(code: str, day: str):
    query = urllib.parse.urlencode(
        {
            "SHOWTYPE": "JSON",
            "CATALOGID": "1945",
            "TABKEY": "tab1",
            "txtStart": day,
            "txtEnd": day,
            "txtQueryKeyAndJC": code,
            "PAGENO": "1",
        }
    )
    payload = json.loads(http_text("https://www.szse.cn/api/report/ShowReport/data?" + query, "https://www.szse.cn/"))
    for row in (payload[0].get("data") or []) if payload else []:
        text = row.get("sys_key") or ""
        if code not in text:
            continue
        raw = str(row.get("dqgm") or "").replace(",", "")
        if raw:
            return int(round(float(raw) * 10000))
    return None


def floor_share(shares: dict, code: str, day: str):
    days = [item for item in shares if item <= day and code in shares[item]]
    if not days:
        return None, None
    found = max(days)
    return found, shares[found][code]


def ensure_shares(funds: list, bars: list, shares: dict) -> None:
    sh_codes = [fund["code"] for fund in funds if fund["market"] == "SH"]
    sz_codes = [fund["code"] for fund in funds if fund["market"] == "SZ"]
    dates = set()
    for fund in funds:
        if not fund["anchors"]:
            continue
        dates.add(fund["anchors"][-1]["period"])
    if dates:
        first_tail = min(dates)
        for bar in bars:
            if bar["date"] >= first_tail:
                dates.add(bar["date"])
    sh_days = sorted(day for day in dates if any(code not in shares.get(day, {}) for code in sh_codes))
    print("补交易所份额：沪市 %d 天，深市基金 %d 只" % (len(sh_days), len(sz_codes)))
    for index, day in enumerate(sh_days, 1):
        try:
            got = sse_shares(day)
        except Exception as exc:
            print("  沪市份额失败", day, exc)
            continue
        bucket = shares.setdefault(day, {})
        for code in sh_codes:
            if code in got:
                bucket[code] = got[code]
        if index % 20 == 0:
            print("  沪市", index, "/", len(sh_days))
            save_shares(shares)
        time.sleep(0.05)
    # 深交所披露接口不随日期变化，历史改用季报期末份额，季报之间线性填充。
    latest_day = bars[-1]["date"] if bars else ""
    for code in sz_codes:
        try:
            points = quarter_shares(code)
        except Exception as exc:
            print("  深市季报份额失败", code, exc)
            continue
        if latest_day and (not points or latest_day > points[-1][0]):
            try:
                current = szse_shares(code, latest_day)
            except Exception as exc:
                print("  深市当前份额失败", code, exc)
                current = None
            # 最近披露请求失败时，不用旧季报覆盖本地已获取的当日份额。
            current = current or shares.get(latest_day, {}).get(code)
            if current:
                points.append((latest_day, current))
        if not points:
            continue
        for day in sorted(dates):
            shares.setdefault(day, {})[code] = interpolate_shares(points, day)
        print("  深市", code, "季报点", len(points), "锚点附近 %.2f 亿份" % (interpolate_shares(points, min(dates)) / 1e8))
    save_shares(shares)


def estimate_shares(nt_shares: int, total_anchor: int, total_now: int) -> int:
    if total_anchor <= 0 or total_now < 0:
        return nt_shares
    ratio = nt_shares / float(total_anchor)
    if ratio >= DOMINANT_RATIO:
        value = nt_shares + (total_now - total_anchor)
    else:
        value = nt_shares * (total_now / float(total_anchor))
    value = min(max(0, value), total_now)
    return int(round(value))


def build_series(funds: list, bars: list, shares: dict) -> tuple:
    points = []
    methods = []
    for bar in bars:
        day = bar["date"]
        total = 0.0
        calibrated = True
        missing = False
        for fund in funds:
            anchors = fund["anchors"]
            prev = None
            for anchor in anchors:
                if anchor["period"] <= day:
                    prev = anchor
            if prev is None:
                continue
            if day <= anchors[-1]["period"]:
                total += prev["nt_shares"]
                continue
            calibrated = False
            base_day, base_total = floor_share(shares, fund["code"], prev["period"])
            now_day, now_total = floor_share(shares, fund["code"], day)
            if base_total is None or now_total is None or base_day is None or now_day is None:
                total += prev["nt_shares"]
                missing = True
                continue
            base_gap = (datetime.strptime(prev["period"], "%Y-%m-%d") - datetime.strptime(base_day, "%Y-%m-%d")).days
            now_gap = (datetime.strptime(day, "%Y-%m-%d") - datetime.strptime(now_day, "%Y-%m-%d")).days
            if base_gap > 10 or now_gap > 5:
                total += prev["nt_shares"]
                missing = True
                continue
            total += estimate_shares(prev["nt_shares"], base_total, now_total)
        points.append(
            {
                "date": day,
                "csi500": round(bar["close"], 2),
                "nt_yi": round(total / 1e8, 2),
                "calibrated": calibrated and not missing,
            }
        )
        if not calibrated:
            methods.append(day)
    return points, (methods[0] if methods else "")


def fund_public(fund: dict, shares: dict) -> dict:
    last = fund["anchors"][-1]
    base_day, base_total = floor_share(shares, fund["code"], last["period"])
    ratio = None
    if base_total:
        ratio = round(last["nt_shares"] / float(base_total), 4)
    return {
        "code": fund["code"],
        "name": fund["name"],
        "market": fund["market"],
        "last_period": last["period"],
        "last_publish": last["publish"],
        "last_nt_yi": round(last["nt_shares"] / 1e8, 2),
        "last_ratio": ratio,
        "extend": "份额增减全计" if (ratio or 0) >= DOMINANT_RATIO else "按持有比例",
        "anchors": [
            {
                "period": anchor["period"],
                "publish": anchor["publish"],
                "nt_yi": round(anchor["nt_shares"] / 1e8, 2),
                "holders": [
                    {"name": name, "yi": round(shares_ / 1e8, 2)}
                    for name, shares_ in sorted(anchor["holders"].items(), key=lambda item: -item[1])
                ],
            }
            for anchor in fund["anchors"]
            if anchor["nt_shares"] > 0 or anchor["period"] >= FIRST_PERIOD
        ],
    }


def main() -> None:
    global CANDIDATES
    if len(sys.argv) > 1:
        want = set(sys.argv[1:])
        CANDIDATES = [item for item in CANDIDATES if item[0] in want]
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    cache = load_cache()
    lock = threading.Lock()
    funds = []
    first = collect_fund("510300", "SH", cache, lock)
    assert_known_anchor(first)
    if not first.get("skip"):
        funds.append(first)
    rest = [item for item in CANDIDATES if item[0] != "510300"]

    def _pull(item):
        code, market = item
        try:
            return collect_fund(code, market, cache, lock)
        except Exception as exc:
            print("基金失败", code, exc)
            return None

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for fund in pool.map(_pull, rest):
            if fund and not fund.get("skip"):
                funds.append(fund)
    if not funds:
        raise SystemExit("没有解析到任何国家队持仓")
    bars = fetch_index()
    shares = load_shares()
    ensure_shares(funds, bars, shares)
    series, uncal_from = build_series(funds, bars, shares)
    public_funds = [fund_public(fund, shares) for fund in funds]
    public_funds.sort(key=lambda item: -item["last_nt_yi"])
    latest = series[-1]
    calibrated = [point for point in series if point["calibrated"]]
    panel = {
        "asof": latest["date"],
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "chart_start": CHART_START,
        "uncalibrated_from": uncal_from,
        "latest_nt_yi": latest["nt_yi"],
        "latest_csi500": latest["csi500"],
        "last_calibrated": calibrated[-1] if calibrated else None,
        "dominant_ratio": DOMINANT_RATIO,
        "basket": public_funds,
        "series": series,
        "note": (
            "国家队只计半年报和年报前十名持有人中的中央汇金投资、中央汇金资产管理、中国证券金融。"
            "前十名之外的持仓报告不披露。报告期之间按上一次报告原样延伸。"
            "最后一个报告日之后为未校准：当时持有比例达到 50% 的，其后总份额增减全部计入；"
            "不到 50% 的，按该比例随总份额变化。"
            "沪市总份额用交易所每日公布数。深市历史接口只有当前规模，季报之间用期末份额线性填充，"
            "最近交易日用交易所当前规模。"
        ),
    }
    PANEL_PATH.write_text(json.dumps(panel, ensure_ascii=False), encoding="utf-8")
    print(
        "写出 %s，篮子 %d 只，最新 %s 国家队 %.2f 亿份，中证500 %.2f，未校准自 %s"
        % (PANEL_PATH.name, len(public_funds), latest["date"], latest["nt_yi"], latest["csi500"], uncal_from or "无")
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
