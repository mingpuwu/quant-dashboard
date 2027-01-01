#!/usr/bin/env python3
"""全球国债利率与通胀率：8 个主要经济体的 10 年期国债收益率和 CPI 同比。

数据源（均为免费公开接口）：
- 国债收益率：中美来自东财中美国债收益率（akshare，日频，覆盖更长）；
  日本/韩国/德国/法国/英国/意大利来自新浪全球国债日线（约近 3–4 年）。
  FRED 在国内网络常超时，仅作可选回退。
- CPI 同比：美国为国家 CPI 同比（akshare 金十）；中国统计局（akshare）；
  日本/英国国家 CPI（akshare 金十）；韩国 OECD 国家 CPI（月频）；
  德国/法国/意大利 Eurostat HICP（月频）。

面板写入 data/global_macro_panel.json。部分来源失败时保留其余数据；
完全取不到且没有历史面板时才报错退出。
"""

from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

os.environ.setdefault("TQDM_DISABLE", "1")

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DASHBOARD_DATA_DIR", ROOT / "data"))
PANEL_PATH = DATA_DIR / "global_macro_panel.json"
HKQUANT = Path.home() / "anaconda3" / "envs" / "hkquant" / "python.exe"
START = "2019-01"
FRED_TIMEOUT_SEC = 8

HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"}

# 名称, 收益率来源, CPI 来源
# 收益率：em:zh_us / sina:SYMBOL / fred:SERIES_ID
COUNTRIES = [
    ("美国", "em:us", "ak:us"),
    ("日本", "sina:JP10YT", "ak:japan"),
    ("韩国", "sina:KR10YT", "oecd:KOR"),
    ("中国", "em:cn", "ak:china"),
    ("德国", "sina:DE10YT", "eurostat:DE"),
    ("法国", "sina:FR10YT", "eurostat:FR"),
    ("英国", "sina:GB10YT", "ak:uk"),
    ("意大利", "sina:IT10YT", "eurostat:IT"),
]

# FRED 回退（国内常超时；仅在主源失败时短超时尝试）
FRED_YIELD_FALLBACK = {
    "美国": "DGS10",
    "日本": "IRLTLT01JPM156N",
    "韩国": "IRLTLT01KRM156N",
    "德国": "IRLTLT01DEM156N",
    "法国": "IRLTLT01FRM156N",
    "英国": "IRLTLT01GBM156N",
    "意大利": "IRLTLT01ITM156N",
}


def _ensure_akshare() -> None:
    try:
        import akshare  # noqa: F401
        return
    except Exception:
        pass
    if HKQUANT.exists() and Path(sys.executable).resolve() != HKQUANT.resolve():
        proc = subprocess.run([str(HKQUANT), str(Path(__file__).resolve())])
        raise SystemExit(proc.returncode)
    raise SystemExit("需要已安装 akshare 的 Python（本机使用 anaconda envs/hkquant）")


def _http_get(url: str, timeout: float = 60) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", errors="replace")


def _parse_float(text):
    token = str(text).strip()
    if not token:
        return None
    try:
        value = float(token)
    except ValueError:
        match = re.match(r"[-+]?\d+(\.\d+)?", token)
        value = float(match.group(0)) if match else None
    if value is None or math.isnan(value) or math.isinf(value):
        return None
    return value


def fetch_fred(series_id: str, timeout: float = FRED_TIMEOUT_SEC) -> list[tuple[str, float]]:
    text = _http_get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + series_id, timeout=timeout)
    rows = []
    for row in csv.reader(io.StringIO(text)):
        if len(row) < 2 or row[0] == "DATE" or row[1] in ("", "."):
            continue
        value = _parse_float(row[1])
        if value is not None:
            rows.append((row[0].strip(), value))
    rows.sort()
    return rows


def fetch_sina_yield(symbol: str) -> list[tuple[str, float]]:
    text = _http_get("https://bond.finance.sina.com.cn/hq/gb/daily?symbol=" + symbol, timeout=20)
    payload = json.loads(text)
    rows = []
    for item in (payload.get("result") or {}).get("data") or []:
        day = str(item.get("d") or "").strip()[:10]
        value = _parse_float(item.get("c"))
        if day and value is not None:
            rows.append((day, value))
    rows.sort()
    return rows


def fetch_em_zh_us_yields() -> dict[str, list[tuple[str, float]]]:
    """一次拉取中美 10 年期国债收益率。"""
    import akshare as ak

    df = ak.bond_zh_us_yield_em(start_date=START.replace("-", "") + "01")
    out: dict[str, list[tuple[str, float]]] = {"中国": [], "美国": []}
    for _, row in df.iterrows():
        day = str(row["日期"]).strip()[:10]
        if not day:
            continue
        cn = _parse_float(row.get("中国国债收益率10年"))
        us = _parse_float(row.get("美国国债收益率10年"))
        if cn is not None:
            out["中国"].append((day, cn))
        if us is not None:
            out["美国"].append((day, us))
    for name in out:
        out[name].sort()
    return out


def fetch_oecd_cpi(country: str) -> list[tuple[str, float]]:
    url = (
        "https://sdmx.oecd.org/public/rest/v1/data/"
        "OECD.SDD.TPS,DSD_PRICES@DF_PRICES_ALL,1.0/"
        "{0}.M.N.CPI.PA._T.N.GY/all?format=csv".format(country)
    )
    text = _http_get(url)
    rows = []
    for row in csv.DictReader(io.StringIO(text)):
        day = (row.get("TIME_PERIOD") or "").strip()
        value = _parse_float(row.get("OBS_VALUE"))
        if day and value is not None:
            rows.append((day, value))
    rows.sort()
    return rows


def fetch_eurostat() -> dict[str, list[tuple[str, float]]]:
    url = (
        "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
        "prc_hicp_manr?format=JSON&freq=M&unit=RCH_A&coicop=CP00&geo=DE&geo=FR&geo=IT"
    )
    data = json.loads(_http_get(url))
    dim_ids = data["id"]
    sizes = data["size"]
    labels = {
        name: {index: label for label, index in data["dimension"][name]["category"]["index"].items()}
        for name in dim_ids
    }
    geo_pos = dim_ids.index("geo")
    time_pos = dim_ids.index("time")
    result: dict[str, list[tuple[str, float]]] = {}
    for key, raw in data.get("value", {}).items():
        if raw is None:
            continue
        if ":" in str(key):
            coords = [int(part) for part in str(key).split(":")]
        else:
            flat = int(key)
            coords = []
            remainder = flat
            for size in reversed(sizes):
                coords.append(remainder % size)
                remainder //= size
            coords.reverse()
        value = _parse_float(raw)
        if value is None:
            continue
        geo = labels["geo"][coords[geo_pos]]
        day = labels["time"][coords[time_pos]]
        result.setdefault(geo, []).append((day, value))
    for rows in result.values():
        rows.sort()
    return result


def fetch_ak_cpi(kind: str) -> list[tuple[str, float]]:
    import akshare as ak

    if kind == "china":
        df = ak.macro_china_cpi()
        rows = []
        for _, row in df.iterrows():
            month = str(row["月份"]).strip()
            match = re.match(r"(\d{4})年(\d{1,2})月", month)
            value = _parse_float(row.get("全国-同比增长"))
            if match and value is not None:
                rows.append(("%s-%s" % (match.group(1), match.group(2).zfill(2)), value))
    elif kind == "us":
        df = ak.macro_usa_cpi_yoy()
        rows = []
        for _, row in df.iterrows():
            day = str(row.get("时间") or "").strip()[:10]
            value = _parse_float(row.get("现值"))
            if day and value is not None:
                rows.append((day[:7], value))
    else:
        func = {"japan": ak.macro_japan_cpi_yoy, "uk": ak.macro_uk_cpi_yoy}[kind]
        df = func()
        rows = []
        for _, row in df.iterrows():
            month = str(row["时间"]).strip()
            match = re.match(r"(\d{4})年(\d{1,2})月", month)
            value = _parse_float(row.get("现值"))
            if match and value is not None:
                rows.append(("%s-%s" % (match.group(1), match.group(2).zfill(2)), value))
    rows.sort()
    return rows


def monthly_last(rows: list[tuple[str, float]]) -> list[tuple[str, float]]:
    out = []
    for day, value in rows:
        key = day[:7]
        if out and out[-1][0][:7] == key:
            out[-1] = (day, value)
        else:
            out.append((day, value))
    return out


def aligned(dates: list[str], series_map: dict[str, list[tuple[str, float]]]) -> list[list]:
    index = {day: i for i, day in enumerate(dates)}
    columns = []
    for name in sorted(series_map):
        values = [None] * len(dates)
        for day, value in series_map[name]:
            pos = index.get(day)
            if pos is not None:
                values[pos] = value
        columns.append((name, values))
    return columns


def fetch_country_yield(name: str, source: str, em_cache: dict | None) -> list[tuple[str, float]]:
    if source.startswith("em:"):
        cache = em_cache if em_cache is not None else fetch_em_zh_us_yields()
        key = "中国" if source.endswith(":cn") else "美国"
        rows = list(cache.get(key) or [])
    elif source.startswith("sina:"):
        rows = fetch_sina_yield(source.split(":", 1)[1])
    elif source.startswith("fred:"):
        rows = fetch_fred(source.split(":", 1)[1])
    else:
        rows = []
    rows = [item for item in rows if item[0] >= START]
    if rows:
        return rows

    fred_id = FRED_YIELD_FALLBACK.get(name)
    if not fred_id:
        return []
    try:
        rows = fetch_fred(fred_id, timeout=FRED_TIMEOUT_SEC)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError("主源无数据且 FRED 回退失败: %s" % exc) from exc
    return [item for item in rows if item[0] >= START]


def main() -> int:
    _ensure_akshare()
    errors = []

    yields: dict[str, list[tuple[str, float]]] = {}
    em_cache = None
    need_em = any(source.startswith("em:") for _name, source, _cpi in COUNTRIES)
    if need_em:
        try:
            em_cache = fetch_em_zh_us_yields()
        except Exception as exc:
            errors.append("东财中美国债失败: %s" % exc)
            em_cache = {}

    for name, yield_source, _cpi in COUNTRIES:
        try:
            rows = fetch_country_yield(name, yield_source, em_cache)
            if rows:
                yields[name] = monthly_last(rows)
            else:
                errors.append("%s 收益率无数据" % name)
        except Exception as exc:
            errors.append("%s 收益率失败: %s" % (name, exc))
    print("国债收益率：%s" % ("、".join(yields) or "无"))

    cpi: dict[str, list[tuple[str, float]]] = {}
    eurostat = None
    for name, _yield_source, source in COUNTRIES:
        try:
            if source.startswith("oecd:"):
                rows = fetch_oecd_cpi(source.split(":", 1)[1])
            elif source.startswith("eurostat:"):
                if eurostat is None:
                    eurostat = fetch_eurostat()
                rows = eurostat.get(source.split(":", 1)[1], [])
            elif source.startswith("ak:"):
                rows = fetch_ak_cpi(source.split(":", 1)[1])
            else:
                rows = []
            rows = [item for item in rows if item[0] >= START]
            if rows:
                cpi[name] = rows
            else:
                errors.append("%s 通胀率无数据" % name)
        except Exception as exc:
            errors.append("%s 通胀率失败: %s" % (name, exc))
    print("通胀率：%s" % ("、".join(cpi) or "无"))

    if not yields and not cpi:
        print("全部数据源失败，未生成面板")
        for message in errors:
            print("  " + message)
        if PANEL_PATH.is_file():
            print("保留旧面板 %s" % PANEL_PATH.name)
            return 0
        return 1
    for message in errors:
        print("警告：%s" % message)

    yield_dates = sorted({day for rows in yields.values() for day, _v in rows})
    cpi_dates = sorted({day for rows in cpi.values() for day, _v in rows})
    yield_columns = aligned(yield_dates, yields)
    cpi_columns = aligned(cpi_dates, cpi)

    latest = []
    for name, _yield_source, _cpi in COUNTRIES:
        entry = {"name": name}
        if name in yields:
            day, value = yields[name][-1]
            entry["yield"] = round(value, 2)
            entry["yield_date"] = day
        if name in cpi:
            day, value = cpi[name][-1]
            entry["cpi"] = round(value, 2)
            entry["cpi_date"] = day
        latest.append(entry)

    all_days = sorted(set(yield_dates) | set(cpi_dates))
    panel = {
        "asof": all_days[-1] if all_days else "",
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "yield": {
            "dates": yield_dates,
            "series": {name: values for name, values in yield_columns},
        },
        "cpi": {
            "dates": cpi_dates,
            "series": {name: values for name, values in cpi_columns},
        },
        "latest": latest,
        "note": (
            "国债收益率：中美10年期来自东财中美国债收益率（日频，取月末值）；"
            "日本/韩国/德国/法国/英国/意大利来自新浪全球国债日线（覆盖约近3–4年，取月末值）。"
            "通胀率：美国为国家 CPI 同比（金十），中国为统计局 CPI 同比，日本/英国为国家 CPI 同比（金十），"
            "韩国为 OECD 国家 CPI 同比，德国/法国/意大利为 Eurostat HICP 同比。"
            "本页为历史统计描述，不构成投资建议。"
        ),
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PANEL_PATH.write_text(json.dumps(panel, ensure_ascii=False), encoding="utf-8")
    print("已写入 %s（截至 %s）" % (PANEL_PATH.name, panel["asof"]))
    for item in latest:
        print(
            "  %-4s 国债 %s%%（%s）  CPI %s%%（%s）"
            % (
                item["name"],
                item.get("yield", "—"),
                item.get("yield_date", "—"),
                item.get("cpi", "—"),
                item.get("cpi_date", "—"),
            )
        )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
