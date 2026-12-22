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

    # --- 选点策略：优先有图的景点 ---
    # 1) 高德没图的，用360图搜补一次
    for a in unique_attractions:
        if not a.get("image_url"):
            a["image_url"] = webimage_search(a.get("name", "")) or ""

    # 2) 有图的还不够 → 追加一轮通用关键词扩大候选池，再补图
    with_img = [a for a in unique_attractions if a.get("image_url")]
    if len(with_img) < 4:
        for kw in (f"{city}著名景点", f"{city}旅游"):
            if len(with_img) >= 6:
                break
            for poi in (amap.search_poi(kw, city) or [])[:4]:
                if poi.name in seen:
                    continue
                seen.add(poi.name)
                photos = amap.get_poi_photos(poi.id)
                img = photos[0] if photos else (webimage_search(poi.name) or "")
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

    # 3) 有图的排前面（没图的被"换"到后面）；整批都没图就保持原序走前端占位降级
    unique_attractions.sort(key=lambda a: 0 if a.get("image_url") else 1)

    #降级兜底放内置数据
    if not unique_attractions:
        unique_attractions = [{"name": f"{city}景点", "address": f"{city}市",
                               "location": {"longitude": 116.397128, "latitude": 39.916527},
                               "visit_duration": 120, "description": f"{city}著名景点",
                               "category": "景点", "ticket_price": 60}]

    return {
        "attractions": unique_attractions[:8],
        "search_keywords": keywords,
        "current_step": "weather_query",
        "messages": [AIMessage(content=f"已搜索到 {city} 的 {len(unique_attractions)} 个景点，关键词：{keywords}")]
    }


def weather_query_node(state: TripState) -> dict:
    """天气查询节点"""
    city = state.get("city", "北京")

    amap = get_amap_service()
    weather_list = amap.get_weather(city)

    weather_info = []
    for w in weather_list[:3]:
        weather_info.append({
            "date": w.date, "day_weather": w.day_weather,
            "night_weather": w.night_weather, "day_temp": w.day_temp,
            "night_temp": w.night_temp, "wind_direction": w.wind_direction,
            "wind_power": w.wind_power
        })

    if not weather_info:
        weather_info = [{"date": state.get("start_date", ""), "day_weather": "晴",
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
        unique_hotels = [{"name": f"{city}{accommodation}", "address": f"{city}市中心",
                           "location": {"longitude": 116.397128, "latitude": 39.916527},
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

    # 门票预算按景点实际门票单价 × 人数重新计算，不再直接信任 LLM 给出的 total_attractions
    calc_attractions = (
        sum(item["price"] for item in resolved.values()) * people_count
        if include_ticket else 0
    )
    budget["ticket_details"] = list(resolved.values())
    budget["total_attractions"] = calc_attractions
    total_hotels = int(budget.get("total_hotels") or 0)
    total_meals = int(budget.get("total_meals") or 0)
    total_transportation = int(budget.get("total_transportation") or 0)
    total_cost = calc_attractions + total_hotels + total_meals + total_transportation
    budget["total_hotels"] = total_hotels
    budget["total_meals"] = total_meals
    budget["total_transportation"] = total_transportation
    budget["total"] = total_cost
    budget["per_person_cost"] = total_cost // max(people_count, 1)
    budget["display_cost"] = budget["per_person_cost"] if price_type == "人均" else total_cost
    budget["price_type"] = price_type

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
    budget = state.get("budget", {})
    free_text = state.get("free_text_input", "")
    feedback = (state.get("feedback") or "").strip()

    # 让LLM生成行程
    llm = get_llm()

    attractions_text = "\n".join([f"- {a['name']}（{a['category']}，{a['address']}）" for a in attractions[:6]])
    hotels_text = "\n".join([f"- {h['name']}（{h['address']}）" for h in hotels[:3]])
    weather_text = "\n".join([f"- {w['date']}: {w['day_weather']} {w['day_temp']}°C" for w in weather_info[:3]])

    revise_hint = (
        "\n**⚠️ 这是修订版：用户对上一版不满意，必须针对性改进：**\n" + feedback + "\n"
        if feedback else ""
    )

    prompt = f"""你是专业的旅行规划师。请为用户生成{city}的{travel_days}天旅行行程。{revise_hint}

**用户信息：**
- 城市：{city}
- 日期：{start_date} 至 {end_date}
- 天数：{travel_days}天
- 交通方式：{transportation}
- 住宿偏好：{accommodation}
- 额外要求：{free_text or '无'}
- 对上一版的不满意：{feedback or '无（首次生成）'}

**搜索到的景点：**
{attractions_text}

**天气信息：**
{weather_text}

**可用酒店：**
{hotels_text}

**已估算预算：**
总费用：{budget.get('total', 0)}元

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
        # 降级为简单行程
        days = []
        for i in range(travel_days):
            day_attractions = attractions[i*2:(i+1)*2] if attractions else []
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
    """多智能体旅行规划系统 - 兼容旧接口"""

    def __init__(self):
        self.graph = trip_graph

    def plan_trip(self, request: TripRequest) -> TripPlan:
        """使用多智能体协作生成旅行计划"""
        try:
            print(f"\n{'='*60}")
            print(f"开始多智能体协作规划旅行...")
            print(f"目的地: {request.city}")
            print(f"日期: {request.start_date} 至 {request.end_date}")
            print(f"{'='*60}\n")

            initial_state = {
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
                # 预算相关
                "origin": request.origin or "",
                "people_count": request.people_count or 1,
                "budget_level": request.budget_level or "舒适",
                "food_preference": request.food_preference or "",
                "include_hotel": request.include_hotel if request.include_hotel is not None else True,
                "include_ticket": request.include_ticket if request.include_ticket is not None else True,
                "price_type": request.price_type or "总价",
                # 搜索结果
                "attractions": [],
                "weather_info": [],
                "hotels": [],
                "search_keywords": "",
                # 最终结果
                "itinerary": {},
                "budget": {},
                "overall_suggestions": ""
            }

            config = {"configurable": {"thread_id": get_thread_id(request.city)}}
            result = self.graph.invoke(initial_state, config=config)

            itinerary = result.get("itinerary", {})
            if itinerary:
                return TripPlan(**itinerary)

            return self._create_fallback_plan(request)

        except Exception as e:
            print(f"生成旅行计划失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return self._create_fallback_plan(request)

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
