"""plan 接口限流：按用户 每分钟频率 + 每日配额，按 IP 每日配额。

内存滑动窗口（单进程，重启即清零），阈值可用环境变量覆盖：
  PLAN_RATE_PER_MIN    单用户每分钟最大次数（默认 3）
  PLAN_DAILY_PER_USER  单用户每日配额（默认 20）
  PLAN_DAILY_DEMO      演示账号（role=demo / 用户名 demo）每日配额（默认 5）
  PLAN_DAILY_PER_IP    单 IP 每日配额（默认 50）
超限返回 429。
"""

import os
import time
from typing import Dict, List

from fastapi import HTTPException, Request

RATE_PER_MIN = int(os.getenv("PLAN_RATE_PER_MIN", "3"))
DAILY_PER_USER = int(os.getenv("PLAN_DAILY_PER_USER", "20"))
DAILY_PER_DEMO = int(os.getenv("PLAN_DAILY_DEMO", "5"))
DAILY_PER_IP = int(os.getenv("PLAN_DAILY_PER_IP", "50"))


def client_ip(request: Request) -> str:
    """取真实客户端 IP：仅本机回环反代（127.0.0.1 / ::1）时信任 X-Real-IP，否则取 TCP 对端"""
    peer = request.client.host if request.client else ""
    if peer in ("127.0.0.1", "::1"):
        real = (request.headers.get("X-Real-IP") or "").strip()
        if real:
            return real
    return peer or "unknown"


class PlanRateLimiter:
    def __init__(self):
        self._user_min: Dict[str, List[float]] = {}
        self._user_day: Dict[str, List[float]] = {}
        self._ip_day: Dict[str, List[float]] = {}

    @staticmethod
    def _prune(bucket: List[float], window: float) -> List[float]:
        cutoff = time.time() - window
        return [t for t in bucket if t > cutoff]

    def check(self, username: str, role: str, ip: str) -> None:
        now = time.time()
        is_demo = role == "demo" or username == "demo"

        # 每分钟频率（按用户）
        self._user_min[username] = self._prune(
            self._user_min.get(username, []), 60)
        if len(self._user_min[username]) >= RATE_PER_MIN:
            raise HTTPException(429, "请求过于频繁，请稍后再试")
        self._user_min[username].append(now)

        # 每日配额（按用户；演示账号更严）
        self._user_day[username] = self._prune(
            self._user_day.get(username, []), 86400)
        daily_limit = DAILY_PER_DEMO if is_demo else DAILY_PER_USER
        if len(self._user_day[username]) >= daily_limit:
            raise HTTPException(429, "今日行程生成次数已达上限，请明天再试")
        self._user_day[username].append(now)

        # 每日配额（按 IP）
        self._ip_day[ip] = self._prune(self._ip_day.get(ip, []), 86400)
        if len(self._ip_day[ip]) >= DAILY_PER_IP:
            raise HTTPException(429, "该网络今日调用次数已达上限，请明天再试")
        self._ip_day[ip].append(now)


plan_limiter = PlanRateLimiter()
