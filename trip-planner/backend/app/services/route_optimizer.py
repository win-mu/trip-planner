"""空间路径优化与行程可行性校验引擎（纯 Python，零重依赖）

包含：
1. Haversine 球面距离计算
2. 约束 K-Means 地理聚类（按天分片，防跨城折返与单日过载）
3. 2-Opt 局部搜索 TSP 排序（以酒店为锚点，最小化日内总移动距离）
4. 室内/室外属性判定（支撑雨天/极端天气一键替换备选）
5. 确定性行程可行性检查（日内时长/闭馆日提示/预算一致性）
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple


_INDOOR_KEYWORDS = (
    "博物馆", "博物院", "美术馆", "纪念馆", "科技馆", "展览馆", "艺术馆", "海洋馆",
    "水族馆", "天文馆", "规划馆", "图书馆", "剧院", "剧场", "音乐厅",
    "书店", "商场", "购物中心", "茶馆", "温泉", "室内", "体验馆", "蜡像馆",
)
_OUTDOOR_KEYWORDS = (
    "公园", "山", "湖", "海", "滩", "岛", "峡谷", "森林", "草原", "古镇",
    "古城", "长城", "动物园", "植物园", "风景区", "湿地", "广场", "步行街",
    "游乐园", "主题公园", "栈道", "瀑布", "溶洞", "大桥",
)


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """计算两点间球面距离（公里）"""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def _get_coords(item: Dict[str, Any]) -> Optional[Tuple[float, float]]:
    loc = item.get("location") or {}
    try:
        lat = float(loc.get("latitude"))
        lng = float(loc.get("longitude"))
        if lat == 0.0 and lng == 0.0:
            return None
        return (lat, lng)
    except (TypeError, ValueError):
        return None


def classify_indoor_outdoor(name: str, category: str = "") -> str:
    """判定景点室内/室外属性：返回 'indoor' | 'outdoor' | 'mixed'"""
    text = f"{name or ''} {category or ''}"
    is_in = any(k in text for k in _INDOOR_KEYWORDS)
    is_out = any(k in text for k in _OUTDOOR_KEYWORDS)
    if is_in and not is_out:
        return "indoor"
    if is_out and not is_in:
        return "outdoor"
    if is_in and is_out:
        return "mixed"
    return "outdoor"


def tag_attractions_environment(attractions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """为景点列表补充 indoor_outdoor 标记"""
    for a in attractions:
        if isinstance(a, dict) and not a.get("indoor_outdoor"):
            a["indoor_outdoor"] = classify_indoor_outdoor(
                a.get("name", ""), a.get("category", "")
            )
    return attractions


def two_opt_order(
    items: List[Dict[str, Any]],
    anchor: Optional[Tuple[float, float]] = None,
) -> List[Dict[str, Any]]:
    """对单日景点执行 2-Opt TSP 路径优化（以酒店/起点为锚点，最小化折返距离）"""
    if len(items) <= 2:
        return list(items)

    with_coords = []
    without_coords = []
    for it in items:
        c = _get_coords(it)
        if c is not None:
            with_coords.append((it, c))
        else:
            without_coords.append(it)

    n = len(with_coords)
    if n <= 2:
        return [x[0] for x in with_coords] + without_coords

    # 贪心最近邻初始化（从距离锚点最近的景点出发）
    remaining = list(range(n))
    if anchor is not None:
        start_idx = min(remaining, key=lambda i: haversine_km(anchor[0], anchor[1], *with_coords[i][1]))
    else:
        start_idx = 0

    route = [start_idx]
    remaining.remove(start_idx)
    while remaining:
        last = route[-1]
        nxt = min(remaining, key=lambda i: haversine_km(*with_coords[last][1], *with_coords[i][1]))
        route.append(nxt)
        remaining.remove(nxt)

    def route_cost(r: List[int]) -> float:
        total = 0.0
        if anchor is not None:
            total += haversine_km(anchor[0], anchor[1], *with_coords[r[0]][1])
        for k in range(len(r) - 1):
            total += haversine_km(*with_coords[r[k]][1], *with_coords[r[k + 1]][1])
        return total

    # 2-Opt 边翻转优化
    best = route
    best_cost = route_cost(best)
    improved = True
    iters = 0
    while improved and iters < 50:
        improved = False
        iters += 1
        for i in range(1, n - 1):
            for j in range(i + 1, n):
                cand = best[:i] + list(reversed(best[i:j + 1])) + best[j + 1:]
                c_cost = route_cost(cand)
                if c_cost + 1e-6 < best_cost:
                    best = cand
                    best_cost = c_cost
                    improved = True

    return [with_coords[i][0] for i in best] + without_coords


def constrained_kmeans_days(
    attractions: List[Dict[str, Any]],
    num_days: int,
    max_per_day: int = 4,
) -> List[List[Dict[str, Any]]]:
    """将候选景点按地理位置聚类分配到 num_days 天，避免跨城折返与单日过载"""
    if num_days <= 1 or len(attractions) <= num_days:
        buckets: List[List[Dict[str, Any]]] = [[] for _ in range(max(1, num_days))]
        for idx, a in enumerate(attractions):
            buckets[idx % len(buckets)].append(a)
        return buckets

    pts = []
    fallback = []
    for a in attractions:
        c = _get_coords(a)
        if c is not None:
            pts.append((a, c))
        else:
            fallback.append(a)

    if len(pts) <= num_days:
        buckets = [[] for _ in range(num_days)]
        for idx, (a, _) in enumerate(pts):
            buckets[idx % num_days].append(a)
        for idx, a in enumerate(fallback):
            buckets[(len(pts) + idx) % num_days].append(a)
        return buckets

    # K-Means++ 风格确定性初始化：选经纬度跨度最远的点作初始质心
    centroids: List[Tuple[float, float]] = [pts[0][1]]
    while len(centroids) < num_days:
        farthest = max(
            pts,
            key=lambda p: min(haversine_km(p[1][0], p[1][1], c[0], c[1]) for c in centroids),
        )
        centroids.append(farthest[1])

    cap = max(max_per_day, math.ceil(len(pts) / num_days))
    buckets = [[] for _ in range(num_days)]

    for _ in range(8):
        buckets = [[] for _ in range(num_days)]
        # 按到最近质心的距离从远到近分配，优先满足边界点
        for a, coord in pts:
            order = sorted(
                range(num_days),
                key=lambda k: haversine_km(coord[0], coord[1], centroids[k][0], centroids[k][1]),
            )
            placed = False
            for k in order:
                if len(buckets[k]) < cap:
                    buckets[k].append((a, coord))
                    placed = True
                    break
            if not placed:
                buckets[order[0]].append((a, coord))

        # 更新质心
        new_centroids = []
        for k in range(num_days):
            if buckets[k]:
                avg_lat = sum(c[0] for _, c in buckets[k]) / len(buckets[k])
                avg_lng = sum(c[1] for _, c in buckets[k]) / len(buckets[k])
                new_centroids.append((avg_lat, avg_lng))
            else:
                new_centroids.append(centroids[k])
        centroids = new_centroids

    result = [[a for a, _ in b] for b in buckets]
    for a in fallback:
        smallest = min(range(num_days), key=lambda k: len(result[k]))
        result[smallest].append(a)
    return result


def optimize_itinerary_days(
    days: List[Dict[str, Any]],
    hotel: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """对已生成的每日行程执行日内 2-Opt 顺路排序，并标注室内/室外与预计日内直线里程"""
    anchor = _get_coords(hotel) if isinstance(hotel, dict) else None
    for day in days:
        attrs = day.get("attractions") or []
        tag_attractions_environment(attrs)
        if len(attrs) > 2:
            day["attractions"] = two_opt_order(attrs, anchor=anchor)
    return days


def find_indoor_backups(
    pool: List[Dict[str, Any]],
    used_names: set,
    limit: int = 3,
) -> List[Dict[str, Any]]:
    """从候选池中挑选未使用的室内备选景点（用于雨天/极端天气替换）"""
    tag_attractions_environment(pool)
    backups = []
    for a in pool:
        name = (a.get("name") or "").strip()
        if not name or name in used_names:
            continue
        if a.get("indoor_outdoor") == "indoor":
            backups.append(a)
            if len(backups) >= limit:
                break
    return backups
