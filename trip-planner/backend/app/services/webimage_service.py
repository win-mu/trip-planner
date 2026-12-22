"""景点配图服务：360 图片搜索（免 Key、国内直连）

方案说明（替代 Unsplash / 维基）：
- 维基百科 API 从国内服务器不可达（实测超时），Unsplash 需要注册 Key
- image.so.com 免 Key、国内可达，按景点名搜图取第一张合适的
- 任何失败返回 None，前端继续用占位样式，绝不阻断主流程
"""
from __future__ import annotations

import json
import logging
import re
import urllib.parse
import urllib.request
from typing import Optional

logger = logging.getLogger(__name__)

_TIMEOUT = 6
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
_OK_EXT = (".jpg", ".jpeg", ".png", ".webp")


def _acceptable(url: str) -> bool:
    """过滤明显不合适的链接：无图后缀、过小的缩略图域名等"""
    if not url or not url.startswith(("http://", "https://")):
        return False
    path = urllib.parse.urlparse(url).path.lower()
    return any(path.endswith(ext) for ext in _OK_EXT)


def get_photo_url(name: str) -> Optional[str]:
    """按景点名搜图，返回第一张可用图片 URL；失败返回 None"""
    if not name or not name.strip():
        return None
    # 假数据名（xx景点1）没有搜索意义，直接放弃
    if re.search(r"景点\d+$", name.strip()):
        return None

    query = urllib.parse.quote(f"{name} 景点")
    url = f"https://image.so.com/j?q={query}&src=srp&sn=0&pn=10"
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA,
        "Referer": "https://image.so.com/",
    })
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
        for item in data.get("list") or []:
            img = item.get("img") or item.get("thumb") or ""
            if _acceptable(img):
                logger.info("配图命中[%s]: %s", name, img[:80])
                return img
        logger.info("配图无合适结果: %s", name)
        return None
    except Exception as e:
        logger.warning("配图搜索失败[%s]: %s", name, e)
        return None
