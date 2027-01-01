#!/usr/bin/env python3
"""策略回测子进程入口：python strategy_runner.py <spec.json> <result.json>

读取策略规格（code / start_date / end_date / capital / benchmark），
在本地行情上执行用户策略，把结果 JSON 写到 result.json。
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import strategy_engine as se  # noqa: E402


def main() -> None:
    spec_path = Path(sys.argv[1])
    out_path = Path(sys.argv[2])
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    engine = None
    result = None
    old_out, old_err = sys.stdout, sys.stderr
    try:
        engine = se.BacktestEngine(spec)
        sys.stdout = se.LogStream(engine, "info")
        sys.stderr = se.LogStream(engine, "warn")
        ns = engine.build_namespace()
        code = str(spec.get("code") or "")
        try:
            compiled = compile(code, "strategy.py", "exec")
        except SyntaxError as exc:
            result = engine.error_result("语法错误（第 %s 行）：%s" % (exc.lineno, exc.msg))
        else:
            exec(compiled, ns)
            result = engine.run(ns)
    except se.StrategyError as exc:
        if engine is not None:
            result = engine.error_result(exc.message, exc.traceback, exc.day)
        else:
            result = {"ok": False, "error": exc.message, "traceback": exc.traceback, "logs": []}
    except SystemExit:
        msg = "策略代码不能调用 exit() / sys.exit()"
        result = engine.error_result(msg) if engine is not None else {"ok": False, "error": msg, "logs": []}
    except BaseException as exc:  # noqa: BLE001 - 子进程兜底，保证结果文件一定写出
        tb = traceback.format_exc()
        message = "策略执行异常：%s" % exc
        if engine is not None:
            result = engine.error_result(message, tb)
        else:
            result = {"ok": False, "error": message, "traceback": tb, "logs": []}
    finally:
        for stream in (sys.stdout, sys.stderr):
            if isinstance(stream, se.LogStream):
                try:
                    stream.flush()
                except Exception:
                    pass
        sys.stdout, sys.stderr = old_out, old_err
        if result is None:
            result = {"ok": False, "error": "策略未返回结果", "logs": []}
        if engine is not None:
            result["logs"] = engine.export_logs()
        else:
            result.setdefault("logs", [])
        out_path.write_text(json.dumps(result, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
