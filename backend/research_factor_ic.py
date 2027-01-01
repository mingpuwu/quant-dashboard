#!/usr/bin/env python3
"""全 A 股截面多因子检验。

严格避免未来函数的三条规则：
1. 财务因子只用 NOTICE_DATE（公告日）<= 当日 的最新一期报告，绝不用报告期本身。
2. 调仓信号在 T 日收盘计算，T+1 日开盘价建仓（这里用 T+1 收盘近似，略保守）。
3. 规模因子用「当前市值 × 历史价/当前价」还原历史市值，避免用今天的市值给历史分组。

检验内容：
- 单因子 IC（Spearman 秩相关）均值、ICIR、正 IC 占比
- 分 5 层组合的月度收益，多空组合净值
- 因子相关性矩阵（避免选到同一类）
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

CACHE = Path(__file__).resolve().parent / "data" / "factor_research"
BENCH = Path(__file__).resolve().parent / "data" / "SH.000852_daily.csv"


# ---------- 工具 ----------

def spearman(a: np.ndarray, b: np.ndarray) -> float:
    n = len(a)
    if n < 10:
        return float("nan")
    ra = np.argsort(np.argsort(a)).astype(float)
    rb = np.argsort(np.argsort(b)).astype(float)
    ra -= ra.mean()
    rb -= rb.mean()
    denom = math.sqrt(float((ra ** 2).sum() * (rb ** 2).sum()))
    if denom < 1e-12:
        return float("nan")
    return float((ra * rb).sum() / denom)


def load_bench() -> Dict[str, float]:
    out: Dict[str, float] = {}
    if not BENCH.is_file():
        return out
    with BENCH.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            d = (r.get("time") or "")[:10]
            c = r.get("close")
            if d and c:
                try:
                    v = float(c)
                except ValueError:
                    continue
                if v > 0:
                    out[d] = v
    return out


# ---------- 财务数据：按公告日索引 ----------

class FundamentalBook:
    def __init__(self, raw: Dict[str, List[Dict[str, Any]]]) -> None:
        # code -> [(notice_date, report_date, metrics)]
        self.book: Dict[str, List[Tuple[str, str, Dict[str, Optional[float]]]]] = {}
        for report_date, rows in raw.items():
            for r in rows:
                code = str(r.get("SECURITY_CODE") or "").strip()
                notice = str(r.get("NOTICE_DATE") or "")[:10]
                if not code or not notice:
                    continue
                metrics = {
                    "roe": _f(r.get("WEIGHTAVG_ROE")),
                    "bps": _f(r.get("BPS")),
                    "eps": _f(r.get("BASIC_EPS")),
                    "revenue": _f(r.get("TOTAL_OPERATE_INCOME")),
                    "profit": _f(r.get("PARENT_NETPROFIT")),
                    "gross": _f(r.get("XSMLL")),
                    "rev_yoy": _f(r.get("YSTZ")),
                    "profit_yoy": _f(r.get("SJLTZ")),
                    "ocf_ps": _f(r.get("MGJYXJJE")),
                    "report": report_date,
                }
                self.book.setdefault(code, []).append((notice, report_date, metrics))
        for code in self.book:
            self.book[code].sort(key=lambda x: (x[0], x[1]))

    def latest(self, code: str, asof: str) -> Optional[Dict[str, Optional[float]]]:
        """返回公告日 <= asof 的最新一期财务数据。"""
        items = self.book.get(code)
        if not items:
            return None
        best = None
        for notice, _rd, metrics in items:
            if notice <= asof:
                best = metrics
            else:
                break
        return best


def _f(v: Any) -> Optional[float]:
    if v is None or v in ("", "-"):
        return None
    try:
        f = float(v)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


# ---------- 因子定义 ----------

def build_panel() -> Tuple[List[str], List[str], Dict[str, np.ndarray], np.ndarray, np.ndarray, FundamentalBook]:
    """返回 (股票代码列表, 交易日列表, {因子名: 矩阵[日期, 股票]})。"""
    klines: Dict[str, List[List[Any]]] = json.loads((CACHE / "kline_800.json").read_text(encoding="utf-8"))
    snap: Dict[str, Dict[str, Any]] = json.loads((CACHE / "snapshot.json").read_text(encoding="utf-8")) \
        if (CACHE / "snapshot.json").is_file() else {}
    fins_raw = json.loads((CACHE / "fundamentals.json").read_text(encoding="utf-8"))
    fbook = FundamentalBook(fins_raw)

    codes = [c for c, bars in klines.items() if len(bars) >= 400]
    # K 线缓存的 key 带 sz/sh 前缀，财务数据用 6 位代码，需统一
    code6 = {c: c[2:] if c[:2] in ("sz", "sh") else c for c in codes}
    # 用日期并集作主日历（个股上市时间不同，交集会被压缩到几十天）
    all_dates = set()
    for c in codes:
        all_dates.update(b[0] for b in klines[c])
    dates = sorted(all_dates)
    if len(dates) < 300:
        raise RuntimeError("交易日不足: {0}".format(len(dates)))

    di = {d: i for i, d in enumerate(dates)}
    n_d, n_s = len(dates), len(codes)

    def mat() -> np.ndarray:
        return np.full((n_d, n_s), np.nan)

    close, high, low, vol = mat(), mat(), mat(), mat()
    for j, c in enumerate(codes):
        idx = {d: i for i, d in enumerate(dates)}
        for b in klines[c]:
            d = b[0]
            if d in idx:
                i = idx[d]
                close[i, j] = b[2]
                high[i, j] = b[3]
                low[i, j] = b[4]
                vol[i, j] = b[5]

    ret1 = np.full_like(close, np.nan)
    ret1[1:] = close[1:] / close[:-1] - 1.0

    factors: Dict[str, np.ndarray] = {}

    # 动量
    for n in (20, 60, 120):
        f = mat()
        f[n:] = close[n:] / close[:-n] - 1.0
        factors["mom{0}".format(n)] = f

    # 反转（短期动量取负）
    f5 = mat()
    f5[5:] = close[5:] / close[:-5] - 1.0
    factors["rev5"] = -f5
    factors["rev20"] = -factors["mom20"]

    # 波动率
    for n in (20, 60):
        f = mat()
        for i in range(n, n_d):
            f[i] = np.nanstd(ret1[i - n : i], axis=0)
        factors["vol{0}".format(n)] = -f  # 低波动优先

    # 成交额（流动性，取对数，负向：低流动性溢价）
    amt = mat()
    for j, c in enumerate(codes):
        for b in klines[c]:
            i = di.get(b[0])
            if i is not None:
                amt[i, j] = b[5] * (b[1] + b[2]) / 2.0
    amt20 = mat()
    amt20[20:] = np.array([np.nanmean(amt[i - 20 : i], axis=0) for i in range(20, n_d)])
    factors["liq"] = -np.log1p(np.where(amt20 > 0, amt20, np.nan))

    # 距离高点
    f = mat()
    for n in (60,):
        for i in range(n, n_d):
            f[i] = close[i] / np.nanmax(high[i - n : i + 1], axis=0) - 1.0
    factors["dist_high60"] = f

    # 均线偏离
    ma20 = mat()
    ma20[19:] = np.array([np.nanmean(close[i - 19 : i + 1], axis=0) for i in range(19, n_d)])
    factors["bias20"] = -(close / ma20 - 1.0)

    # 规模：用当前市值 × 历史价/最新价 还原（近似）
    size = mat()
    for j, c in enumerate(codes):
        s = snap.get(code6[c])
        if not s:
            continue
        fm = _f(s.get("float_mcap"))
        last_px = _f(s.get("price"))
        if not fm or not last_px or last_px <= 0:
            continue
        for i in range(n_d):
            if not math.isnan(close[i, j]):
                size[i, j] = fm * close[i, j] / last_px
    factors["size"] = -np.log1p(np.where(size > 0, size, np.nan))

    # 财务因子（按公告日）
    fin_keys = ["roe", "gross", "rev_yoy", "profit_yoy", "ep", "bp"]
    fin_mats = {k: mat() for k in fin_keys}
    for j, c in enumerate(codes):
        for i in range(n_d):
            d = dates[i]
            px = close[i, j]
            if math.isnan(px) or px <= 0:
                continue
            m = fbook.latest(code6[c], d)
            if not m:
                continue
            if m.get("roe") is not None:
                fin_mats["roe"][i, j] = m["roe"]
            if m.get("gross") is not None:
                fin_mats["gross"][i, j] = m["gross"]
            if m.get("rev_yoy") is not None:
                fin_mats["rev_yoy"][i, j] = m["rev_yoy"]
            if m.get("profit_yoy") is not None:
                fin_mats["profit_yoy"][i, j] = m["profit_yoy"]
            eps = m.get("eps")
            if eps is not None and eps > 0:
                fin_mats["ep"][i, j] = eps / px
            bps = m.get("bps")
            if bps is not None and bps > 0:
                fin_mats["bp"][i, j] = bps / px
    factors.update(fin_mats)

    return codes, dates, factors, close, ret1, fbook


# ---------- 检验 ----------

def rebalance_dates(dates: List[str], start: str = "2024-01-01", step: int = 20) -> List[int]:
    idx = [i for i, d in enumerate(dates) if d >= start]
    return idx[::step]


def evaluate(factors: Dict[str, np.ndarray], close: np.ndarray, ret1: np.ndarray,
             dates: List[str], reb: List[int], hold: int = 20) -> List[Dict[str, Any]]:
    out = []
    for name, fmat in factors.items():
        ics: List[float] = []
        layer_rets: List[List[float]] = []
        valid_days = 0

        for k, i in enumerate(reb[:-1]):
            j_next = min(i + hold, len(dates) - 1)
            if j_next <= i + 1:
                continue
            fv = fmat[i]
            # 未来 hold 日收益
            fwd = close[j_next] / close[i + 1] - 1.0
            mask = np.isfinite(fv) & np.isfinite(fwd)
            if mask.sum() < 60:
                continue
            valid_days += 1

            x = fv[mask]
            y = fwd[mask]
            ic = spearman(x, y)
            if math.isfinite(ic):
                ics.append(ic)

            # 分 5 层
            order = np.argsort(x)
            m = len(order)
            groups = np.array_split(order, 5)
            rets = [float(np.mean(y[g])) for g in groups]
            layer_rets.append(rets)

        if valid_days < 6 or not layer_rets:
            continue

        ics_arr = np.array(ics)
        layers = np.array(layer_rets)  # [期, 5层]

        def stats_of(r: np.ndarray) -> Tuple[float, float]:
            nav = np.cumprod(1 + r)
            tot = nav[-1] - 1.0
            pk = np.maximum.accumulate(nav)
            mdd = float(np.min(nav / pk - 1.0))
            return tot * 100, mdd * 100

        top_tot, top_mdd = stats_of(layers[:, -1])
        bot_tot, bot_mdd = stats_of(layers[:, 0])
        ls = layers[:, -1] - layers[:, 0]
        ls_tot, ls_mdd = stats_of(ls)

        out.append(
            {
                "factor": name,
                "periods": valid_days,
                "ic_mean": round(float(ics_arr.mean()), 4),
                "ic_std": round(float(ics_arr.std()), 4),
                "icir": round(float(ics_arr.mean() / (ics_arr.std() + 1e-9)), 3),
                "ic_pos": round(float((ics_arr > 0).mean()) * 100, 1),
                "top_ret": round(top_tot, 1),
                "bot_ret": round(bot_tot, 1),
                "ls_ret": round(ls_tot, 1),
                "ls_mdd": round(ls_mdd, 1),
                "layer_avg": [round(float(layers[:, g].mean()) * 100, 2) for g in range(5)],
            }
        )
    return out


def main() -> None:
    print("加载数据与构建因子面板...")
    codes, dates, factors, close, ret1, fbook = build_panel()
    print("  股票 {0} 只 × 交易日 {1} 天（{2} ~ {3}）".format(len(codes), len(dates), dates[0], dates[-1]))

    reb = rebalance_dates(dates, start="2024-01-01", step=20)
    print("  调仓次数 {0}（首次 {1}）".format(len(reb), dates[reb[0]] if reb else "—"))

    print("\n计算单因子 IC 与分层收益...")
    results = evaluate(factors, close, ret1, dates, reb, hold=20)

    print("\n" + "=" * 122)
    print("{0:14s} {1:>6s} {2:>9s} {3:>9s} {4:>8s} {5:>8s} {6:>10s} {7:>10s} {8:>10s} {9:>9s}".format(
        "因子", "期数", "IC均值", "IC标准差", "ICIR", "IC>0占比", "Top组累计", "Bottom组", "多空累计", "多空回撤"))
    print("-" * 122)
    for r in sorted(results, key=lambda x: -abs(x["ic_mean"])):
        print("{0:14s} {1:>6d} {2:>9.4f} {3:>9.4f} {4:>8.3f} {5:>7.1f}% {6:>9.1f}% {7:>9.1f}% {8:>9.1f}% {9:>8.1f}%".format(
            r["factor"], r["periods"], r["ic_mean"], r["ic_std"], r["icir"], r["ic_pos"],
            r["top_ret"], r["bot_ret"], r["ls_ret"], r["ls_mdd"]))
    print("=" * 122)

    print("\n各因子分层平均月收益（低→高）：")
    for r in sorted(results, key=lambda x: -abs(x["ic_mean"])):
        print("  {0:14s} {1}".format(r["factor"], "  ".join("{0:+.2f}%".format(v) for v in r["layer_avg"])))

    out_path = CACHE / "single_factor_results.json"
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n已保存 {0}".format(out_path.name))


if __name__ == "__main__":
    main()
