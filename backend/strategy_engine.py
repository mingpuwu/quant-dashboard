#!/usr/bin/env python3
"""聚宽风格简化回测引擎（本地日线数据）。

供 strategy_runner.py 在子进程里调用：
- 数据：smallcap_kline_cache.json（小盘股日线）+ 本地指数 CSV（中证1000/沪深300/中证500/恒生/纳指）。
- 时序：每个交易日收盘后调用 handle_data，期间下的委托在次日开盘撮合，避免未来函数。
- 规则：A 股 100 股整数倍、T+1、一字涨跌停不成交、佣金/印花税/过户费/滑点按下方常量。
"""
from __future__ import annotations

import bisect
import csv
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

BACKEND = Path(__file__).resolve().parent
DATA_DIR = BACKEND / "data"
STOCK_CACHE = DATA_DIR / "smallcap_kline_cache.json"
UNIVERSE_CACHE = DATA_DIR / "smallcap_universe_cache.json"
INDEX_FILES = (
    ("SH.000852", "中证1000", DATA_DIR / "SH.000852_daily.csv"),
    ("SH.000300", "沪深300", DATA_DIR / "SH.000300_daily.csv"),
    ("SH.000905", "中证500", DATA_DIR / "SH.000905_daily.csv"),
    ("HK.HSI", "恒生指数", DATA_DIR / "HK.HSI_daily.csv"),
    ("US.IXIC", "纳斯达克", DATA_DIR / "US.IXIC_daily.csv"),
)
INDEX_NAMES = {item[0]: item[1] for item in INDEX_FILES}
DEFAULT_BENCHMARK = "SH.000852"

COMMISSION_RATE = 0.00025
COMMISSION_MIN = 5.0
STAMP_TAX_RATE = 0.0005
TRANSFER_RATE = 0.00001
SLIPPAGE = 0.0005
LOT = 100
MAX_LOGS = 400
FIELDS = ("open", "close", "high", "low", "volume")


class StrategyError(Exception):
    """策略执行期错误（含发生日期与可选 traceback）。"""

    def __init__(self, message: str, traceback_text: str = "", day: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.traceback = traceback_text
        self.day = day


class Series:
    """单标的日线序列，便于按日期或下标切片。"""

    __slots__ = ("dates", "idx", "open", "close", "high", "low", "volume")

    def __init__(self, rows: List[Tuple[str, float, float, float, float, float]]) -> None:
        self.dates = [r[0] for r in rows]
        self.idx = {d: i for i, d in enumerate(self.dates)}
        self.open = np.array([r[1] for r in rows], dtype=float)
        self.close = np.array([r[2] for r in rows], dtype=float)
        self.high = np.array([r[3] for r in rows], dtype=float)
        self.low = np.array([r[4] for r in rows], dtype=float)
        self.volume = np.array([r[5] for r in rows], dtype=float)

    def __len__(self) -> int:
        return len(self.dates)

    def bar(self, day: str) -> Optional[Tuple[float, float, float, float, float]]:
        k = self.idx.get(day)
        if k is None:
            return None
        return (
            float(self.open[k]),
            float(self.close[k]),
            float(self.high[k]),
            float(self.low[k]),
            float(self.volume[k]),
        )

    def prev_close(self, day: str) -> Optional[float]:
        k = self.idx.get(day)
        if k is None or k == 0:
            return None
        return float(self.close[k - 1])

    def slice_count(self, cutoff: str, count: int) -> Tuple[List[str], Dict[str, np.ndarray]]:
        end = bisect.bisect_right(self.dates, cutoff)
        start = max(0, end - max(0, int(count)))
        out = {"dates": self.dates[start:end]}
        for f in FIELDS:
            out[f] = getattr(self, f)[start:end]
        return out


class DataFeed:
    """本地行情：492 只小盘股 + 5 个指数，代码支持 SH.600000 / sh600000 / 600000.XSHG 三种写法。"""

    def __init__(self) -> None:
        self.stocks: Dict[str, Series] = {}
        self.indices: Dict[str, Series] = {}
        self.names: Dict[str, str] = {}
        self.aliases: Dict[str, str] = {}
        self.calendar: List[str] = []
        self.asof = ""
        self._load()

    def _add_alias(self, alias: str, code: str) -> None:
        if alias and alias not in self.aliases:
            self.aliases[alias] = code
            self.aliases[alias.lower()] = code
            self.aliases[alias.upper()] = code

    def _load(self) -> None:
        raw = json.loads(STOCK_CACHE.read_text(encoding="utf-8"))
        bars = raw.get("bars") or {}
        univ = json.loads(UNIVERSE_CACHE.read_text(encoding="utf-8"))
        info = {}
        for s in univ.get("stocks") or []:
            info[s.get("qq_sym")] = s
        for qq, rows in bars.items():
            if not rows:
                continue
            meta = info.get(qq) or {}
            std = meta.get("std_code")
            if not std:
                std = ("SH." if qq.startswith("sh") else "SZ.") + qq[2:]
            self.stocks[std] = Series([(r[0], float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5])) for r in rows])
            self.names[std] = meta.get("name") or std
            num = std[3:]
            self._add_alias(std, std)
            self._add_alias(std.replace(".", ""), std)
            self._add_alias(qq, std)
            self._add_alias(num + (".XSHG" if std.startswith("SH.") else ".XSHE"), std)
            if num not in self.aliases:
                self.aliases[num] = std
        for code, name, path in INDEX_FILES:
            if not path.is_file():
                continue
            rows = []
            with path.open("r", encoding="utf-8", newline="") as fh:
                for item in csv.DictReader(fh):
                    try:
                        rows.append(
                            (
                                item["time"],
                                float(item["open"]),
                                float(item["close"]),
                                float(item["high"]),
                                float(item["low"]),
                                float(item.get("volume") or 0),
                            )
                        )
                    except (KeyError, TypeError, ValueError):
                        continue
            if not rows:
                continue
            rows.sort(key=lambda r: r[0])
            self.indices[code] = Series(rows)
            self.names[code] = name
            self._add_alias(code, code)
            self._add_alias(code.replace(".", ""), code)
            num = code.split(".")[-1]
            if code.startswith("SH."):
                self._add_alias(num + ".XSHG", code)
            elif code == "HK.HSI":
                self._add_alias("HSI.HK", code)
                self._add_alias("HSI", code)
            elif code == "US.IXIC":
                self._add_alias("IXIC.US", code)
                self._add_alias("IXIC", code)
        bench = self.indices.get(DEFAULT_BENCHMARK)
        if bench is not None:
            self.calendar = list(bench.dates)
        self.asof = str(raw.get("asof") or (self.calendar[-1] if self.calendar else ""))

    def normalize(self, raw: Any) -> str:
        if not isinstance(raw, str):
            raise ValueError("标的代码必须是字符串，例如 '600000.XSHG' 或 'SH.600000'")
        s = raw.strip()
        if not s:
            raise ValueError("标的代码不能为空")
        code = self.aliases.get(s) or self.aliases.get(s.lower()) or self.aliases.get(s.upper())
        if code:
            return code
        # 兼容 600000.XSHG / 300680.XSHE / SH.600000 / sh600000
        upper = s.upper()
        if upper.endswith(".XSHG") or upper.endswith(".XSHE"):
            prefix = "SH." if upper.endswith(".XSHG") else "SZ."
            code = prefix + upper.split(".")[0]
            if code in self.stocks or code in self.indices:
                return code
        raise ValueError("未知标的：%s（可用 get_all_securities() 查看本地股票池）" % s)

    def label(self, code: str) -> str:
        return self.names.get(code, code)

    def is_stock(self, code: str) -> bool:
        return code in self.stocks

    def bar(self, code: str, day: str) -> Optional[Tuple[float, float, float, float, float]]:
        s = self.stocks.get(code) or self.indices.get(code)
        return s.bar(day) if s is not None else None

    def series(self, code: str) -> Optional[Series]:
        return self.stocks.get(code) or self.indices.get(code)

    def index_close_on(self, code: str, day: str) -> Optional[float]:
        s = self.indices.get(code)
        if s is None:
            return None
        k = bisect.bisect_right(s.dates, day) - 1
        if k < 0:
            return None
        return float(s.close[k])


class Position:
    """持仓：amount 总量，available 当日可卖量（T+1），avg_cost 含买入费用的摊薄成本。"""

    __slots__ = ("code", "amount", "available", "avg_cost", "price")

    def __init__(self, code: str, amount: int, avg_cost: float, price: float) -> None:
        self.code = code
        self.amount = amount
        self.available = 0
        self.avg_cost = avg_cost
        self.price = price

    @property
    def value(self) -> float:
        return self.amount * self.price


class PositionsView:
    """positions 访问视图：键自动归一化，'600399.XSHG' 与 'SH.600399' 都能取到同一持仓。"""

    def __init__(self, engine: "BacktestEngine") -> None:
        self._engine = engine

    def _canon(self, key: Any) -> Optional[str]:
        try:
            return self._engine.feed.normalize(key)
        except ValueError:
            return None

    def __getitem__(self, key: Any) -> Position:
        code = self._canon(key)
        if code is None or code not in self._engine.positions:
            raise KeyError(key)
        return self._engine.positions[code]

    def get(self, key: Any, default: Any = None) -> Any:
        code = self._canon(key)
        if code is None:
            return default
        return self._engine.positions.get(code, default)

    def __contains__(self, key: Any) -> bool:
        code = self._canon(key)
        return code is not None and code in self._engine.positions

    def __iter__(self) -> Any:
        return iter(list(self._engine.positions.keys()))

    def __len__(self) -> int:
        return len(self._engine.positions)

    def keys(self) -> List[str]:
        return list(self._engine.positions.keys())

    def values(self) -> Any:
        return self._engine.positions.values()

    def items(self) -> Any:
        return self._engine.positions.items()


class Portfolio:
    def __init__(self, engine: "BacktestEngine") -> None:
        self._engine = engine
        self.starting_cash = engine.initial_capital
        self._positions = PositionsView(engine)

    @property
    def cash(self) -> float:
        return round(self._engine.cash, 2)

    @property
    def positions(self) -> PositionsView:
        return self._positions

    @property
    def total_value(self) -> float:
        return round(self._engine.total_value(), 2)


class Bar:
    __slots__ = ("code", "open", "close", "high", "low", "volume", "paused")

    def __init__(self, code: str, bar: Optional[Tuple[float, float, float, float, float]], last_close: float = 0.0) -> None:
        self.code = code
        if bar is None:
            self.open = self.close = self.high = self.low = last_close
            self.volume = 0.0
            self.paused = True
        else:
            self.open, self.close, self.high, self.low, self.volume = bar
            self.paused = bar[4] <= 0


class BarData:
    """handle_data(context, data) 的第二个参数：data[代码] 取当日日线。"""

    def __init__(self, engine: "BacktestEngine", day: str) -> None:
        self._engine = engine
        self._day = day

    def _bar(self, key: Any) -> Optional[Bar]:
        try:
            code = self._engine.feed.normalize(key)
        except ValueError:
            return None
        last_close = 0.0
        pos = self._engine.positions.get(code)
        if pos is not None:
            last_close = pos.price
        return Bar(code, self._engine.feed.bar(code, self._day), last_close)

    def __getitem__(self, key: Any) -> Bar:
        bar = self._bar(key)
        if bar is None:
            raise KeyError(key)
        return bar

    def __contains__(self, key: Any) -> bool:
        try:
            self._engine.feed.normalize(key)
            return True
        except ValueError:
            return False

    def get(self, key: Any, default: Any = None) -> Any:
        bar = self._bar(key)
        return default if bar is None else bar

    def keys(self) -> List[str]:
        return list(self._engine.feed.stocks.keys())


class UserLog:
    """策略代码里的 log.info / log.warn / log.error。"""

    def __init__(self, engine: "BacktestEngine") -> None:
        self._engine = engine

    def _emit(self, level: str, args: Tuple[Any, ...]) -> None:
        msg = " ".join(str(a) for a in args)
        self._engine.add_log(level, msg)

    def info(self, *args: Any) -> None:
        self._emit("info", args)

    def debug(self, *args: Any) -> None:
        self._emit("info", args)

    def warn(self, *args: Any) -> None:
        self._emit("warn", args)

    warning = warn

    def error(self, *args: Any) -> None:
        self._emit("error", args)


class LogStream:
    """把策略里的 print(...) 收进运行日志。"""

    def __init__(self, engine: "BacktestEngine", level: str = "info") -> None:
        self._engine = engine
        self._level = level
        self._buf = ""

    def write(self, text: str) -> int:
        if not text:
            return 0
        self._buf += str(text)
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            if line.strip():
                self._engine.add_log(self._level, line.rstrip())
        return len(text)

    def flush(self) -> None:
        if self._buf.strip():
            self._engine.add_log(self._level, self._buf.strip())
        self._buf = ""

    def isatty(self) -> bool:
        return False


class UserGlobals:
    """策略里可读写的全局变量对象 g。"""


class Context:
    """策略上下文：context.portfolio / current_dt / previous_date / benchmark。"""

    def __init__(self, engine: "BacktestEngine") -> None:
        self._engine = engine
        self.portfolio = Portfolio(engine)
        self.current_dt: Optional[datetime] = None
        self.previous_date: Optional[date] = None
        self.benchmark: str = engine.benchmark
        self.options: Dict[str, Any] = {}


class BacktestEngine:
    def __init__(self, spec: Dict[str, Any]) -> None:
        self.feed = DataFeed()
        self.start = str(spec.get("start_date") or "")
        self.end = str(spec.get("end_date") or "")
        try:
            self.initial_capital = float(spec.get("capital") or 100000.0)
        except (TypeError, ValueError):
            raise StrategyError("初始资金格式不正确")
        if self.initial_capital < 1000:
            raise StrategyError("初始资金至少 1000 元")
        try:
            self.benchmark = self.feed.normalize(str(spec.get("benchmark") or DEFAULT_BENCHMARK))
        except ValueError as exc:
            raise StrategyError(str(exc))
        if self.benchmark not in self.feed.indices:
            raise StrategyError("基准只支持本地指数：" + " / ".join(BENCHMARK_CODES))
        cal = self.feed.calendar
        if not self.start or not self.end or self.start > self.end:
            raise StrategyError("回测区间不正确：需要 start_date <= end_date")
        self.calendar = [d for d in cal if self.start <= d <= self.end]
        if not self.calendar:
            raise StrategyError(
                "回测区间内没有交易日（本地数据范围 %s ~ %s）" % (cal[0] if cal else "?", cal[-1] if cal else "?")
            )
        self.cash = self.initial_capital
        self.positions: Dict[str, Position] = {}
        self.pending: List[Dict[str, Any]] = []
        self.trades: List[Dict[str, Any]] = []
        self.logs: List[Dict[str, Any]] = []
        self.log_dropped = 0
        self.log_date = ""
        self.current_date = ""
        self.cutoff = self.calendar[0]
        self.allow_orders = False
        self.g = UserGlobals()
        self.log = UserLog(self)
        self.context = Context(self)

    # ---------- 日志 ----------
    def add_log(self, level: str, msg: str) -> None:
        text = str(msg).replace("\r", "")
        self.logs.append({"date": self.log_date, "level": level, "msg": text})
        if len(self.logs) > MAX_LOGS:
            drop = len(self.logs) - MAX_LOGS
            self.logs = self.logs[drop:]
            self.log_dropped += drop

    def export_logs(self) -> List[Dict[str, Any]]:
        out = list(self.logs)
        if self.log_dropped:
            out.insert(0, {"date": "", "level": "warn", "msg": "日志过多，前面 %d 条已省略" % self.log_dropped})
        return out

    # ---------- API 命名空间 ----------
    def build_namespace(self) -> Dict[str, Any]:
        def _order(kind: str) -> Any:
            def inner(code: Any, value: Any) -> Optional[int]:
                return self.queue_order(kind, code, value)

            return inner

        def attribute_history(security: Any, count: int, fields: Any = FIELDS, skip_paused: bool = False,
                              df: bool = True, **kwargs: Any) -> Any:
            return self.api_attribute_history(security, count, fields, df)

        def get_history(count: int, frequency: str = "1d", field: Any = "close", security_list: Any = None,
                        fq: Any = None, include_now: bool = False, **kwargs: Any) -> Any:
            return self.api_get_history(count, frequency, field, security_list)

        def get_price(security: Any, start_date: Any = None, end_date: Any = None, frequency: str = "daily",
                      fields: Any = FIELDS, **kwargs: Any) -> Any:
            return self.api_get_price(security, start_date, end_date, frequency, fields)

        def get_all_securities(types: Any = None, date_: Any = None, **kwargs: Any) -> pd.DataFrame:
            return self.api_get_all_securities()

        def set_benchmark(security: Any) -> None:
            try:
                code = self.feed.normalize(security)
            except ValueError as exc:
                raise ValueError(str(exc))
            if code not in self.feed.indices:
                raise ValueError("基准只支持本地指数：" + " / ".join(BENCHMARK_CODES))
            self.benchmark = code
            self.context.benchmark = code

        def set_option(key: Any, value: Any = None) -> None:
            self.context.options[str(key)] = value

        def noop(*args: Any, **kwargs: Any) -> None:
            return None

        return {
            "g": self.g,
            "log": self.log,
            "context": self.context,
            "order": _order("order"),
            "order_value": _order("order_value"),
            "order_target": _order("order_target"),
            "order_target_value": _order("order_target_value"),
            "order_target_percent": _order("order_target_percent"),
            "get_history": get_history,
            "attribute_history": attribute_history,
            "get_price": get_price,
            "get_all_securities": get_all_securities,
            "set_benchmark": set_benchmark,
            "set_option": set_option,
            "set_order_cost": noop,
            "set_slippage": noop,
            "set_commission": noop,
            "run_daily": noop,
        }

    # ---------- 下单 ----------
    def queue_order(self, kind: str, code: Any, value: Any) -> Optional[int]:
        if not self.allow_orders:
            raise StrategyError("只能在 initialize / handle_data / before_trading_start / after_trading_end 中调用下单函数")
        canon = self.feed.normalize(code)
        if not self.feed.is_stock(canon):
            raise ValueError("指数 %s 不可直接交易，请选择本地股票池中的个股" % canon)
        if isinstance(value, bool):
            raise ValueError("委托参数必须是数字")
        try:
            num = float(value)
        except (TypeError, ValueError):
            raise ValueError("委托参数必须是数字")
        if kind in ("order", "order_value") and abs(num) < 1e-9:
            return None
        self.pending.append({"code": canon, "kind": kind, "value": num})
        return len(self.pending)


    # ---------- 历史数据接口 ----------
    @staticmethod
    def _field_list(fields: Any) -> List[str]:
        if isinstance(fields, str):
            raw = [fields]
        else:
            try:
                raw = [str(f) for f in fields]
            except TypeError:
                raise ValueError("fields 必须是字段名或字段名列表")
        out: List[str] = []
        for f in raw:
            if f not in FIELDS:
                raise ValueError("不支持的字段 %s，可选：%s" % (f, ", ".join(FIELDS)))
            if f not in out:
                out.append(f)
        if not out:
            raise ValueError("fields 不能为空")
        return out

    def _check_count(self, count: Any) -> int:
        try:
            n = int(count)
        except (TypeError, ValueError):
            raise ValueError("count 必须是正整数")
        if n <= 0:
            raise ValueError("count 必须是正整数")
        return n

    def _history_frame(self, code: str, dates: List[str], fields: List[str]) -> Dict[str, np.ndarray]:
        series = self.feed.series(code)
        if series is None:
            raise ValueError("未知标的：%s" % code)
        cols: Dict[str, np.ndarray] = {}
        for f in fields:
            arr = np.full(len(dates), np.nan)
            for j, d in enumerate(dates):
                bar = series.bar(d)
                if bar is not None:
                    idx = {"open": 0, "close": 1, "high": 2, "low": 3, "volume": 4}[f]
                    arr[j] = bar[idx]
            cols[f] = arr
        return cols

    def api_attribute_history(self, security: Any, count: Any, fields: Any = FIELDS, df: bool = True) -> Any:
        code = self.feed.normalize(security)
        fields_list = self._field_list(fields)
        n = self._check_count(count)
        series = self.feed.series(code)
        end = bisect.bisect_right(series.dates, self.cutoff)
        dates = series.dates[max(0, end - n):end]
        cols = {f: getattr(series, f)[max(0, end - n):end] for f in fields_list}
        if not df:
            out = {"date": dates}
            out.update({f: list(cols[f]) for f in fields_list})
            return out
        frame = pd.DataFrame({f: cols[f] for f in fields_list}, index=pd.DatetimeIndex(dates))
        frame.index.name = "date"
        return frame

    def api_get_history(self, count: Any, frequency: str = "1d", field: Any = "close", security_list: Any = None) -> pd.DataFrame:
        if str(frequency).lower() not in ("1d", "daily", "day"):
            raise ValueError("简化引擎仅支持日线，frequency 请使用 '1d'")
        fields_list = self._field_list(field)
        n = self._check_count(count)
        single = False
        if security_list is None:
            securities = list(self.feed.stocks.keys())
        elif isinstance(security_list, str):
            single = True
            securities = [self.feed.normalize(security_list)]
        else:
            try:
                securities = [self.feed.normalize(s) for s in security_list]
            except TypeError:
                raise ValueError("security_list 必须是代码或代码列表")
        if not securities:
            raise ValueError("security_list 不能为空")
        cal_end = bisect.bisect_right(self.feed.calendar, self.cutoff)
        dates = self.feed.calendar[max(0, cal_end - n):cal_end]
        index = pd.DatetimeIndex(dates)
        index.name = "date"
        if single:
            cols = self._history_frame(securities[0], dates, fields_list)
            return pd.DataFrame({f: cols[f] for f in fields_list}, index=index)
        if len(fields_list) == 1:
            f = fields_list[0]
            data = {}
            for code in securities:
                data[code] = self._history_frame(code, dates, fields_list)[f]
            return pd.DataFrame(data, index=index, columns=securities)
        data = {}
        for f in fields_list:
            for code in securities:
                data[(f, code)] = self._history_frame(code, dates, fields_list)[f]
        multi = pd.MultiIndex.from_product([fields_list, securities], names=["field", "security"])
        return pd.DataFrame(data, index=index, columns=multi)

    @staticmethod
    def _parse_day(value: Any) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, datetime):
            return value.strftime("%Y-%m-%d")
        if isinstance(value, date):
            return value.strftime("%Y-%m-%d")
        text = str(value).strip()[:10]
        if len(text) != 10:
            raise ValueError("日期格式应为 YYYY-MM-DD：%s" % value)
        return text

    def api_get_price(self, security: Any, start_date: Any = None, end_date: Any = None,
                      frequency: str = "daily", fields: Any = FIELDS) -> Any:
        if str(frequency).lower() not in ("daily", "1d", "day"):
            raise ValueError("简化引擎仅支持日线，frequency 请使用 'daily'")
        fields_list = self._field_list(fields)
        start = self._parse_day(start_date)
        end = self._parse_day(end_date) or self.cutoff
        list_input = isinstance(security, (list, tuple))

        def one(code: str) -> pd.DataFrame:
            series = self.feed.series(code)
            if series is None:
                raise ValueError("未知标的：%s" % code)
            lo = 0 if start is None else bisect.bisect_left(series.dates, start)
            hi = bisect.bisect_right(series.dates, min(end, self.cutoff))
            dates = series.dates[lo:hi]
            cols = {f: getattr(series, f)[lo:hi] for f in fields_list}
            frame = pd.DataFrame({f: cols[f] for f in fields_list}, index=pd.DatetimeIndex(dates))
            frame.index.name = "date"
            return frame

        if list_input:
            return {self.feed.normalize(s): one(self.feed.normalize(s)) for s in security}
        return one(self.feed.normalize(security))

    def api_get_all_securities(self) -> pd.DataFrame:
        rows = []
        for code, series in self.feed.stocks.items():
            rows.append(
                {
                    "code": code,
                    "display_name": self.feed.names.get(code, code),
                    "name": self.feed.names.get(code, code),
                    "type": "stock",
                    "start_date": series.dates[0] if series.dates else "",
                }
            )
        frame = pd.DataFrame(rows, columns=["code", "display_name", "name", "type", "start_date"])
        return frame.set_index("code").sort_index()


    # ---------- 费率与估值 ----------
    @staticmethod
    def buy_cost(amount: float) -> float:
        return max(amount * COMMISSION_RATE, COMMISSION_MIN) + amount * TRANSFER_RATE

    @staticmethod
    def sell_cost(amount: float) -> float:
        return max(amount * COMMISSION_RATE, COMMISSION_MIN) + amount * STAMP_TAX_RATE + amount * TRANSFER_RATE

    def total_value(self) -> float:
        return self.cash + sum(p.amount * p.price for p in self.positions.values())

    def _open_total_value(self, day: str, trading_code: str, trading_open: float) -> float:
        total = self.cash
        for code, pos in self.positions.items():
            if code == trading_code:
                px = trading_open
            else:
                bar = self.feed.bar(code, day)
                px = bar[0] if bar is not None and bar[4] > 0 else pos.price
            total += pos.amount * px
        return total

    # ---------- 主循环 ----------
    def _prev_trading_day(self, day: str) -> Optional[str]:
        cal = self.feed.calendar
        k = bisect.bisect_left(cal, day)
        return cal[k - 1] if k > 0 else None

    @staticmethod
    def _to_date(day: Optional[str]) -> Optional[date]:
        if not day:
            return None
        return datetime.strptime(day, "%Y-%m-%d").date()

    def _call(self, ns: Dict[str, Any], name: str, *args: Any) -> None:
        fn = ns.get(name)
        if not callable(fn):
            return
        old = self.allow_orders
        self.allow_orders = True
        try:
            fn(*args)
        except StrategyError:
            raise
        except Exception as exc:
            import traceback

            raise StrategyError(
                "%s 执行出错（%s）：%s" % (name, self.current_date, exc),
                traceback.format_exc(),
                self.current_date,
            )
        finally:
            self.allow_orders = old

    def run(self, ns: Dict[str, Any]) -> Dict[str, Any]:
        cal = self.calendar
        prev_before_start = self._prev_trading_day(cal[0])
        self.current_date = prev_before_start or cal[0]
        self.log_date = self.current_date
        self.cutoff = self.current_date
        self.context.current_dt = datetime.strptime(cal[0] + " 09:00:00", "%Y-%m-%d %H:%M:%S")
        self.context.previous_date = self._to_date(prev_before_start)
        self.context.benchmark = self.benchmark
        self._call(ns, "initialize", self.context)

        curve: List[Dict[str, Any]] = []
        for day in cal:
            self.current_date = day
            self.log_date = day
            prev_day = self._prev_trading_day(day)
            self.context.previous_date = self._to_date(prev_day)
            self.context.current_dt = datetime.strptime(day + " 09:00:00", "%Y-%m-%d %H:%M:%S")
            self.cutoff = prev_day or day
            for pos in self.positions.values():
                pos.available = pos.amount  # T+1：昨日及以前买入的份额今日可卖
            self._call(ns, "before_trading_start", self.context)
            self._fill_pending(day)
            for pos in self.positions.values():
                bar = self.feed.bar(pos.code, day)
                if bar is not None and bar[4] > 0:
                    pos.price = bar[1]
            self.cutoff = day
            self.context.current_dt = datetime.strptime(day + " 15:00:00", "%Y-%m-%d %H:%M:%S")
            self._call(ns, "handle_data", self.context, BarData(self, day))
            self._call(ns, "after_trading_end", self.context)
            curve.append(
                {
                    "date": day,
                    "equity": round(self.total_value(), 2),
                    "cash": round(self.cash, 2),
                    "positions": len(self.positions),
                }
            )
        if self.pending:
            self.add_log("warn", "最后交易日下的 %d 笔委托因无次日行情未成交" % len(self.pending))
            self.pending = []
        return self._build_result(curve)

    def _fill_pending(self, day: str) -> None:
        orders = self.pending
        self.pending = []
        for order in orders:
            try:
                self._fill_one(order, day)
            except ValueError as exc:
                self.add_log("warn", "委托未成交：%s" % exc)

    def _fill_one(self, order: Dict[str, Any], day: str) -> None:
        code = order["code"]
        kind = order["kind"]
        value = order["value"]
        bar = self.feed.bar(code, day)
        if bar is None or bar[4] <= 0:
            self.add_log("warn", "%s 停牌或无行情，委托未成交" % self.feed.label(code))
            return
        o_open, _o_close, o_high, o_low, _o_vol = bar
        pos = self.positions.get(code)
        current = pos.amount if pos is not None else 0
        series = self.feed.stocks.get(code)
        prev_pc = series.prev_close(day) if series is not None else None
        one_word = prev_pc is not None and abs(o_high - o_low) <= 1e-9

        if kind == "order":
            delta = int(value)
        elif kind == "order_value":
            delta = int(value / o_open / LOT) * LOT if value > 0 else int(value / o_open / LOT) * LOT
        elif kind == "order_target":
            delta = int(value) - current
        elif kind == "order_target_value":
            delta = int(value / o_open / LOT) * LOT - current
        else:  # order_target_percent
            total = self._open_total_value(day, code, o_open)
            delta = int(total * value / o_open / LOT) * LOT - current

        if delta > 0:
            if one_word and o_open >= prev_pc * 1.095 - 0.0005:
                self.add_log("warn", "%s 一字涨停，买入未成交" % self.feed.label(code))
                return
            shares = int(delta // LOT) * LOT
            if shares < LOT:
                return
            buy_px = o_open * (1 + SLIPPAGE)
            while shares >= LOT and shares * buy_px + self.buy_cost(shares * buy_px) > self.cash + 1e-6:
                shares -= LOT
            if shares < LOT:
                self.add_log("warn", "%s 可用资金不足，买入未成交" % self.feed.label(code))
                return
            gross = shares * buy_px
            fee = self.buy_cost(gross)
            self.cash -= gross + fee
            if pos is None:
                pos = Position(code, shares, (gross + fee) / shares, buy_px)
                self.positions[code] = pos
            else:
                new_amount = pos.amount + shares
                pos.avg_cost = (pos.avg_cost * pos.amount + gross + fee) / new_amount
                pos.amount = new_amount
                pos.price = buy_px
            self.trades.append(
                {
                    "date": day,
                    "code": code,
                    "name": self.feed.label(code),
                    "side": "buy",
                    "price": round(buy_px, 3),
                    "amount": shares,
                    "value": round(gross, 2),
                    "fee": round(fee, 2),
                    "pnl": None,
                    "ret": None,
                }
            )
        elif delta < 0:
            if pos is None or pos.available <= 0:
                self.add_log("warn", "%s 无可卖份额（未持仓或 T+1 限制），卖出未成交" % self.feed.label(code))
                return
            shares = min(-delta, pos.available)
            if shares <= 0:
                return
            if one_word and o_open <= prev_pc * 0.905 + 0.0005:
                self.add_log("warn", "%s 一字跌停，卖出未成交" % self.feed.label(code))
                return
            sell_px = o_open * (1 - SLIPPAGE)
            gross = shares * sell_px
            fee = self.sell_cost(gross)
            cost_basis = pos.avg_cost * shares
            pnl = gross - fee - cost_basis
            self.cash += gross - fee
            pos.amount -= shares
            pos.available -= shares
            if pos.amount <= 0:
                self.positions.pop(code, None)
            self.trades.append(
                {
                    "date": day,
                    "code": code,
                    "name": self.feed.label(code),
                    "side": "sell",
                    "price": round(sell_px, 3),
                    "amount": shares,
                    "value": round(gross, 2),
                    "fee": round(fee, 2),
                    "pnl": round(pnl, 2),
                    "ret": round(pnl / cost_basis, 4) if cost_basis > 0 else None,
                }
            )


    # ---------- 结果汇总 ----------
    def _build_result(self, curve: List[Dict[str, Any]]) -> Dict[str, Any]:
        bench = self.benchmark
        base = None
        for point in curve:
            base = self.feed.index_close_on(bench, point["date"])
            if base:
                break
        for point in curve:
            close = self.feed.index_close_on(bench, point["date"])
            if close is not None and base:
                point["bench"] = round(self.initial_capital * close / base, 2)
            else:
                point["bench"] = self.initial_capital

        equities = np.array([p["equity"] for p in curve], dtype=float)
        n = len(curve)
        final = float(equities[-1]) if n else self.initial_capital
        total_ret = final / self.initial_capital - 1.0
        annual = (final / self.initial_capital) ** (252.0 / n) - 1.0 if n > 0 and final > 0 else -1.0
        peak = self.initial_capital
        mdd = 0.0
        for eq in equities:
            peak = max(peak, float(eq))
            if peak > 0:
                mdd = min(mdd, float(eq) / peak - 1.0)
        sharpe = 0.0
        if n > 2:
            rets = np.diff(equities) / equities[:-1]
            std = float(np.std(rets, ddof=1))
            if std > 1e-12:
                sharpe = float(np.mean(rets) / std * np.sqrt(252.0))
        bench_last = float(curve[-1]["bench"]) if curve else self.initial_capital
        bench_ret = bench_last / self.initial_capital - 1.0

        sells = [t for t in self.trades if t["side"] == "sell"]
        wins = [t for t in sells if (t.get("pnl") or 0) > 0]
        losses = [t for t in sells if (t.get("pnl") or 0) <= 0]

        holdings = []
        for pos in sorted(self.positions.values(), key=lambda p: p.amount * p.price, reverse=True):
            holdings.append(
                {
                    "code": pos.code,
                    "name": self.feed.label(pos.code),
                    "amount": pos.amount,
                    "avg_cost": round(pos.avg_cost, 3),
                    "price": round(pos.price, 3),
                    "value": round(pos.value, 2),
                    "pnl_ratio": round(pos.price / pos.avg_cost - 1.0, 4) if pos.avg_cost > 0 else 0.0,
                }
            )

        metrics = {
            "initial_capital": round(self.initial_capital, 2),
            "final_equity": round(final, 2),
            "total_ret": round(total_ret, 4),
            "annual_ret": round(float(annual), 4),
            "bench_ret": round(bench_ret, 4),
            "excess": round(total_ret - bench_ret, 4),
            "mdd": round(mdd, 4),
            "sharpe": round(sharpe, 2),
            "n_days": n,
            "n_trades": len(self.trades),
            "n_sells": len(sells),
            "n_wins": len(wins),
            "win_rate": round(len(wins) / len(sells), 4) if sells else 0.0,
            "avg_win": round(float(np.mean([t["ret"] for t in wins])), 4) if wins else 0.0,
            "avg_loss": round(float(np.mean([t["ret"] for t in losses])), 4) if losses else 0.0,
            "stocks": len(self.feed.stocks),
        }
        params = {
            "start_date": self.calendar[0],
            "end_date": self.calendar[-1],
            "requested_start": self.start,
            "requested_end": self.end,
            "capital": round(self.initial_capital, 2),
            "benchmark": bench,
            "benchmark_name": self.feed.label(bench),
        }
        return {
            "ok": True,
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "params": params,
            "metrics": metrics,
            "curve": curve,
            "trades": self.trades,
            "holdings": holdings,
            "logs": self.export_logs(),
            "data_meta": {"asof": self.feed.asof, "stocks": len(self.feed.stocks)},
        }

    def error_result(self, message: str, traceback_text: str = "", day: str = "") -> Dict[str, Any]:
        return {
            "ok": False,
            "error": message,
            "traceback": traceback_text,
            "day": day,
            "logs": self.export_logs(),
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }






