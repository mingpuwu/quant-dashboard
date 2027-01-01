#!/usr/bin/env python3
"""Kronos 权重直连下载器。

为什么不用 from_pretrained 自动下载：
- hf-mirror 对 HEAD 请求有 429 限流，huggingface_hub 会因重试耗尽而失败
- Windows 上 HF 缓存依赖符号链接，未开开发者模式会走降级路径
- Xet 协议会绕过镜像直连 huggingface.co 导致超时

本脚本用 requests 直接拉文件，带断点续传与指数退避重试，存到本地目录，
之后用 from_pretrained(本地路径) 加载即可，完全绕开上述问题。
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import List, Tuple

import requests

WEIGHTS_DIR = Path(__file__).resolve().parent / "Kronos" / "weights"
MIRRORS = [
    "https://hf-mirror.com",
    "https://huggingface.co",
]

# (仓库, 需要的文件)
REPOS: List[Tuple[str, List[str]]] = [
    ("NeoQuasar/Kronos-Tokenizer-2k", ["config.json", "model.safetensors"]),
    ("NeoQuasar/Kronos-Tokenizer-base", ["config.json", "model.safetensors"]),
    ("NeoQuasar/Kronos-mini", ["config.json", "model.safetensors"]),
    ("NeoQuasar/Kronos-small", ["config.json", "model.safetensors"]),
    ("NeoQuasar/Kronos-base", ["config.json", "model.safetensors"]),
]


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return "{0:.1f} {1}".format(n, unit)
        n /= 1024.0
    return "{0:.1f} TB".format(n)


def download_file(url: str, dest: Path, max_retries: int = 6) -> bool:
    """带断点续传的下载。已完整存在则跳过。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")

    # 已存在且大小与远端一致则跳过
    remote_size = None
    try:
        s = requests.Session()
        s.trust_env = False
        r = s.head(url, timeout=20, allow_redirects=True, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code == 200:
            cl = r.headers.get("Content-Length")
            remote_size = int(cl) if cl else None
    except Exception:
        pass

    if dest.is_file() and remote_size and dest.stat().st_size == remote_size:
        print("    {0:28s} 已存在 {1}".format(dest.name, human(dest.stat().st_size)))
        return True

    for attempt in range(max_retries):
        try:
            s = requests.Session()
            s.trust_env = False
            existing = part.stat().st_size if part.is_file() else 0
            headers = {"User-Agent": "Mozilla/5.0"}
            if existing > 0:
                headers["Range"] = "bytes={0}-".format(existing)

            with s.get(url, headers=headers, stream=True, timeout=(15, 180), allow_redirects=True) as r:
                if r.status_code == 429:
                    wait = min(60, 5 * (attempt + 1))
                    print("    限流 429，等待 {0}s 后重试 [{1}/{2}]".format(wait, attempt + 1, max_retries))
                    time.sleep(wait)
                    continue
                if r.status_code not in (200, 206):
                    print("    HTTP {0} [{1}/{2}]".format(r.status_code, attempt + 1, max_retries))
                    time.sleep(3 * (attempt + 1))
                    continue

                mode = "ab" if (r.status_code == 206 and existing) else "wb"
                total = existing
                with part.open(mode) as f:
                    for chunk in r.iter_content(chunk_size=1 << 20):
                        if not chunk:
                            continue
                        f.write(chunk)
                        total += len(chunk)
                        if total % (20 << 20) < (1 << 20):
                            print("      已下载 {0}".format(human(total)), flush=True)

            if remote_size and part.stat().st_size != remote_size:
                print("    大小不符（{0} vs {1}），重试".format(
                    human(part.stat().st_size), human(remote_size)))
                time.sleep(2 * (attempt + 1))
                continue

            if dest.is_file():
                dest.unlink()
            part.rename(dest)
            print("    {0:28s} 完成 {1}".format(dest.name, human(dest.stat().st_size)))
            return True

        except Exception as exc:
            print("    异常: {0} [{1}/{2}]".format(str(exc)[:80], attempt + 1, max_retries))
            time.sleep(3 * (attempt + 1))

    return False


def main() -> None:
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)
    print("权重保存目录: {0}\n".format(WEIGHTS_DIR))

    total_ok, total_fail = 0, 0
    for repo, files in REPOS:
        name = repo.split("/")[-1]
        if only and only.lower() not in name.lower():
            continue
        print("=== {0} ===".format(name))
        local_dir = WEIGHTS_DIR / name
        for fn in files:
            dest = local_dir / fn
            # 已完整下载则跳过
            if dest.is_file() and dest.stat().st_size > 0 and fn == "config.json":
                print("    {0:28s} 已存在".format(fn))
                total_ok += 1
                continue

            ok = False
            for base in MIRRORS:
                url = "{0}/{1}/resolve/main/{2}".format(base, repo, fn)
                print("    源: {0}".format(base))
                if download_file(url, dest):
                    ok = True
                    break
                print("    换下一个源...")
            if ok:
                total_ok += 1
            else:
                total_fail += 1
                print("    ✗ {0} 下载失败".format(fn))
        print()

    print("完成：成功 {0} 个文件，失败 {1} 个".format(total_ok, total_fail))
    if total_fail == 0:
        print("\n下一步可直接用本地路径加载：")
        print('  KronosTokenizer.from_pretrained(r"{0}\\Kronos-Tokenizer-base")'.format(WEIGHTS_DIR))
        print('  Kronos.from_pretrained(r"{0}\\Kronos-small")'.format(WEIGHTS_DIR))


if __name__ == "__main__":
    main()
