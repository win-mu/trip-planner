#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一 AI 项目平台 · 线上全链路一键冒烟巡检脚本（纯标准库，零第三方依赖，不落盘敏感凭据）

用法：
  python portal/smoke_check.py --base-url http://47.112.142.87
  # 可选：携带环境变量 SMOKE_USER / SMOKE_PASS 验证登录态与核心 API（绝不打印明文密码）
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Tuple


def _req(url: str, method: str = "GET", headers: dict | None = None,
         body: bytes | None = None, timeout: float = 8.0) -> Tuple[int, dict, str]:
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, dict(resp.headers), raw
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace") if e.fp else ""
        return e.code, dict(e.headers or {}), raw
    except (http.client.RemoteDisconnected, urllib.error.URLError, ConnectionResetError) as e:
        # Nginx return 444 会直接断开连接，表现为 RemoteDisconnected / ConnectionResetError
        return 444, {}, str(e)


def run_smoke(base_url: str) -> int:
    base = base_url.rstrip("/")
    checks = []

    def record(name: str, ok: bool, detail: str):
        tag = "PASS" if ok else "FAIL"
        print(f"[{tag}] {name}: {detail}")
        checks.append((name, ok, detail))

    # 1) 核心静态与页面入口
    page_cases = [
        ("登录页 /", f"{base}/", 200),
        ("统一工作台 /portal", f"{base}/portal", 200),
        ("品牌图标 /favicon.ico", f"{base}/favicon.ico", 200),
        ("NL2SQL 首页 /nl2sql/", f"{base}/nl2sql/", 200),
        ("旅行规划首页 /trip/", f"{base}/trip/", 200),
        ("短视频指南页 /short-video/", f"{base}/short-video/", 200),
        ("驾校平台指南页 /driving-school/", f"{base}/driving-school/", 200),
    ]
    for title, url, expect in page_cases:
        code, _, _ = _req(url)
        record(title, code == expect, f"HTTP {code} (期望 {expect})")

    # 2) 双后端健康检查
    code, _, body = _req(f"{base}/nl2sql/health")
    ok_nl = code == 200 and '"status":"ok"' in body.replace(" ", "")
    record("NL2SQL 健康检查", ok_nl, f"HTTP {code} {body[:80]}")

    code, _, body = _req(f"{base}/trip/api/trip/health")
    ok_tr = code == 200
    record("Trip-Planner 健康检查", ok_tr, f"HTTP {code} {body[:80]}")

    # 3) 未登录鉴权拦截（401）
    code, _, _ = _req(f"{base}/nl2sql/api/datasources")
    record("NL2SQL 未登录拦截", code == 401, f"HTTP {code} (期望 401)")

    code, _, _ = _req(f"{base}/trip/api/trip/trips")
    record("Trip-Planner 未登录拦截", code == 401, f"HTTP {code} (期望 401)")

    # 4) 恶意扫描静音拦截（Nginx return 444 / 403 / 404 均视为安全拦截，绝不可 200）
    for probe in ("/.env", "/.git/config", "/wp-login.php"):
        code, _, _ = _req(f"{base}{probe}")
        record(f"恶意扫描拦截 {probe}", code in (444, 403, 404), f"HTTP {code}")

    # 5) 可选登录态校验（通过环境变量传入，绝不硬编码）
    user = os.getenv("SMOKE_USER", "").strip()
    pwd = os.getenv("SMOKE_PASS", "").strip()
    if user and pwd:
        payload = json.dumps({"username": user, "password": pwd}).encode("utf-8")
        code, _, body = _req(
            f"{base}/nl2sql/api/auth/login",
            method="POST",
            headers={"Content-Type": "application/json"},
            body=payload,
        )
        token = ""
        if code == 200:
            try:
                token = json.loads(body).get("access_token", "")
            except Exception:
                pass
        record("登录签发 JWT", bool(token), f"HTTP {code}")
        if token:
            auth_h = {"Authorization": f"Bearer {token}"}
            c1, _, b1 = _req(f"{base}/nl2sql/api/datasources", headers=auth_h)
            record("已登录数据源列表", c1 == 200 and "items" in b1, f"HTTP {c1}")
            c2, _, b2 = _req(f"{base}/trip/api/trip/trips", headers=auth_h)
            record("已登录云端行程列表", c2 == 200 and "items" in b2, f"HTTP {c2}")

    failed = [c for c in checks if not c[1]]
    print(f"\n巡检完成：{len(checks) - len(failed)}/{len(checks)} 通过")
    return 0 if not failed else 1


def main():
    parser = argparse.ArgumentParser(description="统一 AI 项目平台线上冒烟巡检")
    parser.add_argument("--base-url", default="http://47.112.142.87", help="平台入口地址")
    args = parser.parse_args()
    sys.exit(run_smoke(args.base_url))


if __name__ == "__main__":
    main()
