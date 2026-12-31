"""景点配图服务：多源国内直连免 Key 搜图（360 图片 → Bing 国内 → 百度图片）+ 智能关键词清洗 + 内存缓存

设计要点：
1. 关键词清洗：剥离高德 POI 常见噪声后缀（如 "(北门)"、"-游客中心"、"售票处"），并结合城市名构造多级查询词；
2. 多源降级：360(image.so.com) → Bing(cn.bing.com/images/async) → 百度(image.baidu.com/search/acjson)，全部国内可达免 Key；
3. 链接质检：放行合法图床（含带 query 参数的 CDN 链接），过滤防盗链/占位/小图标/SVG 链接；
4. 内存 TTL 缓存：避免同景点反复请求外网，显著降低规划延迟；任何失败返回 None，绝不阻断主流程。
"""
from __future__ import annotations

import html
import json
import logging
import re
import threading
import time
import urllib.parse
import urllib.request
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)

_TIMEOUT = 5
_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
_OK_EXT = (".jpg", ".jpeg", ".png", ".webp")
# 已知易防盗链、水印、纯图标或非实景域名黑名单
_BLOCKED_HOSTS = (
    "mmbiz.qpic.cn",
    "wx.qlogo.cn",
    "thirdwx.qlogo.cn",
    "bpic.588ku.com",
    "img95.699pic.com",
    "pic.616pic.com",
    "cdn-icons-png.flaticon.com",
)
# 已知免后缀/带参也稳定返回高质量图片的常见图床域名
_TRUSTED_IMG_HOSTS = (
    "qcloudimg.com",
    "alicdn.com",
    "bdimg.com",
    "bcebos.com",
    "bing.net",
    "mm.bing.net",
    "qhimg.com",
    "sohu.com",
    "sinaimg.cn",
    "dimg04.c-ctrip.com",
    "dimg05.c-ctrip.com",
    "youimg1.c-ctrip.com",
    "n1-q.mafengwo.net",
    "b1-q.mafengwo.net",
    "p1-q.mafengwo.net",
    "autonavi.com",
    "amap.com",
)

# 简单线程安全 TTL 缓存：key -> (expire_ts, url_or_none)
_CACHE_LOCK = threading.Lock()
_CACHE: dict[str, Tuple[float, Optional[str]]] = {}
_CACHE_TTL_HIT = 24 * 3600
_CACHE_TTL_MISS = 1800
_CACHE_MAX = 500


def clean_attraction_name(name: str) -> str:
    """清洗高德 POI 名称中的噪声后缀，提高搜图命中率"""
    s = (name or "").strip()
    if not s:
        return ""
    # 去掉中英文括号内的出入口/分馆说明，如 西湖风景名胜区(北门) -> 西湖风景名胜区
    s = re.sub(r"[\(（][^\)）]{1,20}[\)）]", "", s)
    # 去掉横杠后的门/中心/停车场等附属设施
    s = re.sub(
        r"[-—·](?:[东西南北中]门|正门|入口|出口|游客中心|服务中心|售票处|停车场|码头|缆车站).*$",
        "",
        s,
    )
    # 去掉尾部常见附属词
    s = re.sub(r"(?:游客中心|售票处|停车场|[东西南北]门)$", "", s)
    return s.strip() or name.strip()


def build_search_queries(name: str, city: str = "") -> List[str]:
    """按精准度从高到低构造搜图关键词列表"""
    raw = (name or "").strip()
    clean = clean_attraction_name(raw)
    city_clean = re.sub(r"市$", "", (city or "").strip())

    queries: List[str] = []
    if city_clean and city_clean not in clean:
        queries.append(f"{city_clean} {clean} 景点")
    else:
        queries.append(f"{clean} 景点")

    if clean != raw and len(clean) >= 2:
        queries.append(f"{clean} 风景")
    elif city_clean and city_clean not in clean:
        queries.append(f"{city_clean} {clean}")
    else:
        queries.append(f"{clean} 旅游")

    # 去重保序
    seen = set()
    out: List[str] = []
    for q in queries:
        q = q.strip()
        if q and q not in seen:
            seen.add(q)
            out.append(q)
    return out


def _acceptable(url: str, width: int = 0, height: int = 0) -> bool:
    """过滤无效、过小、防盗链或明显非图片的 URL"""
    if not url or not url.startswith(("http://", "https://")):
        return False
    low = url.lower()
    if any(bad in low for bad in (".svg", ".gif", "logo", "icon", "avatar", "qrcode")):
        return False
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if not host or any(host.endswith(b) for b in _BLOCKED_HOSTS):
        return False
    # 若提供尺寸信息，过滤极小缩略图或极端细长条
    if width and height:
        if width < 240 or height < 160:
            return False
        ratio = max(width / height, height / width)
        if ratio > 3.2:
            return False
    path = parsed.path.lower()
    if any(path.endswith(ext) for ext in _OK_EXT):
        return True
    if any(host.endswith(h) for h in _TRUSTED_IMG_HOSTS):
        return True
    return False


def _search_so360(query: str) -> Optional[str]:
    """源 1：360 图片搜索（免 Key、国内直连）"""
    q = urllib.parse.quote(query)
    url = f"https://image.so.com/j?q={q}&src=srp&sn=0&pn=12"
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA,
        "Referer": "https://image.so.com/",
    })
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
        for item in data.get("list") or []:
            w = int(item.get("width") or 0)
            h = int(item.get("height") or 0)
            for candidate in (item.get("img"), item.get("thumb_bak"), item.get("thumb")):
                if candidate and _acceptable(candidate, w, h):
                    return candidate
    except Exception as e:
        logger.debug("360 搜图失败[%s]: %s", query, e)
    return None


def _search_bing_cn(query: str) -> Optional[str]:
    """源 2：Bing 国内图片异步接口（免 Key、国内直连）"""
    q = urllib.parse.quote(query)
    url = f"https://cn.bing.com/images/async?q={q}&first=0&count=12&mmasync=1"
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA,
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Referer": "https://cn.bing.com/images/",
    })
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            body = resp.read().decode("utf-8", "replace")
        # 提取 m="{...&quot;murl&quot;:&quot;https://...&quot;...}" 中的原图 URL
        for m in re.finditer(r'murl&quot;:&quot;(https?://[^&]+?)&quot;', body):
            cand = html.unescape(m.group(1)).replace("\\/", "/")
            if _acceptable(cand):
                return cand
        for m in re.finditer(r'"murl":"(https?://[^"]+?)"', body):
            cand = m.group(1).replace("\\/", "/")
            if _acceptable(cand):
                return cand
    except Exception as e:
        logger.debug("Bing 搜图失败[%s]: %s", query, e)
    return None


def _search_baidu(query: str) -> Optional[str]:
    """源 3：百度图片搜索 JSON 接口（免 Key、国内直连兜底）"""
    q = urllib.parse.quote(query)
    url = (
        f"https://image.baidu.com/search/acjson?tn=resultjson_com&ipn=rj"
        f"&word={q}&pn=0&rn=12"
    )
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA,
        "Referer": "https://image.baidu.com/",
        "Accept": "application/json, text/plain, */*",
    })
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            raw = resp.read().decode("utf-8", "replace")
        data = json.loads(raw)
        for item in data.get("data") or []:
            if not isinstance(item, dict):
                continue
            w = int(item.get("width") or 0)
            h = int(item.get("height") or 0)
            for candidate in (item.get("middleURL"), item.get("thumbURL"), item.get("hoverURL")):
                if candidate and _acceptable(candidate, w, h):
                    return candidate
    except Exception as e:
        logger.debug("百度搜图失败[%s]: %s", query, e)
    return None


def _cache_get(key: str) -> Tuple[bool, Optional[str]]:
    now = time.time()
    with _CACHE_LOCK:
        entry = _CACHE.get(key)
        if entry and entry[0] > now:
            return True, entry[1]
        if entry:
            _CACHE.pop(key, None)
    return False, None


def _cache_set(key: str, val: Optional[str]):
    ttl = _CACHE_TTL_HIT if val else _CACHE_TTL_MISS
    with _CACHE_LOCK:
        if len(_CACHE) >= _CACHE_MAX:
            # 淘汰最早写入的 20%
            for k in list(_CACHE.keys())[: _CACHE_MAX // 5]:
                _CACHE.pop(k, None)
        _CACHE[key] = (time.time() + ttl, val)


def get_photo_url(name: str, city: str = "") -> Optional[str]:
    """按景点名（可选城市）多源搜图，返回第一张高质量可用图片 URL；失败返回 None"""
    if not name or not name.strip():
        return None
    # 假数据名（xx景点1）没有搜索意义，直接放弃
    if re.search(r"景点\d+$", name.strip()):
        return None

    cache_key = f"{(city or '').strip()}::{name.strip()}"
    hit, cached = _cache_get(cache_key)
    if hit:
        return cached

    queries = build_search_queries(name, city=city)
    providers = (
        ("360", _search_so360),
        ("bing", _search_bing_cn),
        ("baidu", _search_baidu),
    )

    for q in queries:
        for pname, fn in providers:
            img = fn(q)
            if img:
                logger.info("配图命中[%s][%s -> %s]: %s", pname, name, q, img[:80])
                _cache_set(cache_key, img)
                return img

    logger.info("配图多源均无合适结果: %s (city=%s)", name, city)
    _cache_set(cache_key, None)
    return None
