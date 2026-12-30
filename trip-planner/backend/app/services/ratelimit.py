"""plan 接口限流：按用户 每分钟频率 + 每日配额，按 IP 每日配额（线程安全）。

内存滑动窗口（单进程，重启即清零），阈值可用环境变量覆盖：
  PLAN_RATE_PER_MIN    单用户每分钟最大次数（默认 3）
  PLAN_DAILY_PER_USER  单用户每日配额（默认 20）
  PLAN_DAILY_DEMO      演示账号（role=demo / 用户名 demo）每日配额（默认 5）
  PLAN_DAILY_PER_IP    单 IP 每日配额（默认 50）
  TRUSTED_PROXIES      额外可信代理网段/IP（逗号分隔，与 DatabaseAgent 对齐）
超限返回 429。
"""

import logging
import os
import threading
import time
from ipaddress import ip_address, ip_network
from typing import Dict, List

from fastapi import HTTPException, Request

logger = logging.getLogger(__name__)

RATE_PER_MIN = int(os.getenv("PLAN_RATE_PER_MIN", "3"))
DAILY_PER_USER = int(os.getenv("PLAN_DAILY_PER_USER", "20"))
DAILY_PER_DEMO = int(os.getenv("PLAN_DAILY_DEMO", "5"))
DAILY_PER_IP = int(os.getenv("PLAN_DAILY_PER_IP", "50"))

# 与 DatabaseAgent/server.py 对齐的可信代理白名单
_TRUSTED_NETS = [
    ip_network("127.0.0.0/8"),
    ip_network("::1/128"),
    ip_network("172.16.0.0/12"),  # Docker 容器默认网段
]
for _p in filter(None, (x.strip() for x in os.getenv("TRUSTED_PROXIES", "").split(","))):
    try:
        _TRUSTED_NETS.append(ip_network(_p, strict=False))
    except ValueError:
        logger.warning("TRUSTED_PROXIES 忽略非法网段: %s", _p)


def _is_trusted_proxy(host: str) -> bool:
    try:
        addr = ip_address(host)
    except ValueError:
        return False
    return any(addr in net for net in _TRUSTED_NETS)


def client_ip(request: Request) -> str:
    """取真实客户端 IP：仅可信代理网段信任 X-Real-IP / X-Forwarded-For 末位"""
    peer = request.client.host if request.client else ""
    if peer and _is_trusted_proxy(peer):
        real = (request.headers.get("X-Real-IP") or "").strip()
        if real:
            try:
                ip_address(real)
                return real
            except ValueError:
                pass
        xff = request.headers.get("X-Forwarded-For", "")
        if xff:
            last = xff.split(",")[-1].strip()
            try:
                ip_address(last)
                return last
            except ValueError:
                pass
    return peer or "unknown"


class PlanRateLimiter:
    def __init__(self):
        self._lock = threading.Lock()
        self._user_min: Dict[str, List[float]] = {}
        self._user_day: Dict[str, List[float]] = {}
        self._ip_day: Dict[str, List[float]] = {}

    @staticmethod
    def _prune(bucket: List[float], window: float, now: float) -> List[float]:
        cutoff = now - window
        return [t for t in bucket if t > cutoff]

    def check(self, username: str, role: str, ip: str) -> None:
        now = time.time()
        is_demo = role == "demo" or username == "demo"

        with self._lock:
            # 每分钟频率（按用户）
            u_min = self._prune(self._user_min.get(username, []), 60, now)
            if len(u_min) >= RATE_PER_MIN:
                self._user_min[username] = u_min
                raise HTTPException(429, "请求过于频繁，请稍后再试")

            # 每日配额（按用户；演示账号更严）
            u_day = self._prune(self._user_day.get(username, []), 86400, now)
            daily_limit = DAILY_PER_DEMO if is_demo else DAILY_PER_USER
            if len(u_day) >= daily_limit:
                self._user_day[username] = u_day
                raise HTTPException(429, "今日行程生成次数已达上限，请明天再试")

            # 每日配额（按 IP）
            i_day = self._prune(self._ip_day.get(ip, []), 86400, now)
            if len(i_day) >= DAILY_PER_IP:
                self._ip_day[ip] = i_day
                raise HTTPException(429, "该网络今日调用次数已达上限，请明天再试")

            # 全部校验通过后再原子记账（避免被 IP 拦截时误扣用户配额）
            u_min.append(now)
            u_day.append(now)
            i_day.append(now)
            self._user_min[username] = u_min
            self._user_day[username] = u_day
            self._ip_day[ip] = i_day


plan_limiter = PlanRateLimiter()
