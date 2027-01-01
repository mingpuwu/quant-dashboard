#!/usr/bin/env python3
"""沪深300 市场泡沫读数：达利欧六维框架的等权近似，不是桥水专有公式。

估值、国债收益率、两融个人投资者、沪深300股指期货来自 AKShare。
价格、成交量和两融余额用看板上已经同步的本地 CSV。
"""

from __future__ import annotations

import bisect
import csv
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("TQDM_DISABLE", "1")

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DASHBOARD_DATA_DIR", ROOT / "data"))
PANEL_PATH = DATA_DIR / "bubble_panel.json"
US_PANEL_PATH = DATA_DIR / "bubble_panel_us.json"
HS300_CSV = DATA_DIR / "SH.000300_daily.csv"
SENTIMENT_CSV = DATA_DIR / "sentiment_index_daily.csv"
MARGIN_CSV = DATA_DIR / "sentiment_margin_daily.csv"
IXIC_CSV = DATA_DIR / "US.IXIC_daily.csv"
WINDOW = "2016-01-01"
US_WINDOW = "2017-01-01"
HS300_CODE = "SH.000300"
HKQUANT = Path.home() / "anaconda3" / "envs" / "hkquant" / "python.exe"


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


def _day(value) -> str:
    text = str(value).strip()
    return text[:10] if text else ""


def read_csv(path: Path) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def asof_index(dates: list[str], day: str) -> int:
    return bisect.bisect_right(dates, day) - 1


def expanding_percentile(values: list[float | None]) -> list[float | None]:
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


def zone_of(score: float) -> str:
    if score < 20:
        return "冷"
    if score < 40:
        return "偏低"
    if score < 60:
        return "中性"
    if score < 80:
        return "偏热"
    return "泡沫"


def _us_spot() -> list[dict]:
    import akshare as ak

    df = ak.index_us_daily_sina(symbol=".INX")
    rows = []
    for _, row in df.iterrows():
        day = _day(row["date"])
        close = row["close"]
        volume = row.get("volume")
        if not day or close != close or not float(close) > 0:
            continue
        rows.append(
            {
                "time": day,
                "close": float(close),
                "volume": float(volume) if volume == volume and float(volume) > 0 else None,
            }
        )
    rows.sort(key=lambda item: item["time"])
    return rows


def _ixic_map() -> dict[str, float]:
    result = {}
    for row in read_csv(IXIC_CSV):
        day = _day(row.get("time", ""))
        close = row.get("close")
        if not day or close in ("", None):
            continue
        try:
            value = float(close)
        except ValueError:
            continue
        if value > 0:
            result[day] = value
    return result


def rolling_mean_skip(values: list[float | None], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    total = 0.0
    count = 0
    for i, value in enumerate(values):
        if value is not None:
            total += value
            count += 1
        if i >= n:
            old = values[i - n]
            if old is not None:
                total -= old
                count -= 1
        if i >= n - 1 and count >= n // 2:
            out[i] = total / max(count, 1)
    return out


def rolling_std_returns(closes: list[float], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(closes)
    rets: list[float | None] = [None]
    for i in range(1, len(closes)):
        if closes[i - 1] > 0:
            rets.append(closes[i] / closes[i - 1] - 1.0)
        else:
            rets.append(None)
    for i in range(n - 1, len(closes)):
        window = rets[i - n + 1 : i + 1]
        valid = [value for value in window if value is not None]
        if len(valid) < n * 3 // 4:
            continue
        mean = sum(valid) / len(valid)
        out[i] = (sum((value - mean) ** 2 for value in valid) / len(valid)) ** 0.5
    return out


def build_us(spot: list[dict], ixic: dict[str, float]) -> dict:
    dates = [row["time"] for row in spot]
    closes = [row["close"] for row in spot]
    volumes = [row["volume"] for row in spot]
    ma200 = rolling_mean(closes, 200)
    volume_mean = rolling_mean_skip(volumes, 20)
    std20 = rolling_std_returns(closes, 20)

    deviation_raw: list[float | None] = []
    trend_raw: list[float | None] = []
    ratio_raw: list[float | None] = []
    for i, day in enumerate(dates):
        if ma200[i] and closes[i]:
            deviation_raw.append(closes[i] / ma200[i] - 1.0)
        else:
            deviation_raw.append(None)
        if i >= 60 and closes[i - 60]:
            trend_raw.append(closes[i] / closes[i - 60] - 1.0)
        else:
            trend_raw.append(None)
        ixic_close = ixic.get(day)
        if ixic_close and closes[i]:
            ratio_raw.append(ixic_close / closes[i])
        else:
            ratio_raw.append(None)

    in_window = [day >= US_WINDOW for day in dates]
    deviation_pct = expanding_percentile([v if f else None for f, v in zip(in_window, deviation_raw)])
    trend_pct = expanding_percentile([v if f else None for f, v in zip(in_window, trend_raw)])
    volume_pct = expanding_percentile([v if f else None for f, v in zip(in_window, volume_mean)])
    ratio_pct = expanding_percentile([v if f else None for f, v in zip(in_window, ratio_raw)])
    vol_pct = expanding_percentile([v if f else None for f, v in zip(in_window, std20)])

    series = []
    for i, day in enumerate(dates):
        sentiment = (
            (trend_pct[i] + volume_pct[i]) / 2.0
            if trend_pct[i] is not None and volume_pct[i] is not None
            else None
        )
        parts = [deviation_pct[i], sentiment, ratio_pct[i], vol_pct[i]]
        if any(part is None for part in parts):
            continue
        score = sum(parts) / len(parts)
        series.append(
            {
                "date": day,
                "score": round(score, 1),
                "deviation": round(parts[0], 1),
                "sentiment": round(parts[1], 1),
                "growth": round(parts[2], 1),
                "volatility": round(parts[3], 1),
                "dev_pct": round(deviation_raw[i] * 100.0, 2),
                "ret60_pct": round(trend_raw[i] * 100.0, 2),
                "ratio": round(ratio_raw[i], 2),
                "vol_pct_raw": round(std20[i] * 100.0, 2) if std20[i] is not None else None,
            }
        )
    if len(series) < 24:
        raise RuntimeError("美股有效样本不足，无法形成泡沫读数")
    return {"dates": dates, "series": series}


def panel_from_us(result: dict) -> dict:
    series = result["series"]
    monthly = []
    seen = set()
    for point in series:
        key = point["date"][:7]
        if key in seen:
            monthly[-1] = point
        else:
            seen.add(key)
            monthly.append(point)
    if monthly[-1]["date"] != series[-1]["date"]:
        monthly.append(series[-1])
    latest = series[-1]
    prev = series[-2]
    gauges = [
        {
            "key": "deviation",
            "name": "偏离",
            "score": latest["deviation"],
            "detail": "收盘价较200日均线 %s%%" % latest["dev_pct"],
            "note": "价格越远离200日线，越透支长期趋势",
        },
        {
            "key": "sentiment",
            "name": "情绪",
            "score": latest["sentiment"],
            "detail": "60日涨幅 %s%% · 动量与20日均量分位的平均" % latest["ret60_pct"],
            "note": "只用标普500价格和成交，不含杠杆",
        },
        {
            "key": "growth",
            "name": "成长溢价",
            "score": latest["growth"],
            "detail": "纳指/标普比值 %s" % latest["ratio"],
            "note": "比值越高，成长与科技风格投机越热",
        },
        {
            "key": "volatility",
            "name": "波动",
            "score": latest["volatility"],
            "detail": "20日收益率标准差 %s%%" % latest["vol_pct_raw"],
            "note": "波动放大常伴随泡沫后期不稳",
        },
    ]
    return {
        "asof": latest["date"],
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "score": latest["score"],
        "delta": round(latest["score"] - prev["score"], 1),
        "zone": zone_of(latest["score"]),
        "window_start": series[0]["date"],
        "samples": len(series),
        "gauges": gauges,
        "series": [
            {
                "date": point["date"],
                "score": point["score"],
                "deviation": point["deviation"],
                "sentiment": point["sentiment"],
                "growth": point["growth"],
                "volatility": point["volatility"],
            }
            for point in monthly
        ],
        "note": (
            "免费公开源没有美股指数市盈率，估值维度缺失。用价格偏离、情绪、成长溢价、波动四项"
            "在 %s 以来自身历史分位的等权近似，不是桥水专有公式。标普500日线来自新浪，纳指用本地已同步日线。"
        )
        % series[0]["date"],
    }


def write_us_panel() -> None:
    """美股面板是独立步骤：取数失败只跳过，不影响沪深300面板。"""
    try:
        spot = _us_spot()
        ixic = _ixic_map()
        if len(spot) < 250:
            print("美股泡沫读数：标普500样本不足（%d 条），跳过" % len(spot), file=sys.stderr)
            return
        if len(ixic) < 250:
            print("美股泡沫读数：纳指本地日线不足（%d 条），请先同步全球指数" % len(ixic), file=sys.stderr)
            return
        result = build_us(spot, ixic)
        panel = panel_from_us(result)
        US_PANEL_PATH.write_text(json.dumps(panel, ensure_ascii=False), encoding="utf-8")
        sign = "+" if panel["delta"] > 0 else ""
        print(
            "美股泡沫读数 %s  %.1f  %s  较上日 %s%.1f  样本 %d  窗 %s"
            % (panel["asof"], panel["score"], panel["zone"], sign, panel["delta"], panel["samples"], panel["window_start"])
        )
        for gauge in panel["gauges"]:
            print("  %-6s %5.1f  %s" % (gauge["name"], gauge["score"], gauge["detail"]))
        print("已写入 %s" % US_PANEL_PATH.name)
    except Exception as exc:
        print("美股泡沫读数失败，不影响沪深300面板：{0}".format(exc), file=sys.stderr)


def load_spot() -> list[dict]:
    rows = []
    for row in read_csv(SENTIMENT_CSV):
        if row.get("code") != HS300_CODE:
            continue
        day = _day(row.get("time", ""))
        if not day:
            continue
        rows.append(
            {
                "time": day,
                "close": float(row["close"]),
                "activity": float(row.get("turnover") or 0),
            }
        )
    if rows:
        rows.sort(key=lambda item: item["time"])
        return rows
    for row in read_csv(HS300_CSV):
        day = _day(row.get("time", ""))
        if not day:
            continue
        rows.append(
            {
                "time": day,
                "close": float(row["close"]),
                "activity": float(row.get("volume") or 0),
            }
        )
    rows.sort(key=lambda item: item["time"])
    return rows


def load_margin() -> tuple[list[str], list[float]]:
    rows = []
    for row in read_csv(MARGIN_CSV):
        day = _day(row.get("date", ""))
        if day and row.get("rzrqye") not in ("", None):
            rows.append((day, float(row["rzrqye"])))
    rows.sort()
    return [item[0] for item in rows], [item[1] for item in rows]


def fetch_remote() -> dict:
    import akshare as ak

    pe = ak.stock_index_pe_lg(symbol="沪深300")
    pe_rows = []
    for _, row in pe.iterrows():
        day = _day(row["日期"])
        value = row["滚动市盈率"]
        if day and value == value:
            pe_rows.append((day, float(value)))
    pe_rows.sort()

    bond = ak.bond_zh_us_yield_em(start_date="20100101")
    bond_rows = []
    for _, row in bond.iterrows():
        day = _day(row["日期"])
        value = row["中国国债收益率10年"]
        if day and value == value:
            bond_rows.append((day, float(value)))
    bond_rows.sort()

    accounts = ak.stock_margin_account_info()
    acct_rows = []
    for _, row in accounts.iterrows():
        day = _day(row["日期"])
        value = row["个人投资者数量"]
        if day and value == value:
            acct_rows.append((day, float(value)))
    acct_rows.sort()

    futures = ak.futures_main_sina(symbol="IF0", start_date="20150101", end_date="20991231")
    fut_rows = []
    for _, row in futures.iterrows():
        day = _day(row["日期"])
        value = row["收盘价"]
        if day and value == value and float(value) > 0:
            fut_rows.append((day, float(value)))
    fut_rows.sort()
    return {
        "pe": pe_rows,
        "bond": bond_rows,
        "accounts": acct_rows,
        "futures": fut_rows,
    }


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


def build(spot: list[dict], margin: tuple[list[str], list[float]], remote: dict) -> dict:
    dates = [row["time"] for row in spot]
    closes = [row["close"] for row in spot]
    activity = [row["activity"] for row in spot]
    margin_dates, margin_values = margin
    pe_dates = [item[0] for item in remote["pe"]]
    pe_values = [item[1] for item in remote["pe"]]
    bond_dates = [item[0] for item in remote["bond"]]
    bond_values = [item[1] for item in remote["bond"]]
    acct_dates = [item[0] for item in remote["accounts"]]
    acct_values = [item[1] for item in remote["accounts"]]
    fut_map = {item[0]: item[1] for item in remote["futures"]}

    volume_mean = rolling_mean(activity, 20)
    basis_raw: list[float | None] = []
    basis_window: list[float] = []
    trend_raw: list[float | None] = []
    valuation_raw: list[float | None] = []
    erp_raw: list[float | None] = []
    newcomers_raw: list[float | None] = []
    leverage_raw: list[float | None] = []

    for i, day in enumerate(dates):
        if i >= 60 and closes[i - 60]:
            trend_raw.append(closes[i] / closes[i - 60] - 1.0)
        else:
            trend_raw.append(None)

        pe_i = asof_index(pe_dates, day)
        bond_i = asof_index(bond_dates, day)
        pe = pe_values[pe_i] if pe_i >= 0 else None
        bond = bond_values[bond_i] if bond_i >= 0 else None
        valuation_raw.append(pe)
        if pe and pe > 0 and bond is not None:
            erp_raw.append(1.0 / pe - bond / 100.0)
        else:
            erp_raw.append(None)

        acct_i = asof_index(acct_dates, day)
        year_ago = (datetime.fromisoformat(day) - timedelta(days=365)).date().isoformat()
        prev_i = asof_index(acct_dates, year_ago)
        if acct_i >= 0 and prev_i >= 0 and acct_dates[acct_i] > year_ago:
            newcomers_raw.append(acct_values[acct_i] - acct_values[prev_i])
        else:
            newcomers_raw.append(None)

        margin_i = asof_index(margin_dates, day)
        if margin_i >= 60 and margin_values[margin_i - 60]:
            leverage_raw.append(margin_values[margin_i] / margin_values[margin_i - 60] - 1.0)
        else:
            leverage_raw.append(None)

        fut = fut_map.get(day)
        if fut and closes[i]:
            basis_window.append(fut / closes[i] - 1.0)
        if len(basis_window) >= 20:
            basis_raw.append(sum(basis_window[-20:]) / 20.0)
        else:
            basis_raw.append(None)

    in_window = [day >= WINDOW for day in dates]
    trend_pct = expanding_percentile([value if flag else None for flag, value in zip(in_window, trend_raw)])
    volume_pct = expanding_percentile([value if flag else None for flag, value in zip(in_window, volume_mean)])
    valuation_pct = expanding_percentile([value if flag else None for flag, value in zip(in_window, valuation_raw)])
    unsustain_pct = expanding_percentile([(-value if value is not None else None) if flag else None for flag, value in zip(in_window, erp_raw)])
    newcomers_pct = expanding_percentile([value if flag else None for flag, value in zip(in_window, newcomers_raw)])
    leverage_pct = expanding_percentile([value if flag else None for flag, value in zip(in_window, leverage_raw)])
    basis_pct = expanding_percentile([value if flag else None for flag, value in zip(in_window, basis_raw)])

    series = []
    for i, day in enumerate(dates):
        parts = [
            valuation_pct[i],
            unsustain_pct[i],
            newcomers_pct[i],
            None if trend_pct[i] is None or volume_pct[i] is None else (trend_pct[i] + volume_pct[i]) / 2.0,
            leverage_pct[i],
            basis_pct[i],
        ]
        if any(part is None for part in parts):
            continue
        score = sum(parts) / len(parts)
        series.append(
            {
                "date": day,
                "score": round(score, 1),
                "valuation": round(parts[0], 1),
                "unsustainable": round(parts[1], 1),
                "newcomers": round(parts[2], 1),
                "sentiment": round(parts[3], 1),
                "leverage": round(parts[4], 1),
                "basis": round(parts[5], 1),
                "pe": round(valuation_raw[i], 2) if valuation_raw[i] is not None else None,
                "erp_pct": round(erp_raw[i] * 100.0, 2) if erp_raw[i] is not None else None,
                "new_wan": round(newcomers_raw[i], 2) if newcomers_raw[i] is not None else None,
                "lev_pct": round(leverage_raw[i] * 100.0, 2) if leverage_raw[i] is not None else None,
                "basis_pct": round(basis_raw[i] * 100.0, 2) if basis_raw[i] is not None else None,
            }
        )
    if len(series) < 24:
        raise RuntimeError("有效样本不足，无法形成泡沫读数")
    return {"dates": dates, "series": series}


def panel_from(result: dict) -> dict:
    series = result["series"]
    # 月频足够看周期，最新一天单独保留
    monthly = []
    seen = set()
    for point in series:
        key = point["date"][:7]
        if key in seen:
            monthly[-1] = point
        else:
            seen.add(key)
            monthly.append(point)
    if monthly[-1]["date"] != series[-1]["date"]:
        monthly.append(series[-1])
    latest = series[-1]
    prev = series[-2]
    gauges = [
        {
            "key": "valuation",
            "name": "估值",
            "score": latest["valuation"],
            "detail": "滚动市盈率 %s" % latest["pe"],
            "note": "沪深300滚动市盈率，越高越贵",
        },
        {
            "key": "unsustainable",
            "name": "透支",
            "score": latest["unsustainable"],
            "detail": "盈利收益率减10年国债 %s%%" % latest["erp_pct"],
            "note": "溢价越低，价格越在透支债券替代",
        },
        {
            "key": "newcomers",
            "name": "新买家",
            "score": latest["newcomers"],
            "detail": "两融个人投资者12个月增量 %s 万" % latest["new_wan"],
            "note": "东财全市场新开户停在2023-08，改用仍在更新的两融个人投资者",
        },
        {
            "key": "sentiment",
            "name": "情绪",
            "score": latest["sentiment"],
            "detail": "60日涨跌幅分位与20日均量分位的平均",
            "note": "只用沪深300价格和成交，不含杠杆",
        },
        {
            "key": "leverage",
            "name": "杠杆",
            "score": latest["leverage"],
            "detail": "两融余额60日变化 %s%%" % latest["lev_pct"],
            "note": "全市场两融余额，取不晚于指数日的最新值",
        },
        {
            "key": "basis",
            "name": "远期投机",
            "score": latest["basis"],
            "detail": "IF主力相对沪深300的20日均基差 %s%%" % latest["basis_pct"],
            "note": "升水更高表示期货端更贵；A股股指期货长期贴水，读的是相对历史的位置",
        },
    ]
    return {
        "asof": latest["date"],
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "score": latest["score"],
        "delta": round(latest["score"] - prev["score"], 1),
        "zone": zone_of(latest["score"]),
        "window_start": series[0]["date"],
        "samples": len(series),
        "gauges": gauges,
        "series": [
            {
                "date": point["date"],
                "score": point["score"],
                "valuation": point["valuation"],
                "unsustainable": point["unsustainable"],
                "newcomers": point["newcomers"],
                "sentiment": point["sentiment"],
                "leverage": point["leverage"],
                "basis": point["basis"],
            }
            for point in monthly
        ],
        "note": (
            "这是达利欧公开六维框架的等权近似，用各分项在 %s 以来自身历史上的分位合成，"
            "不是桥水的专有权重。对象是沪深300代表的A股市场。"
        )
        % series[0]["date"],
    }


def main() -> int:
    _ensure_akshare()
    spot = load_spot()
    if len(spot) < 200:
        print("沪深300日线不足。请先同步全球指数或情绪页。", file=sys.stderr)
        return 1
    margin = load_margin()
    if len(margin[0]) < 200:
        print("两融余额不足。请先在市场页同步一次情绪数据。", file=sys.stderr)
        return 1
    print("拉取 AKShare：市盈率、10年国债、两融投资者、IF主力…")
    remote = fetch_remote()
    print(
        "  PE %d  国债 %d  投资者 %d  IF %d"
        % (len(remote["pe"]), len(remote["bond"]), len(remote["accounts"]), len(remote["futures"]))
    )
    result = build(spot, margin, remote)
    panel = panel_from(result)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PANEL_PATH.write_text(json.dumps(panel, ensure_ascii=False), encoding="utf-8")
    sign = "+" if panel["delta"] > 0 else ""
    print(
        "泡沫读数 %s  %.1f  %s  较上日 %s%.1f  样本 %d  窗 %s"
        % (panel["asof"], panel["score"], panel["zone"], sign, panel["delta"], panel["samples"], panel["window_start"])
    )
    for gauge in panel["gauges"]:
        print("  %-6s %5.1f  %s" % (gauge["name"], gauge["score"], gauge["detail"]))
    print("已写入 %s" % PANEL_PATH.name)
    write_us_panel()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
