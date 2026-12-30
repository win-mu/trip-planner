"""行程导出服务：RFC 5545 标准日历 (.ics)、Markdown 与高德 URI 导航链接"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List
from urllib.parse import quote


def _ics_escape(text: str) -> str:
    """RFC 5545 TEXT 字段转义"""
    s = str(text or "")
    return (
        s.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def _fold_ics_line(line: str) -> str:
    """RFC 5545 75-octet 行折叠（按 UTF-8 字符边界安全折行，不截断多字节中文）"""
    encoded = line.encode("utf-8")
    if len(encoded) <= 75:
        return line
    chunks: List[str] = []
    cur = ""
    limit = 75
    for ch in line:
        cand = cur + ch
        if len(cand.encode("utf-8")) > limit:
            chunks.append(cur)
            cur = " " + ch
            limit = 75
        else:
            cur = cand
    if cur:
        chunks.append(cur)
    return "\r\n".join(chunks)


def build_amap_nav_url(name: str, lng: float, lat: float) -> str:
    """生成免 Key 高德地图 URI 标记/导航深链接"""
    q_name = quote(str(name or "目的地"))
    return f"https://uri.amap.com/marker?position={lng},{lat}&name={q_name}&coordinate=gaode&callnative=1"


def export_trip_to_ics(plan: Dict[str, Any]) -> str:
    """将 TripPlan 字典导出为标准 RFC 5545 .ics 日历文件（CRLF 换行）"""
    city = str(plan.get("city") or "旅行")
    now_stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//BYSJ TripPlanner//AI Travel Itinerary//CN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_ics_escape(city + '旅行计划')}",
        "X-WR-TIMEZONE:Asia/Shanghai",
    ]

    for day in plan.get("days") or []:
        date_str = str(day.get("date") or plan.get("start_date") or "").strip()
        day_idx = int(day.get("day_index", 0))
        try:
            base_dt = datetime.strptime(date_str[:10], "%Y-%m-%d")
        except Exception:
            base_dt = datetime.now() + timedelta(days=day_idx)

        cur_dt = base_dt.replace(hour=9, minute=0, second=0)
        for idx, attr in enumerate(day.get("attractions") or []):
            name = str(attr.get("name") or f"景点{idx + 1}")
            addr = str(attr.get("address") or city)
            dur = max(30, min(int(attr.get("visit_duration") or 120), 480))
            end_dt = cur_dt + timedelta(minutes=dur)
            loc = attr.get("location") or {}
            nav = ""
            if loc.get("longitude") and loc.get("latitude"):
                nav = f"\n高德导航: {build_amap_nav_url(name, loc['longitude'], loc['latitude'])}"
            ticket = attr.get("ticket_price") or 0
            desc = f"{attr.get('description') or name}\n门票参考: {ticket}元{nav}"

            lines.extend([
                "BEGIN:VEVENT",
                f"UID:trip-{day_idx}-{idx}-{base_dt.strftime('%Y%m%d')}@bysj-trip-planner",
                f"DTSTAMP:{now_stamp}",
                f"DTSTART;TZID=Asia/Shanghai:{cur_dt.strftime('%Y%m%dT%H%M%S')}",
                f"DTEND;TZID=Asia/Shanghai:{end_dt.strftime('%Y%m%dT%H%M%S')}",
                f"SUMMARY:{_ics_escape(f'[D{day_idx + 1}] {name}')}",
                f"LOCATION:{_ics_escape(addr)}",
                f"DESCRIPTION:{_ics_escape(desc)}",
                "END:VEVENT",
            ])
            # 预留 30 分钟交通缓冲
            cur_dt = end_dt + timedelta(minutes=30)

    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold_ics_line(l) for l in lines) + "\r\n"


def export_trip_to_markdown(plan: Dict[str, Any]) -> str:
    """将 TripPlan 导出为整洁的 Markdown 文档（适配 Notion / Obsidian）"""
    city = plan.get("city") or "旅行"
    start_date = plan.get("start_date") or ""
    end_date = plan.get("end_date") or ""
    out = [
        f"# {city} 旅行计划（{start_date} ~ {end_date}）",
        "",
        f"> {plan.get('overall_suggestions') or ''}",
        "",
    ]

    budget = plan.get("budget") or {}
    if budget:
        out.extend([
            "## 费用预算概览",
            f"- 总费用：约 **{budget.get('total', 0)} 元**（人均约 **{budget.get('per_person_cost', 0)} 元**）",
            f"- 门票：{budget.get('total_attractions', 0)} 元 ｜ 酒店：{budget.get('total_hotels', 0)} 元 ｜ 餐饮：{budget.get('total_meals', 0)} 元 ｜ 交通：{budget.get('total_transportation', 0)} 元",
            "",
        ])

    out.append("## 每日行程")
    for day in plan.get("days") or []:
        d_no = int(day.get("day_index", 0)) + 1
        out.extend([
            f"### 第 {d_no} 天（{day.get('date') or ''}）",
            f"- 概述：{day.get('description') or ''}",
            f"- 交通：{day.get('transportation') or ''} ｜ 住宿：{day.get('accommodation') or ''}",
        ])
        hotel = day.get("hotel")
        if isinstance(hotel, dict) and hotel.get("name"):
            out.append(f"- 推荐酒店：**{hotel['name']}**（{hotel.get('address') or ''}，{hotel.get('price_range') or ''}）")
        out.append("- 景点安排：")
        for idx, a in enumerate(day.get("attractions") or [], 1):
            loc = a.get("location") or {}
            nav = ""
            if loc.get("longitude") and loc.get("latitude"):
                nav = f" · [高德导航]({build_amap_nav_url(a.get('name', ''), loc['longitude'], loc['latitude'])})"
            out.append(
                f"  {idx}. **{a.get('name')}**（约 {a.get('visit_duration', 120)} 分钟，门票 {a.get('ticket_price', 0)} 元）— {a.get('address') or ''}{nav}"
            )
        meals = day.get("meals") or []
        if meals:
            meal_str = " ｜ ".join(f"{m.get('type')}: {m.get('name')}" for m in meals)
            out.append(f"- 餐饮推荐：{meal_str}")
        out.append("")

    return "\n".join(out)
