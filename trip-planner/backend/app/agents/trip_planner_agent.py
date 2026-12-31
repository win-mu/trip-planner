"""
基于LangGraph的旅游规划多智能体系统
LLM决策 + 高德API数据
"""
import uuid
import logging
import json
from typing import Literal, TypedDict, Annotated, Sequence, Optional
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_core.tools import tool
import os
from dotenv import load_dotenv

from ..services.llm_service import get_llm
from ..services.amap_service import get_amap_service
from ..services.qianfan_service import get_qianfan_service
from ..services.webimage_service import get_photo_url as webimage_search
from ..services.budget_calculator import reconcile_budget, calibrate_hotel_nightly_price
from ..models.schemas import TripRequest, TripPlan, DayPlan, Attraction, Meal, WeatherInfo, Location, Hotel
from ..config import get_settings

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============ 状态定义 ============
class TripState(TypedDict):
    """旅行规划状态"""
    messages: Annotated[Sequence[BaseMessage], "对话消息"]  # 保存对话历史，Agent之间传递信息
    current_step: str  # 当前工作流阶段（attraction_search/weather_query/hotel_search/itinerary_generation/final_output）

    # 用户输入
    city: str  # 目的地城市
    start_date: str  # 开始日期 YYYY-MM-DD
    end_date: str  # 结束日期 YYYY-MM-DD
    travel_days: int  # 旅行天数
    transportation: str  # 交通方式（公共交通/自驾等）
    accommodation: str  # 住宿偏好（经济型酒店/豪华酒店等）
    preferences: list  # 旅行偏好标签，如["历史文化", "美食"]
    free_text_input: str  # 用户的额外要求
    feedback: str  # 对上一版行程的不满意点（修订版生成时使用，可为空）

    # 预算估算相关
    origin: str  # 出发地
    people_count: int  # 出行人数
    budget_level: str  # 预算档位（经济/舒适/豪华）
    food_preference: str  # 餐饮偏好
    include_hotel: bool  # 是否含住宿
    include_ticket: bool  # 是否含门票
    price_type: str  # 价格展示口径（人均/总价）

    # 搜索结果（由各节点依次填充）
    attractions: list  # 景点搜索结果列表，每项包含name/address/location等
    weather_info: list  # 天气查询结果列表，每项包含date/day_weather/day_temp等
    hotels: list  # 酒店搜索结果列表，每项包含name/address/location/price_range等

    # LLM决策
    search_keywords: str  # LLM根据用户偏好决定的搜索关键词

    # 最终结果（由itinerary_generation_node生成）
    itinerary: dict  # 完整行程计划，包含days/weather_info/budget等
    budget: dict  # 预算明细，包含门票/酒店/餐饮/交通各项费用
    overall_suggestions: str  # LLM生成的总体旅行建议


# ============ 节点函数 ============

def attraction_search_node(state: TripState) -> dict:
    """景点搜索节点 - LLM决定搜什么关键词"""
    city = state.get("city", "北京")
    preferences = state.get("preferences", [])
    free_text = state.get("free_text_input", "")
    feedback = (state.get("feedback") or "").strip()

    # 让LLM决定搜索关键词
    llm = get_llm()
    prompt = f"""你是旅行规划助手。用户想去{city}旅行，偏好是{preferences}，额外要求：{free_text or '无'}

请根据用户偏好，返回1-3个高德地图搜索关键词（用逗号分隔），用于搜索合适的景点。
例如：历史文化,博物馆,自然风光

只返回关键词，不要其他内容："""

    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        keywords = response.content.strip()
        print(f"LLM决策搜索关键词: {keywords}")
    except Exception as e:
        logger.error(f"LLM决策失败: {e}")
        keywords = " ".join(preferences) if preferences else "景点"

    # 调用高德API搜索
    amap = get_amap_service()
    all_attractions = []

    for keyword in keywords.split(","):
        keyword = keyword.strip()
        if keyword:
            pois = amap.search_poi(keyword, city)
            for poi in pois[:3]:
                # 获取景点图片
                photos = amap.get_poi_photos(poi.id)
                image_url = photos[0] if photos else ""

                all_attractions.append({
                    "name": poi.name, "address": poi.address,
                    "location": {"longitude": poi.location.longitude, "latitude": poi.location.latitude},
                    "visit_duration": 120, "description": poi.name,
                    "category": poi.type, "ticket_price": 0, "poi_id": poi.id,
                    "image_url": image_url
                })

    # 去重
    seen = set()
    unique_attractions = []
    for a in all_attractions:
        if a["name"] not in seen:
            seen.add(a["name"])
            unique_attractions.append(a)

    # --- 选点策略：强优先有图的景点（多源补图 + 按天数动态扩池） ---
    travel_days = max(1, int(state.get("travel_days", 3) or 3))
    target_with_img = max(6, min(travel_days * 2 + 2, 14))

    # 1) 高德没图的，用多源图搜（360 -> Bing -> 百度，带城市名）补一次
    for a in unique_attractions:
        if not a.get("image_url"):
            a["image_url"] = webimage_search(a.get("name", ""), city=city) or ""

    # 2) 有图的还不够行程所需 → 追加多组通用关键词扩大候选池，优先补足有图景点
    with_img = [a for a in unique_attractions if a.get("image_url")]
    if len(with_img) < target_with_img:
        for kw in (f"{city}著名景点", f"{city}必去景点", f"{city}地标", f"{city}旅游"):
            if len(with_img) >= target_with_img:
                break
            for poi in (amap.search_poi(kw, city) or [])[:5]:
                if poi.name in seen:
                    continue
                seen.add(poi.name)
                photos = amap.get_poi_photos(poi.id)
                img = photos[0] if photos else (webimage_search(poi.name, city=city) or "")
                cand = {
                    "name": poi.name, "address": poi.address,
                    "location": {"longitude": poi.location.longitude, "latitude": poi.location.latitude},
                    "visit_duration": 120, "description": poi.name,
                    "category": poi.type, "ticket_price": 0, "poi_id": poi.id,
                    "image_url": img,
                }
                unique_attractions.append(cand)
                if img:
                    with_img.append(cand)
                    if len(with_img) >= target_with_img:
                        break

    # 3) 有图的排前面；当有图景点已经足够支撑整段行程时，优先只保留有图景点，无图景点仅在数量不足时补位
    unique_attractions.sort(key=lambda a: 0 if a.get("image_url") else 1)
    min_needed = max(4, travel_days * 2)
    if len(with_img) >= min_needed:
        unique_attractions = with_img

    # 降级兜底：动态地理编码目标城市中心坐标（禁止硬编码北京天安门）
    if not unique_attractions:
        city_center = amap.geocode(city)
        fallback_loc = (
            {"longitude": city_center.longitude, "latitude": city_center.latitude}
            if city_center else {"longitude": 116.397128, "latitude": 39.916527}
        )
        unique_attractions = [{"name": f"{city}热门景点", "address": f"{city}市中心",
                               "location": fallback_loc,
                               "visit_duration": 120, "description": f"{city}著名景点",
                               "category": "景点", "ticket_price": 0,
                               "image_url": webimage_search(f"{city}景点", city=city) or ""}]

    pool_limit = max(8, min(travel_days * 4, 24))

    return {
        "attractions": unique_attractions[:pool_limit],
        "search_keywords": keywords,
        "current_step": "weather_query",
        "messages": [AIMessage(content=f"已搜索到 {city} 的 {len(unique_attractions)} 个景点，关键词：{keywords}")]
    }


def weather_query_node(state: TripState) -> dict:
    """天气查询节点（保留完整预报并与行程日期对齐）"""
    city = state.get("city", "北京")
    start_date = state.get("start_date", "")
    end_date = state.get("end_date", "")

    amap = get_amap_service()
    weather_list = amap.get_weather(city)

    all_casts = []
    for w in weather_list:
        all_casts.append({
            "date": w.date, "day_weather": w.day_weather,
            "night_weather": w.night_weather, "day_temp": w.day_temp,
            "night_temp": w.night_temp, "wind_direction": w.wind_direction,
            "wind_power": w.wind_power
        })

    # 优先保留落在行程日期区间内的预报；若远期行程超出高德4天预报窗口则保留实时预报供参考
    if start_date and end_date and all_casts:
        matched = [w for w in all_casts if start_date <= w["date"] <= end_date]
        weather_info = matched if matched else all_casts
    else:
        weather_info = all_casts

    if not weather_info:
        weather_info = [{"date": start_date, "day_weather": "晴",
                        "night_weather": "多云", "day_temp": 25, "night_temp": 15}]

    return {
        "weather_info": weather_info,
        "current_step": "hotel_search",
        "messages": [AIMessage(content=f"已查询 {city} 的天气信息")]
    }


def hotel_search_node(state: TripState) -> dict:
    """酒店搜索节点 - LLM决定搜什么酒店"""
    city = state.get("city", "北京")
    accommodation = state.get("accommodation", "经济型酒店")

    # 让LLM决定酒店搜索策略
    llm = get_llm()
    prompt = f"""你是旅行规划助手。用户要去{city}旅行，住宿偏好是"{accommodation}"。

请返回1-2个高德地图搜索关键词（用逗号分隔），用于搜索合适的住宿。
例如：经济型酒店,连锁酒店 或 豪华酒店,五星级酒店

只返回关键词，不要其他内容："""

    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        keywords = response.content.strip()
        print(f"LLM决策酒店关键词: {keywords}")
    except Exception as e:
        logger.error(f"LLM决策失败: {e}")
        keywords = "酒店"

    # 调用高德API搜索
    amap = get_amap_service()
    all_hotels = []

    for keyword in keywords.split(","):
        keyword = keyword.strip()
        if keyword:
            pois = amap.search_poi(keyword, city)
            for poi in pois[:2]:
                all_hotels.append({
                    "name": poi.name, "address": poi.address,
                    "location": {"longitude": poi.location.longitude, "latitude": poi.location.latitude},
                    "type": accommodation
                })

    # 去重
    seen = set()
    unique_hotels = []
    for h in all_hotels:
        if h["name"] not in seen:
            seen.add(h["name"])
            unique_hotels.append(h)

    if not unique_hotels:
        city_center = amap.geocode(city)
        fallback_loc = (
            {"longitude": city_center.longitude, "latitude": city_center.latitude}
            if city_center else {"longitude": 116.397128, "latitude": 39.916527}
        )
        unique_hotels = [{"name": f"{city}{accommodation}", "address": f"{city}市中心",
                           "location": fallback_loc,
                           "type": accommodation}]

    # 让LLM估算酒店价格
    hotels_text = "\n".join([f"- {h['name']}（{h['address']}）" for h in unique_hotels[:4]])
    price_prompt = f"""你是旅行预算专家。请根据以下信息估算酒店每晚价格：

城市：{city}
住宿类型：{accommodation}
酒店列表：
{hotels_text}

价格估算参考：
- 经济型/快捷酒店：50-300元/晚
- 中档/舒适型酒店：200-600元/晚
- 高档/豪华酒店：500-3000元/晚

请根据城市消费水平（一线/二线/三线）和住宿类型，为每个酒店给出合理的每晚价格。
返回JSON格式（只返回JSON，不要其他内容）：
{{"hotels": [{{"name": "酒店名", "price_range": "价格范围如150-280元", "estimated_cost": 每晚价格数字}}]}}"""

    try:
        response = llm.invoke([HumanMessage(content=price_prompt)])
        price_result = response.content.strip()
        print(f"LLM估算酒店价格: {price_result[:200]}...")

        # 解析JSON
        if "```json" in price_result:
            json_str = price_result.split("```json")[1].split("```")[0].strip()
        elif "```" in price_result:
            json_str = price_result.split("```")[1].split("```")[0].strip()
        else:
            json_str = price_result

        price_data = json.loads(json_str)
        price_map = {p["name"]: p for p in price_data.get("hotels", [])}

        # 合并价格到酒店数据
        for h in unique_hotels:
            if h["name"] in price_map:
                h["price_range"] = price_map[h["name"]].get("price_range", "300-500元")
                h["estimated_cost"] = price_map[h["name"]].get("estimated_cost", 400)
            else:
                h["price_range"] = "300-500元"
                h["estimated_cost"] = 400

    except Exception as e:
        logger.error(f"LLM估算价格失败: {e}")
        # 降级为默认价格
        for h in unique_hotels:
            h["price_range"] = "200-400元"
            h["estimated_cost"] = 300

    # 结合城市消费系数与档位校准酒店每晚单价，防止 LLM 给出离谱价格
    budget_level = state.get("budget_level", "舒适")
    for h in unique_hotels:
        calibrate_hotel_nightly_price(h, city, budget_level, accommodation)

    return {
        "hotels": unique_hotels[:4],
        "current_step": "itinerary_generation",
        "messages": [AIMessage(content=f"已搜索到 {city} 的 {len(unique_hotels)} 家酒店")]
    }


def get_ticket_price_from_qianfan(attraction_name: str, city: str, llm) -> Optional[int]:
    """从百度千帆搜索获取门票价格，返回None表示没找到"""
    try:
        qianfan = get_qianfan_service()
        search_content = qianfan.search_ticket_price(attraction_name, city)
        if not search_content:
            return None

        # 让LLM从搜索结果中提取价格
        prompt = f"""从以下搜索结果中提取"{attraction_name}"的门票价格（成人票）。

搜索结果：
{search_content}

只返回一个数字（门票价格，免费返回0），如果找不到价格返回"未知"。"""

        response = llm.invoke([HumanMessage(content=prompt)])
        result = response.content.strip()

        if result == "未知":
            return None

        # 提取数字
        import re
        numbers = re.findall(r'\d+', result)
        if numbers:
            price = int(numbers[0])
            # 合理性检查：门票一般0-500元
            if 0 <= price <= 500:
                return price
        return None
    except Exception as e:
        print(f"[WARN] 百度千帆搜索门票失败: {e}")
        return None


def _normalize_ticket_type(value) -> str:
    """收费类型归一化：paid=收费 / free=不收费 / partial=含收费（部分区域收费）"""
    v = str(value or "").strip().lower()
    if v in ("partial", "part", "含收费", "部分收费", "部分"):
        return "partial"
    if v in ("paid", "charge", "收费"):
        return "paid"
    if v in ("free", "免费", "不收费"):
        return "free"
    return ""


def _lookup_by_name(name: str, mapping: dict):
    """按景点名精确匹配，失败再尝试包含匹配（容忍"梅岭/梅岭景区"这类写法差异）"""
    if name in mapping:
        return mapping[name]
    for k, v in mapping.items():
        if k and (k in name or name in k):
            return v
    return None


def budget_estimation_node(state: TripState) -> dict:
    """预算估算节点 - 批量搜索门票价格，搜不到的让LLM估算"""
    city = state.get("city", "北京")
    travel_days = state.get("travel_days", 1)
    transportation = state.get("transportation", "公共交通")
    accommodation = state.get("accommodation", "经济型酒店")
    attractions = state.get("attractions", [])
    hotels = state.get("hotels", [])

    # 预算相关字段
    origin = state.get("origin", "")
    people_count = state.get("people_count", 1)
    budget_level = state.get("budget_level", "舒适")
    food_preference = state.get("food_preference", "")
    include_hotel = state.get("include_hotel", True)
    include_ticket = state.get("include_ticket", True)
    price_type = state.get("price_type", "总价")

    llm = get_llm()

    attraction_count = len(attractions[:5])
    nights = travel_days - 1  # 晚数

    print(f"预算估算参数: 城市={city}, 天数={travel_days}, 晚数={nights}, 人数={people_count}, 景点数={attraction_count}, 档位={budget_level}")

    # ========== 门票价格：批量搜索（只调用一次API） ==========
    ticket_details = []
    # 只算行程里实际安排的景点（itinerary 已生成），搜索池只做兜底；
    # 并按名字去重，避免"梅岭/梅岭生态度假区"这类同地重复计价
    seen_names = set()
    itinerary_names = []
    for day in (state.get("itinerary") or {}).get("days") or []:
        for a in day.get("attractions") or []:
            n = (a.get("name") or "").strip()
            if n and n not in seen_names:
                seen_names.add(n)
                itinerary_names.append(n)
    attraction_names = itinerary_names[:6] or [a.get("name", "") for a in attractions[:5] if a.get("name")]

    if include_ticket and attraction_names:
        # 一次性搜索所有景点
        print(f"  批量搜索门票: {attraction_names}")
        search_content = ""

        try:
            qianfan = get_qianfan_service()
            search_content = qianfan.batch_search_ticket_prices(attraction_names, city)
        except Exception as e:
            print(f"  [WARN] 批量搜索失败: {e}")

        # 让LLM从搜索结果中批量提取所有景点价格
        if search_content:
            names_str = ", ".join(attraction_names)
            prompt = f"""从以下搜索结果中提取"{names_str}"这些景点的门票价格（成人票）。

搜索结果：
{search_content}

对每个景点，返回一个整数价格（免费返回0，找不到返回-1表示未知）。
只返回JSON格式，不要其他内容：
{{"prices": {{"景点名1": 价格1, "景点名2": 价格2}}}}"""

            try:
                response = llm.invoke([HumanMessage(content=prompt)])
                result = response.content.strip()

                # 解析JSON
                if "```json" in result:
                    json_str = result.split("```json")[1].split("```")[0].strip()
                elif "```" in result:
                    json_str = result.split("```")[1].split("```")[0].strip()
                else:
                    json_str = result

                prices_data = json.loads(json_str).get("prices", {})

                # 分配价格
                for name in attraction_names:
                    price = prices_data.get(name, -1)
                    if price is None or price == -1:
                        ticket_details.append({"name": name, "price": None, "source": "待估算"})
                        print(f"  门票[未知]: {name} → 待LLM估算")
                    else:
                        price = max(0, min(int(price), 500))  # 合理性检查
                        ticket_details.append({"name": name, "price": price, "source": "千帆搜索"})
                        print(f"  门票[千帆]: {name} = {price}元")

            except Exception as e:
                print(f"  [WARN] 解析搜索结果失败: {e}")
                # 全部降级为LLM估算
                for name in attraction_names:
                    ticket_details.append({"name": name, "price": None, "source": "待估算"})
        else:
            # 搜索失败，全部降级为LLM估算
            for name in attraction_names:
                ticket_details.append({"name": name, "price": None, "source": "待估算"})
                print(f"  门票[未知]: {name} → 待LLM估算")

    # 门票总价
    total_ticket_price = sum(t["price"] for t in ticket_details if t["price"] is not None)

    # 根据预算档位设置餐饮/交通/住宿价格区间（不含门票）
    price_ranges = {
        "经济": {"meal": "50-100", "transport": "10-30", "hotel": "100-200"},
        "舒适": {"meal": "100-200", "transport": "30-80", "hotel": "200-400"},
        "豪华": {"meal": "200-500", "transport": "80-200", "hotel": "400-1500"}
    }
    ranges = price_ranges.get(budget_level, price_ranges["舒适"])

    hotel_rule = "需要估算酒店费用" if include_hotel else "不需要估算酒店费用"

    # 构建门票信息说明
    if ticket_details:
        ticket_info_lines = []
        for t in ticket_details:
            if t["price"] is not None:
                ticket_info_lines.append(f"- {t['name']}: {t['price']}元（来源：{t['source']}）")
            else:
                ticket_info_lines.append(f"- {t['name']}: 价格未知，需估算")
        ticket_info = "\n".join(ticket_info_lines)
        known_total = total_ticket_price * people_count
    else:
        ticket_info = "无景点或不需要门票"
        known_total = 0

    # 未知价格的景点列表（让LLM估算）
    unknown_attractions = [t["name"] for t in ticket_details if t["price"] is None]
    unknown_list = ", ".join(unknown_attractions) if unknown_attractions else "无"

    prompt = f"""你是一个旅行费用估算助手。请根据以下信息，估算旅行各项费用。

【输入信息】
- 目的地：{city}
- 出行天数：{travel_days} 天 {nights} 晚
- 出行人数：{people_count} 人
- 预算档位：{budget_level}
- 住宿：{hotel_rule}

【门票价格（已确认的部分）】
{ticket_info}
已确认门票总价（每人）：{total_ticket_price}元

【需要你估算的景点】
{unknown_list}
请根据你对这些景点的了解，估算门票价格（免费景点填0），并判断收费类型 ticket_type：\n- "free"：不收费，免费开放；\n- "paid"：收费，需要购买门票；\n- "partial"：含收费，景点主体/部分区域免费，但内部部分小景点或项目另行收费（如古城古镇古街、城市湖泊公园等）。\n注意：博物馆/纪念馆/公园通常免费或低价，名胜古迹/主题公园收费较高。\n必须保证 price 与 ticket_type 一致：price > 0 时只能是 paid 或 partial，price = 0 时只能是 free 或 partial（不能标 free 又收门票钱）。\n请为上面列出的每个景点都在 ticket_details 中返回 price 和 ticket_type。

【餐饮/交通/住宿价格参考（按 {budget_level} 档位）】
- 餐饮：{ranges['meal']} 元/人/天
- 当地交通：{ranges['transport']} 元/人/天
- 住宿：{ranges['hotel']} 元/间/晚

【计算规则】
1. 门票总费用 = 已确认门票总价 × 人数 + 未知景点估算价格 × 人数
2. 餐饮总费用 = 按价格区间取中值 × 天数 × 人数
3. 交通总费用 = 按价格区间取中值 × 天数 × 人数
4. 酒店总费用 = 按价格区间取中值 × 晚数 × ceil(人数/2)（每2人1间）
5. 总费用 = 门票 + 餐饮 + 交通 + 酒店
6. 人均费用 = 总费用 ÷ 人数

【输出要求】
- 只输出一个合法的 JSON 对象，不要输出任何解释、markdown 代码块标记或其他文字。
- 所有数值为整数，不带单位。

输出格式（每个景点必须给出 ticket_type：free=不收费，paid=收费，partial=含收费——主体免费或部分区域/内部小景点收费）：
{{
    "ticket_details": [{{"name": "景点名", "price": 门票价格, "ticket_type": "free|paid|partial"}}],
    "total_attractions": 门票总费用,
    "total_hotels": 酒店总费用,
    "total_meals": 餐饮总费用,
    "total_transportation": 交通总费用,
    "total": 总费用,
    "per_person_cost": 人均费用
}}"""

    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        result = response.content.strip()
        print(f"LLM估算预算: {result[:200]}...")

        # 解析JSON
        if "```json" in result:
            json_str = result.split("```json")[1].split("```")[0].strip()
        elif "```" in result:
            json_str = result.split("```")[1].split("```")[0].strip()
        else:
            json_str = result

        budget = json.loads(json_str)

        # 确保字段完整
        budget.setdefault("total_attractions", 0)
        budget.setdefault("total_hotels", 0 if not include_hotel else 0)
        budget.setdefault("total_meals", 0)
        budget.setdefault("total_transportation", 0)
        budget.setdefault("total", sum([
            budget.get("total_attractions", 0),
            budget.get("total_hotels", 0),
            budget.get("total_meals", 0),
            budget.get("total_transportation", 0)
        ]))
        budget.setdefault("per_person_cost", budget.get("total", 0) // max(people_count, 1))

        # 根据price_type返回对应的价格
        display_cost = budget.get("per_person_cost", 0) if price_type == "人均" else budget.get("total", 0)
        budget["display_cost"] = display_cost
        budget["price_type"] = price_type

    except Exception as e:
        logger.error(f"LLM估算预算失败: {e}")
        # 降级为默认预算
        budget = {
            "total_attractions": 0,
            "total_hotels": 0,
            "total_meals": 160 * travel_days * people_count,
            "total_transportation": 200,
            "total": 160 * travel_days * people_count + 200,
            "per_person_cost": (160 * travel_days * people_count + 200) // max(people_count, 1),
            "display_cost": 0,
            "price_type": price_type
        }
        budget["display_cost"] = budget["per_person_cost"] if price_type == "人均" else budget["total"]

    # ========== 门票价格/收费类型回填到每个景点（前端展示 收费/不收费/含收费） ==========
    price_map: dict = {}
    type_map: dict = {}

    # 已知（千帆搜索提取）的门票
    for t in ticket_details:
        if t.get("price") is not None:
            price_map[t["name"]] = int(t["price"])
        tt = _normalize_ticket_type(t.get("ticket_type"))
        if tt:
            type_map[t["name"]] = tt

    # LLM 预算结果中的 ticket_details（含估算价格与收费类型）
    for t in budget.get("ticket_details") or []:
        if not isinstance(t, dict):
            continue
        name = (t.get("name") or "").strip()
        if not name:
            continue
        p = t.get("price")
        # 千帆搜索已确认的价格优先，LLM 估算只补缺失项
        if p is not None and name not in price_map:
            try:
                price_map[name] = max(0, min(int(p), 500))
            except (TypeError, ValueError):
                pass
        tt = _normalize_ticket_type(t.get("ticket_type") or t.get("fee_type"))
        if tt:
            type_map[name] = tt

    # 兜底关键词：主体免费但常含内部小景点收费的场所
    _PARTIAL_KEYWORDS = ("古城", "古镇", "古街", "老街", "村", "寨", "湖")

    itinerary = state.get("itinerary", {})
    resolved: dict = {}  # 去重后的景点门票明细（与标签同源，保证标签、单价、预算一致）
    for day in itinerary.get("days") or []:
        for a in day.get("attractions") or []:
            nm = (a.get("name") or "").strip()
            if not nm:
                continue
            p = _lookup_by_name(nm, price_map)
            price = int(p) if p is not None else 0
            tt = _lookup_by_name(nm, type_map) or ""
            # 修正冲突：标了「不收费」却有门票价 → 按实际价格判为收费
            if tt == "free" and price > 0:
                tt = "paid"
            if not tt:
                if price > 0:
                    tt = "paid"
                elif any(kw in nm for kw in _PARTIAL_KEYWORDS):
                    tt = "partial"
                else:
                    tt = "free"
            a["ticket_price"] = price
            a["ticket_type"] = tt
            if nm not in resolved:
                resolved[nm] = {"name": nm, "price": price, "ticket_type": tt}

    # ========== 确定性核算与明细对账（酒店/每日三餐/当地交通/门票/总计 100% 一致） ==========
    budget = reconcile_budget(
        itinerary,
        city=city,
        travel_days=travel_days,
        people_count=people_count,
        budget_level=budget_level,
        transportation=transportation,
        accommodation=accommodation,
        food_preference=food_preference,
        include_hotel=include_hotel,
        include_ticket=include_ticket,
        price_type=price_type,
        ticket_details=list(resolved.values()),
        hotels=hotels,
    )

    # 把预算写入行程
    itinerary["budget"] = budget

    return {
        "budget": budget,
        "itinerary": itinerary,
        "current_step": "final_output",
        "messages": [AIMessage(content=f"已估算旅行预算：{price_type}费用约{budget.get('display_cost', 0)}元")]
    }


def itinerary_generation_node(state: TripState) -> dict:
    """行程生成节点 - LLM根据所有信息生成行程"""
    city = state.get("city", "北京")
    start_date = state.get("start_date", "")
    end_date = state.get("end_date", "")
    travel_days = state.get("travel_days", 1)
    transportation = state.get("transportation", "公共交通")
    accommodation = state.get("accommodation", "经济型酒店")
    attractions = state.get("attractions", [])
    weather_info = state.get("weather_info", [])
    hotels = state.get("hotels", [])
    budget_level = state.get("budget_level", "舒适")
    people_count = state.get("people_count", 1)
    free_text = state.get("free_text_input", "")
    feedback = (state.get("feedback") or "").strip()

    # 让LLM生成行程
    llm = get_llm()

    pool_n = max(8, min(travel_days * 3, len(attractions)))
    attractions_text = "\n".join([
        f"- {a['name']}{' [有实景图·优先]' if a.get('image_url') else ''}（{a['category']}，{a['address']}，坐标:{a.get('location',{}).get('longitude','')},{a.get('location',{}).get('latitude','')}）"
        for a in attractions[:pool_n]
    ])
    hotels_text = "\n".join([f"- {h['name']}（{h['address']}）" for h in hotels[:3]])
    weather_text = "\n".join([f"- {w['date']}: {w['day_weather']} {w['day_temp']}°C" for w in weather_info[:5]])

    revise_hint = (
        "\n**⚠️ 这是修订版：用户对上一版不满意，必须针对性改进：**\n" + feedback + "\n"
        if feedback else ""
    )

    prompt = f"""你是专业的旅行规划师。请为用户生成{city}的{travel_days}天旅行行程。{revise_hint}

**用户信息：**
- 城市：{city}
- 日期：{start_date} 至 {end_date}
- 天数：{travel_days}天
- 出行人数：{people_count}人
- 预算档位：{budget_level}
- 交通方式：{transportation}
- 住宿偏好：{accommodation}
- 额外要求：{free_text or '无'}
- 对上一版的不满意：{feedback or '无（首次生成）'}

**搜索到的景点（请尽量按地理位置就近安排在同一天，避免跨城折返）：**
{attractions_text}

**天气信息：**
{weather_text}

**可用酒店：**
{hotels_text}

请按以下JSON格式返回行程（只返回JSON，不要其他内容）：
```json
{{
    "days": [
        {{
            "date": "日期",
            "day_index": 0,
            "description": "当日行程概述（50字左右）",
            "attractions": ["景点1", "景点2"],
            "meals": {{
                "breakfast": "早餐推荐",
                "lunch": "午餐推荐",
                "dinner": "晚餐推荐"
            }}
        }}
    ],
    "overall_suggestions": "总体旅行建议（100字左右）"
}}
```"""

    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        llm_result = response.content.strip()
        print(f"LLM生成行程: {llm_result[:200]}...")

        # 解析LLM返回的JSON
        if "```json" in llm_result:
            json_str = llm_result.split("```json")[1].split("```")[0].strip()
        elif "```" in llm_result:
            json_str = llm_result.split("```")[1].split("```")[0].strip()
        else:
            json_str = llm_result

        plan_data = json.loads(json_str)

        # 组装完整行程
        days = []
        for i, day_data in enumerate(plan_data.get("days", [])[:travel_days]):
            # 匹配景点
            day_attractions = []
            for attr_name in day_data.get("attractions", []):
                for a in attractions:
                    if attr_name in a["name"] or a["name"] in attr_name:
                        day_attractions.append(a)
                        break

            # 如果匹配不到，用默认的
            if not day_attractions and attractions:
                start_idx = (i * 2) % len(attractions)
                day_attractions = attractions[start_idx:start_idx+2]

            meals_data = day_data.get("meals", {})
            day_plan = {
                "date": day_data.get("date", start_date),
                "day_index": i,
                "description": day_data.get("description", f"第{i+1}天行程"),
                "transportation": transportation,
                "accommodation": accommodation,
                "hotel": hotels[0] if hotels else None,
                "attractions": day_attractions,
                "meals": [
                    {"type": "breakfast", "name": meals_data.get("breakfast", "早餐推荐"), "estimated_cost": 30},
                    {"type": "lunch", "name": meals_data.get("lunch", "午餐推荐"), "estimated_cost": 50},
                    {"type": "dinner", "name": meals_data.get("dinner", "晚餐推荐"), "estimated_cost": 80}
                ]
            }
            days.append(day_plan)

        overall_suggestions = plan_data.get("overall_suggestions", f"这是为您规划的{city}{travel_days}日游行程")

    except Exception as e:
        logger.error(f"LLM生成行程失败: {e}")
        # 降级为基于地理聚类的顺路行程
        from ..services.route_optimizer import constrained_kmeans_days
        clustered = constrained_kmeans_days(attractions, travel_days)
        days = []
        for i in range(travel_days):
            day_attractions = clustered[i] if i < len(clustered) else []
            day_plan = {
                "date": start_date, "day_index": i, "description": f"第{i+1}天行程",
                "transportation": transportation, "accommodation": accommodation,
                "hotel": hotels[0] if hotels else None,
                "attractions": day_attractions,
                "meals": [
                    {"type": "breakfast", "name": "早餐推荐", "estimated_cost": 30},
                    {"type": "lunch", "name": "午餐推荐", "estimated_cost": 50},
                    {"type": "dinner", "name": "晚餐推荐", "estimated_cost": 80}
                ]
            }
            days.append(day_plan)
        overall_suggestions = f"这是为您规划的{city}{travel_days}日游行程"

    # 空间路径优化：对每日景点执行 2-Opt 顺路排序并标注 indoor/outdoor
    from ..services.route_optimizer import optimize_itinerary_days
    optimize_itinerary_days(days, hotel=hotels[0] if hotels else None)

    # 最终兜底补图：若入选景点仍缺图片，带城市名再做一次多源补图
    for day in days:
        for attr in day.get("attractions") or []:
            if not attr.get("image_url") and attr.get("name"):
                attr["image_url"] = webimage_search(attr["name"], city=city) or ""

    # 真实餐饮 POI 锚定：检索城市热门餐厅，为午/晚餐补充真实店名、地址与坐标
    try:
        amap = get_amap_service()
        food_kw = (state.get("food_preference") or "特色美食").strip()
        food_pois = amap.search_poi(f"{food_kw} 餐厅", city) or amap.search_poi("美食", city)
        if food_pois:
            f_idx = 0
            for day in days:
                for meal in day.get("meals") or []:
                    if meal.get("type") in ("lunch", "dinner") and f_idx < len(food_pois):
                        fp = food_pois[f_idx]
                        f_idx += 1
                        meal["address"] = fp.address
                        meal["location"] = {
                            "longitude": fp.location.longitude,
                            "latitude": fp.location.latitude,
                        }
                        if meal.get("name") in ("午餐推荐", "晚餐推荐", ""):
                            meal["name"] = fp.name
                        else:
                            meal["description"] = f"推荐门店：{fp.name}（{fp.address}）"
    except Exception as e:
        logger.warning(f"餐饮 POI 锚定跳过: {e}")

    itinerary = {
        "city": city, "start_date": start_date, "end_date": end_date,
        "days": days, "weather_info": weather_info,
        "overall_suggestions": overall_suggestions,
        "budget": {}  # 预算在下一个节点填充
    }

    return {
        "itinerary": itinerary,
        "overall_suggestions": overall_suggestions,
        "current_step": "budget_estimation",
        "messages": [AIMessage(content=f"已生成 {city} {travel_days}天行程计划")]
    }


def final_output_node(state: TripState) -> dict:
    """结果输出节点"""
    return {
        "messages": [AIMessage(content="旅行计划生成完成！")]
    }


# ============ 条件边函数 ============
def should_continue(state: TripState) -> str:
    """根据当前步骤决定下一步"""
    step = state.get("current_step", "attraction_search")
    step_map = {
        "weather_query": "weather_query",
        "hotel_search": "hotel_search",
        "budget_estimation": "budget_estimation",
        "itinerary_generation": "itinerary_generation",
        "final_output": END
    }
    return step_map.get(step, END)


# ============ 构建状态图 ============
def create_trip_graph():
    """创建旅行规划状态图"""
    workflow = StateGraph(TripState)

    # 添加节点
    workflow.add_node("attraction_search", attraction_search_node)
    workflow.add_node("weather_query", weather_query_node)
    workflow.add_node("hotel_search", hotel_search_node)
    workflow.add_node("itinerary_generation", itinerary_generation_node)
    workflow.add_node("budget_estimation", budget_estimation_node)
    workflow.add_node("final_output", final_output_node)

    # 设置入口点
    workflow.set_entry_point("attraction_search")

    # 添加边
    workflow.add_conditional_edges("attraction_search", should_continue,
        {"weather_query": "weather_query", END: END})
    workflow.add_conditional_edges("weather_query", should_continue,
        {"hotel_search": "hotel_search", END: END})
    workflow.add_conditional_edges("hotel_search", should_continue,
        {"itinerary_generation": "itinerary_generation", END: END})
    workflow.add_conditional_edges("itinerary_generation", should_continue,
        {"budget_estimation": "budget_estimation", END: END})
    workflow.add_conditional_edges("budget_estimation", should_continue,
        {"final_output": "final_output", END: END})
    workflow.add_edge("final_output", END)

    memory = MemorySaver()
    return workflow.compile(checkpointer=memory)


# ============ 创建全局图实例 ============
trip_graph = create_trip_graph()


# ============ 辅助函数 ============
def get_thread_id(session_id: str) -> str:
    if not session_id:
        return str(uuid.uuid4())
    return session_id


# ============ 兼容旧接口 ============
class MultiAgentTripPlanner:
    """多智能体旅行规划系统（支持并行 Fan-out、SSE 流式推送与局部单日修订）"""

    def __init__(self):
        self.graph = trip_graph

    def _build_initial_state(self, request: TripRequest) -> dict:
        return {
            "messages": [HumanMessage(content=f"请为我规划{request.city}的旅行")],
            "current_step": "attraction_search",
            "city": request.city,
            "start_date": request.start_date,
            "end_date": request.end_date,
            "travel_days": request.travel_days,
            "transportation": request.transportation,
            "accommodation": request.accommodation,
            "preferences": request.preferences or [],
            "free_text_input": request.free_text_input or "",
            "feedback": request.feedback or "",
            "origin": request.origin or "",
            "people_count": request.people_count or 1,
            "budget_level": request.budget_level or "舒适",
            "food_preference": request.food_preference or "",
            "include_hotel": request.include_hotel if request.include_hotel is not None else True,
            "include_ticket": request.include_ticket if request.include_ticket is not None else True,
            "price_type": request.price_type or "总价",
            "attractions": [],
            "weather_info": [],
            "hotels": [],
            "search_keywords": "",
            "itinerary": {},
            "budget": {},
            "overall_suggestions": "",
        }

    def plan_trip_stream(self, request: TripRequest):
        """并行 Fan-out + SSE 流式规划生成器：景点/天气/酒店并发抓取，实时推送各阶段进度"""
        from concurrent.futures import ThreadPoolExecutor

        state = self._build_initial_state(request)
        yield {"type": "stage", "step": "parallel_search", "message": f"正在并行检索 {request.city} 的景点、天气与酒店..."}

        with ThreadPoolExecutor(max_workers=3) as pool:
            f_attr = pool.submit(attraction_search_node, dict(state))
            f_wea = pool.submit(weather_query_node, dict(state))
            f_hot = pool.submit(hotel_search_node, dict(state))

            attr_res = f_attr.result()
            state.update({k: v for k, v in attr_res.items() if k != "messages"})
            yield {"type": "attractions", "count": len(state["attractions"]), "message": f"已匹配 {len(state['attractions'])} 个景点"}

            wea_res = f_wea.result()
            state.update({k: v for k, v in wea_res.items() if k != "messages"})
            yield {"type": "weather", "count": len(state["weather_info"]), "message": "天气预报获取完成"}

            hot_res = f_hot.result()
            state.update({k: v for k, v in hot_res.items() if k != "messages"})
            yield {"type": "hotels", "count": len(state["hotels"]), "message": f"已匹配 {len(state['hotels'])} 家酒店"}

        yield {"type": "stage", "step": "itinerary", "message": "正在编排每日行程并优化顺路动线..."}
        itin_res = itinerary_generation_node(state)
        state.update({k: v for k, v in itin_res.items() if k != "messages"})
        yield {"type": "itinerary", "days": len((state.get("itinerary") or {}).get("days") or []), "message": "每日行程编排完成"}

        yield {"type": "stage", "step": "budget", "message": "正在核实门票价格并核算预算明细..."}
        bud_res = budget_estimation_node(state)
        state.update({k: v for k, v in bud_res.items() if k != "messages"})

        itinerary = state.get("itinerary") or {}
        plan = TripPlan(**itinerary) if itinerary else self._create_fallback_plan(request)
        yield {"type": "done", "data": plan.model_dump(), "message": "旅行计划生成完成"}

    def plan_trip(self, request: TripRequest) -> TripPlan:
        """使用并行多智能体协作生成旅行计划（兼容原同步接口）"""
        try:
            final_data = None
            for ev in self.plan_trip_stream(request):
                if ev.get("type") == "done":
                    final_data = ev.get("data")
            if final_data:
                return TripPlan(**final_data)
            return self._create_fallback_plan(request)
        except Exception as e:
            logger.exception("生成旅行计划失败: %s", e)
            return self._create_fallback_plan(request)

    def patch_day(self, plan_dict: dict, day_index: int, instruction: str) -> TripPlan:
        """局部对话式修订：仅修改指定某一天，保留其余天数不动，自动重排顺路动线"""
        import copy
        from ..services.route_optimizer import optimize_itinerary_days

        plan = copy.deepcopy(plan_dict)
        days = plan.get("days") or []
        if day_index < 0 or day_index >= len(days):
            raise ValueError(f"day_index 超出范围: {day_index}")

        city = plan.get("city", "")
        target_day = days[day_index]
        amap = get_amap_service()
        llm = get_llm()

        kw_prompt = f"用户想修改{city}第{day_index + 1}天行程，要求：{instruction}。请给出1-2个高德地图搜索关键词（逗号分隔），只返回关键词："
        try:
            kw = llm.invoke([HumanMessage(content=kw_prompt)]).content.strip()
        except Exception:
            kw = instruction[:12]

        candidates = []
        seen = set()
        for k in kw.split(","):
            k = k.strip()
            if not k:
                continue
            for poi in (amap.search_poi(k, city) or [])[:4]:
                if poi.name in seen:
                    continue
                seen.add(poi.name)
                photos = amap.get_poi_photos(poi.id)
                candidates.append({
                    "name": poi.name, "address": poi.address,
                    "location": {"longitude": poi.location.longitude, "latitude": poi.location.latitude},
                    "visit_duration": 120, "description": poi.name,
                    "category": poi.type, "ticket_price": 0, "poi_id": poi.id,
                    "image_url": photos[0] if photos else "",
                })

        existing_map = {a.get("name"): a for a in (target_day.get("attractions") or []) if a.get("name")}
        cand_map = {c["name"]: c for c in candidates}
        merged_pool = {**existing_map, **cand_map}

        patch_prompt = f"""你是旅行规划师。请仅修改{city}第{day_index + 1}天（{target_day.get('date','')}）的行程。
用户修改要求：{instruction}
原当日景点：{list(existing_map.keys())}
新搜到的候选景点：{list(cand_map.keys())}

请只返回该天更新后的 JSON（不要其他文字）：
{{"description": "当日概述", "attractions": ["景点1", "景点2"], "meals": {{"breakfast": "早餐", "lunch": "午餐", "dinner": "晚餐"}}}}"""

        resp_text = llm.invoke([HumanMessage(content=patch_prompt)]).content.strip()
        if "```json" in resp_text:
            resp_text = resp_text.split("```json")[1].split("```")[0].strip()
        elif "```" in resp_text:
            resp_text = resp_text.split("```")[1].split("```")[0].strip()
        patched = json.loads(resp_text)

        new_attrs = []
        for nm in patched.get("attractions") or []:
            hit = _lookup_by_name(nm, merged_pool)
            if hit:
                new_attrs.append(hit)
        if new_attrs:
            target_day["attractions"] = new_attrs
        if patched.get("description"):
            target_day["description"] = patched["description"]
        m_in = patched.get("meals") or {}
        if m_in:
            target_day["meals"] = [
                {"type": "breakfast", "name": m_in.get("breakfast", "早餐推荐"), "estimated_cost": 30},
                {"type": "lunch", "name": m_in.get("lunch", "午餐推荐"), "estimated_cost": 50},
                {"type": "dinner", "name": m_in.get("dinner", "晚餐推荐"), "estimated_cost": 80},
            ]

        optimize_itinerary_days([target_day], hotel=target_day.get("hotel"))
        days[day_index] = target_day
        plan["days"] = days

        # 局部修订后同步重算门票与餐饮汇总，保持总预算与每日明细一致
        budget = plan.get("budget")
        if isinstance(budget, dict):
            total_attractions = 0
            total_meals = 0
            for d in days:
                for a in (d.get("attractions") or []):
                    try:
                        total_attractions += int(a.get("ticket_price") or 0)
                    except (TypeError, ValueError):
                        pass
                for m in (d.get("meals") or []):
                    try:
                        total_meals += int(m.get("estimated_cost") or 0)
                    except (TypeError, ValueError):
                        pass
            budget["total_attractions"] = total_attractions
            budget["total_meals"] = total_meals
            total_hotels = int(budget.get("total_hotels") or 0)
            total_trans = int(budget.get("total_transportation") or 0)
            total_cost = total_attractions + total_meals + total_hotels + total_trans
            budget["total"] = total_cost
            people = max(1, int(budget.get("people_count") or 1))
            budget["per_person_cost"] = int(round(total_cost / people))
            plan["budget"] = budget

        return TripPlan(**plan)

    def _create_fallback_plan(self, request: TripRequest) -> TripPlan:
        """创建备用计划"""
        from datetime import datetime, timedelta

        start_date = datetime.strptime(request.start_date, "%Y-%m-%d")
        days = []
        for i in range(request.travel_days):
            current_date = start_date + timedelta(days=i)
            day_plan = DayPlan(
                date=current_date.strftime("%Y-%m-%d"), day_index=i,
                description=f"第{i+1}天行程", transportation=request.transportation,
                accommodation=request.accommodation,
                attractions=[
                    Attraction(name=f"{request.city}景点{j+1}", address=f"{request.city}市",
                              location=Location(longitude=116.4 + i*0.01, latitude=39.9 + i*0.01),
                              visit_duration=120, description=f"这是{request.city}的著名景点", category="景点")
                    for j in range(2)
                ],
                meals=[
                    Meal(type="breakfast", name=f"第{i+1}天早餐", description="当地特色早餐"),
                    Meal(type="lunch", name=f"第{i+1}天午餐", description="午餐推荐"),
                    Meal(type="dinner", name=f"第{i+1}天晚餐", description="晚餐推荐")
                ]
            )
            days.append(day_plan)

        return TripPlan(
            city=request.city, start_date=request.start_date, end_date=request.end_date,
            days=days, weather_info=[],
            overall_suggestions=f"这是为您规划的{request.city}{request.travel_days}日游行程"
        )


_multi_agent_planner = None

def get_trip_planner_agent() -> MultiAgentTripPlanner:
    global _multi_agent_planner
    if _multi_agent_planner is None:
        _multi_agent_planner = MultiAgentTripPlanner()
    return _multi_agent_planner
