"""旅行预算确定性核算与明细对账模块

解决「预算一眼假」的根因：
1. 引入城市消费分级系数（一线 / 新一线 / 热门旅游城市 / 普通城市），避免一线与三线同价；
2. 酒店费用与选定酒店每晚单价严格绑定，并按 ceil(人数/2) 计算间数，include_hotel=False 时强制归零；
3. 每日早/中/晚餐单价按「档位 × 城市系数 × 餐饮偏好」动态计算并回写到每日 meal.estimated_cost，
   使「总餐饮预算」与「每日三餐明细之和 × 人数」100% 严丝合缝；
4. 当地交通费按交通方式（公共交通/打车/自驾）+ 人数/车次 + 城市系数核算；
5. 门票费用按去重景点实际单价 × 人数核算，总价 = 四项明细之和，杜绝拍脑袋凑数。
"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Tuple

# 城市消费分级系数
_TIER1_CITIES = {
    "北京", "上海", "深圳", "广州", "香港", "澳门", "三亚",
}
_NEW_TIER1_AND_HOT = {
    "杭州", "成都", "南京", "苏州", "武汉", "重庆", "西安", "厦门",
    "青岛", "宁波", "长沙", "天津", "大连", "珠海", "丽江", "大理",
    "拉萨", "九寨沟", "张家界", "黄山", "桂林", "乌鲁木齐", "哈尔滨",
}
_TIER3_LOW = {
    "洛阳", "开封", "南昌", "兰州", "银川", "西宁", "贵阳", "南宁",
    "太原", "石家庄", "长春", "沈阳", "合肥", "郑州", "徐州", "扬州",
}

# 各档位基准单价（基准城市系数 = 1.0）
# 餐饮：(早餐, 午餐, 晚餐) 元/人/天；酒店：(最低, 基准, 最高) 元/间/晚
_LEVEL_BASE: Dict[str, Dict[str, Any]] = {
    "经济": {
        "meals": (15, 35, 45),          # 约 95 元/人/天
        "hotel": (140, 210, 320),       # 元/间/晚
        "transit_public": 18,           # 公共交通 元/人/天
        "transit_taxi": 70,             # 打车/网约车 元/车/天
        "transit_drive": 95,            # 自驾油费+停车 元/车/天
    },
    "舒适": {
        "meals": (25, 60, 85),          # 约 170 元/人/天
        "hotel": (280, 420, 680),       # 元/间/晚
        "transit_public": 28,
        "transit_taxi": 110,
        "transit_drive": 135,
    },
    "豪华": {
        "meals": (50, 130, 210),        # 约 390 元/人/天
        "hotel": (680, 1080, 2400),     # 元/间/晚
        "transit_public": 45,
        "transit_taxi": 180,
        "transit_drive": 220,
    },
}


def get_city_cost_factor(city: str) -> Tuple[float, str]:
    """返回 (城市消费系数, 档级说明)"""
    c = re.sub(r"市$", "", (city or "").strip())
    if c in _TIER1_CITIES:
        return 1.32, "一线/高消费旅游城市"
    if c in _NEW_TIER1_AND_HOT:
        return 1.12, "新一线/热门旅游城市"
    if c in _TIER3_LOW:
        return 0.88, "性价比旅游城市"
    return 1.00, "标准消费城市"


def _round5(val: float) -> int:
    """取整到最接近的 5 元，观感自然且避免 137.4 这类奇怪尾数"""
    return max(0, int(round(val / 5.0) * 5))


def _round10(val: float) -> int:
    return max(0, int(round(val / 10.0) * 10))


def _infer_level(budget_level: str, accommodation: str) -> str:
    lvl = (budget_level or "").strip()
    if lvl in _LEVEL_BASE:
        return lvl
    acc = (accommodation or "").strip()
    if any(k in acc for k in ("豪华", "五星", "高档", "度假")):
        return "豪华"
    if any(k in acc for k in ("经济", "青旅", "快捷", "民宿")):
        return "经济"
    return "舒适"


def _meal_pref_multiplier(food_preference: str) -> float:
    fp = (food_preference or "").strip()
    if not fp:
        return 1.0
    if any(k in fp for k in ("高端", "米其林", "黑珍珠", "海鲜", "日料", "私房")):
        return 1.25
    if any(k in fp for k in ("小吃", "街头", "夜市", "省钱", "素食")):
        return 0.85
    return 1.05


def _haversine_km(p1: Dict[str, Any], p2: Dict[str, Any]) -> float:
    try:
        lon1, lat1 = float(p1["longitude"]), float(p1["latitude"])
        lon2, lat2 = float(p2["longitude"]), float(p2["latitude"])
    except (KeyError, TypeError, ValueError):
        return 0.0
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    )
    return 2 * r * math.asin(min(1.0, math.sqrt(max(0.0, a))))


def _estimate_daily_distance_km(day: Dict[str, Any]) -> float:
    """估算单日景点之间的移动总距离（公里），用于校验当地交通费"""
    pts: List[Dict[str, Any]] = []
    hotel = day.get("hotel")
    if isinstance(hotel, dict) and isinstance(hotel.get("location"), dict):
        pts.append(hotel["location"])
    for a in day.get("attractions") or []:
        if isinstance(a, dict) and isinstance(a.get("location"), dict):
            pts.append(a["location"])
    if len(pts) < 2:
        return 8.0
    dist = sum(_haversine_km(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
    # 城市道路绕行系数约 1.35，单日封顶 120 km 防止异常坐标污染
    return min(120.0, max(4.0, dist * 1.35))


def calibrate_hotel_nightly_price(
    hotel: Optional[Dict[str, Any]],
    city: str,
    budget_level: str,
    accommodation: str,
) -> int:
    """结合城市系数与档位校准酒店每晚单价，并同步修正 price_range"""
    factor, _ = get_city_cost_factor(city)
    level = _infer_level(budget_level, accommodation)
    lo, mid, hi = _LEVEL_BASE[level]["hotel"]
    lo_c, mid_c, hi_c = _round10(lo * factor), _round10(mid * factor), _round10(hi * factor)

    raw_cost = None
    if isinstance(hotel, dict):
        try:
            v = int(hotel.get("estimated_cost") or 0)
            if v > 0:
                raw_cost = v
        except (TypeError, ValueError):
            raw_cost = None

    if raw_cost is not None:
        # 若 LLM 给的酒店价落在合理区间内则尊重它，超出合理区间则拉回边界
        nightly = max(lo_c, min(raw_cost, hi_c))
        nightly = _round10(nightly)
    else:
        nightly = mid_c

    if isinstance(hotel, dict):
        hotel["estimated_cost"] = nightly
        r_lo = _round10(max(80, nightly * 0.85))
        r_hi = _round10(nightly * 1.2)
        hotel["price_range"] = f"{r_lo}-{r_hi}元/晚"
    return nightly


def reconcile_budget(
    itinerary: Dict[str, Any],
    *,
    city: str,
    travel_days: int,
    people_count: int,
    budget_level: str,
    transportation: str,
    accommodation: str,
    food_preference: str = "",
    include_hotel: bool = True,
    include_ticket: bool = True,
    price_type: str = "总价",
    ticket_details: Optional[List[Dict[str, Any]]] = None,
    hotels: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    确定性核算整份行程预算，并回写每日三餐与酒店单价，保证：
    - 明细加总 100% 等于总预算；
    - 城市消费档位、人数、间数、晚数、交通方式全部联动。
    """
    days_list = itinerary.get("days") or []
    effective_days = max(1, int(travel_days or len(days_list) or 1))
    nights = max(0, effective_days - 1)
    people = max(1, int(people_count or 1))
    rooms = math.ceil(people / 2)

    factor, tier_label = get_city_cost_factor(city)
    level = _infer_level(budget_level, accommodation)
    base = _LEVEL_BASE[level]

    # 1) 门票总费用（严格按去重景点单价 × 人数）
    resolved_tickets = list(ticket_details or [])
    if include_ticket:
        total_attractions = sum(max(0, int(t.get("price") or 0)) for t in resolved_tickets) * people
    else:
        total_attractions = 0

    # 2) 酒店总费用（严格与选定酒店单价 × 晚数 × 间数绑定）
    primary_hotel = None
    if days_list and isinstance(days_list[0].get("hotel"), dict):
        primary_hotel = days_list[0]["hotel"]
    elif hotels and isinstance(hotels[0], dict):
        primary_hotel = hotels[0]

    nightly_price = calibrate_hotel_nightly_price(primary_hotel, city, level, accommodation)
    # 同步所有天的酒店单价展示
    for day in days_list:
        if isinstance(day.get("hotel"), dict):
            day["hotel"]["estimated_cost"] = nightly_price
            if primary_hotel and primary_hotel.get("price_range"):
                day["hotel"]["price_range"] = primary_hotel["price_range"]

    total_hotels = (nightly_price * nights * rooms) if (include_hotel and nights > 0) else 0

    # 3) 餐饮总费用（按档位×城市×偏好计算每人早/中/晚单价，回写每日 meals 并精确汇总）
    meal_mult = factor * _meal_pref_multiplier(food_preference)
    b_unit = _round5(base["meals"][0] * meal_mult)
    l_unit = _round5(base["meals"][1] * meal_mult)
    d_unit = _round5(base["meals"][2] * meal_mult)
    unit_by_type = {"breakfast": b_unit, "lunch": l_unit, "dinner": d_unit}

    per_person_meals_sum = 0
    if days_list:
        for day in days_list:
            day_meals = day.get("meals") or []
            if not day_meals:
                per_person_meals_sum += b_unit + l_unit + d_unit
                continue
            for m in day_meals:
                mtype = str(m.get("type") or "").lower()
                cost = unit_by_type.get(mtype, l_unit)
                m["estimated_cost"] = cost
                per_person_meals_sum += cost
    else:
        per_person_meals_sum = (b_unit + l_unit + d_unit) * effective_days

    total_meals = per_person_meals_sum * people

    # 4) 当地交通费（按交通方式 + 每日移动距离 + 城市系数）
    trans = (transportation or "公共交通").strip()
    cars = math.ceil(people / 4)
    total_trans_raw = 0.0
    if days_list:
        for day in days_list:
            km = _estimate_daily_distance_km(day)
            if any(k in trans for k in ("自驾", "租车")):
                # 油费/电费 + 景区停车费
                day_cost = max(base["transit_drive"] * factor, km * 1.1 + 45 * factor) * cars
            elif any(k in trans for k in ("打车", "网约车", "包车", "专车")):
                # 打车按约 3.0~3.8 元/公里，按车次计费
                day_cost = max(base["transit_taxi"] * factor, km * 3.2 * factor) * cars
            elif "步行" in trans:
                day_cost = 10 * factor * people
            else:
                # 公共交通（地铁+公交+偶发短途打车）按人数计费
                day_cost = (base["transit_public"] + min(km, 40) * 0.45) * factor * people
            total_trans_raw += day_cost
    else:
        total_trans_raw = base["transit_public"] * factor * effective_days * people

    total_transportation = _round10(total_trans_raw)

    # 5) 汇总与人均
    total_cost = total_attractions + total_hotels + total_meals + total_transportation
    per_person = int(round(total_cost / people))
    display_cost = per_person if price_type == "人均" else total_cost

    hotel_note = (
        f"住宿 {nights}晚×{rooms}间（约{nightly_price}元/晚）"
        if (include_hotel and nights > 0)
        else "不含住宿"
    )
    breakdown_note = (
        f"按{tier_label}（系数{factor:.2f}）· {level}档核算：{hotel_note}、"
        f"餐饮约{b_unit + l_unit + d_unit}元/人/天、当地{trans}（不含往返大交通）"
    )

    return {
        "ticket_details": resolved_tickets,
        "total_attractions": total_attractions,
        "total_hotels": total_hotels,
        "total_meals": total_meals,
        "total_transportation": total_transportation,
        "total": total_cost,
        "per_person_cost": per_person,
        "display_cost": display_cost,
        "price_type": price_type,
        "hotel_nightly_price": nightly_price if include_hotel else 0,
        "rooms": rooms if (include_hotel and nights > 0) else 0,
        "nights": nights,
        "city_cost_factor": factor,
        "breakdown_note": breakdown_note,
    }
