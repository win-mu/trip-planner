"""Trip-Planner 新增功能与安全边界回归测试（离线零真实外部 API 调用）。

覆盖范围：
1. /api/trip/plan/stream SSE 事件流格式与异常降级
2. 云端行程同步 CRUD、版本自增、跨用户越权隔离（403/404）与只读分享链接
3. /api/trip/export/ics 与 /api/trip/export/markdown 中文城市名 RFC 5987 Content-Disposition 回归
4. /api/trip/asr 未配置密钥 503 提示与未登录 401 拦截
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

os.environ.setdefault("NL2SQL_SECRET", "unit-test-secret-32bytes-padding!!")
os.environ.setdefault("AMAP_API_KEY", "test-amap-key")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import jwt as pyjwt
import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.services import ratelimit, trip_store as ts_mod

SECRET = os.environ["NL2SQL_SECRET"]


def make_token(username="alice", role="user"):
    now = int(time.time())
    return pyjwt.encode(
        {"sub": username, "role": role, "iat": now, "exp": now + 3600},
        SECRET,
        algorithm="HS256",
    )


def _auth(username="alice", role="user"):
    return {"Authorization": f"Bearer {make_token(username, role)}"}


SAMPLE_REQ = {
    "city": "杭州",
    "start_date": "2026-07-01",
    "end_date": "2026-07-02",
    "travel_days": 2,
    "transportation": "公共交通",
    "accommodation": "舒适型酒店",
}

SAMPLE_PLAN = {
    "city": "杭州",
    "start_date": "2026-07-01",
    "end_date": "2026-07-02",
    "overall_suggestions": "西湖漫步，注意防晒",
    "days": [
        {
            "date": "2026-07-01",
            "day_index": 0,
            "description": "西湖经典一日游",
            "transportation": "地铁+步行",
            "accommodation": "湖滨酒店",
            "attractions": [
                {
                    "name": "西湖风景名胜区",
                    "address": "杭州市西湖区",
                    "visit_duration": 180,
                    "description": "湖光山色",
                    "ticket_price": 0,
                }
            ],
            "meals": [
                {"type": "lunch", "name": "楼外楼", "description": "西湖醋鱼", "estimated_cost": 120}
            ],
        }
    ],
}


class _StubStreamAgent:
    def __init__(self, should_fail: bool = False):
        self.should_fail = should_fail

    def plan_trip(self, request):
        return SAMPLE_PLAN

    def plan_trip_stream(self, request):
        yield {"type": "stage", "stage": "attractions", "message": "正在检索景点"}
        if self.should_fail:
            raise RuntimeError("模拟上游超时")
        yield {"type": "done", "data": SAMPLE_PLAN}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    store = ts_mod.TripStore(str(tmp_path / "trips.db"))
    monkeypatch.setattr("app.services.auth._resolve_shared_user_db", lambda: None)
    monkeypatch.setattr("app.api.routes.trip.get_trip_store", lambda: store)
    monkeypatch.setattr("app.api.routes.trip.get_trip_planner_agent", lambda: _StubStreamAgent())
    monkeypatch.delenv("ASR_API_KEY", raising=False)
    ratelimit.plan_limiter._user_min.clear()
    ratelimit.plan_limiter._user_day.clear()
    ratelimit.plan_limiter._ip_day.clear()
    with TestClient(app) as c:
        yield c


def test_sse_stream_success_and_error_event(client, monkeypatch):
    r = client.post("/api/trip/plan/stream", json=SAMPLE_REQ, headers=_auth("alice"))
    assert r.status_code == 200
    assert "text/event-stream" in r.headers.get("content-type", "")
    assert "event: stage" in r.text
    assert "event: done" in r.text
    assert "杭州" in r.text

    # 异常时 SSE 流应输出 error 事件而非断连 500
    monkeypatch.setattr(
        "app.api.routes.trip.get_trip_planner_agent",
        lambda: _StubStreamAgent(should_fail=True),
    )
    r_err = client.post("/api/trip/plan/stream", json=SAMPLE_REQ, headers=_auth("alice"))
    assert r_err.status_code == 200
    assert "event: error" in r_err.text


def test_export_ics_and_markdown_chinese_city_header(client):
    """回归：中文城市名必须走 RFC 5987 filename*=UTF-8''，禁止 Latin-1 500"""
    r_ics = client.post("/api/trip/export/ics", json={"plan": SAMPLE_PLAN}, headers=_auth("alice"))
    assert r_ics.status_code == 200, r_ics.text
    cd_ics = r_ics.headers.get("content-disposition", "")
    assert "filename*=UTF-8''" in cd_ics
    assert "BEGIN:VCALENDAR" in r_ics.text

    r_md = client.post("/api/trip/export/markdown", json={"plan": SAMPLE_PLAN}, headers=_auth("alice"))
    assert r_md.status_code == 200, r_md.text
    cd_md = r_md.headers.get("content-disposition", "")
    assert "filename*=UTF-8''" in cd_md
    assert "杭州" in r_md.text


def test_cloud_trip_sync_isolation_and_readonly_share(client):
    # alice 保存行程 v1
    r1 = client.post(
        "/api/trip/trips",
        json={"plan": SAMPLE_PLAN, "request": SAMPLE_REQ, "title": "杭州两日游", "note": "初稿"},
        headers=_auth("alice"),
    )
    assert r1.status_code == 200, r1.text
    trip_id = r1.json()["data"]["id"]
    assert r1.json()["data"]["version"] == 1

    # alice 更新行程 -> v2
    r2 = client.post(
        "/api/trip/trips",
        json={"trip_id": trip_id, "plan": SAMPLE_PLAN, "title": "杭州两日游·修订", "note": "微调"},
        headers=_auth("alice"),
    )
    assert r2.status_code == 200
    assert r2.json()["data"]["version"] == 2

    # bob 越权读取 / 修改 / 分享 / 删除均必须被拒绝（不得 500）
    assert client.get(f"/api/trip/trips/{trip_id}", headers=_auth("bob")).status_code == 404
    assert client.post(
        "/api/trip/trips",
        json={"trip_id": trip_id, "plan": SAMPLE_PLAN, "title": "恶意篡改"},
        headers=_auth("bob"),
    ).status_code == 403
    assert client.post(f"/api/trip/trips/{trip_id}/share", headers=_auth("bob")).status_code == 404
    assert client.delete(f"/api/trip/trips/{trip_id}", headers=_auth("bob")).status_code == 404

    # alice 生成只读分享链接 -> 匿名用户可读，且不暴露 owner
    sh = client.post(f"/api/trip/trips/{trip_id}/share", headers=_auth("alice"))
    assert sh.status_code == 200
    token = sh.json()["share_token"]
    pub = client.get(f"/api/trip/share/{token}")
    assert pub.status_code == 200
    assert pub.json()["data"]["city"] == "杭州"
    assert "owner" not in pub.json()["data"]

    # alice 删除后分享失效
    assert client.delete(f"/api/trip/trips/{trip_id}", headers=_auth("alice")).status_code == 200
    assert client.get(f"/api/trip/share/{token}").status_code == 404


def test_trip_asr_auth_and_missing_key(client):
    assert client.post(
        "/api/trip/asr",
        files={"file": ("v.webm", b"abc", "audio/webm")},
    ).status_code == 401

    r = client.post(
        "/api/trip/asr",
        headers=_auth("alice"),
        files={"file": ("v.webm", b"abc", "audio/webm")},
    )
    assert r.status_code == 503
    assert "ASR_API_KEY" in r.json()["detail"]


def test_webimage_name_clean_and_multi_provider_fallback(monkeypatch):
    from app.services import webimage_service as ws

    assert ws.clean_attraction_name("西湖风景名胜区(北门)") == "西湖风景名胜区"
    assert ws.clean_attraction_name("故宫博物院-游客中心") == "故宫博物院"
    assert ws._acceptable("https://mmbiz.qpic.cn/a.jpg") is False
    assert ws._acceptable("https://img.example.com/westlake.jpg", 800, 600) is True
    assert ws._acceptable("https://img.example.com/tiny.jpg", 100, 80) is False

    # 360 失败 -> 自动降级到 Bing 命中
    ws._CACHE.clear()
    monkeypatch.setattr(ws, "_search_so360", lambda q: None)
    monkeypatch.setattr(ws, "_search_bing_cn", lambda q: "https://tse1.mm.bing.net/th?id=test123")
    monkeypatch.setattr(ws, "_search_baidu", lambda q: None)

    url = ws.get_photo_url("西湖风景名胜区(北门)", city="杭州")
    assert url == "https://tse1.mm.bing.net/th?id=test123"


def test_budget_calculator_reconciliation_and_city_tiers():
    from app.services.budget_calculator import reconcile_budget

    def _make_itinerary(hotel_cost=450):
        return {
            "city": "上海",
            "days": [
                {
                    "date": "2026-07-01",
                    "hotel": {"name": "测试酒店", "estimated_cost": hotel_cost, "location": {"longitude": 121.47, "latitude": 31.23}},
                    "attractions": [
                        {"name": "外滩", "location": {"longitude": 121.49, "latitude": 31.24}},
                        {"name": "豫园", "location": {"longitude": 121.49, "latitude": 31.22}},
                    ],
                    "meals": [
                        {"type": "breakfast", "name": "早", "estimated_cost": 30},
                        {"type": "lunch", "name": "午", "estimated_cost": 50},
                        {"type": "dinner", "name": "晚", "estimated_cost": 80},
                    ],
                },
                {
                    "date": "2026-07-02",
                    "hotel": {"name": "测试酒店", "estimated_cost": hotel_cost, "location": {"longitude": 121.47, "latitude": 31.23}},
                    "attractions": [
                        {"name": "东方明珠", "location": {"longitude": 121.50, "latitude": 31.24}},
                    ],
                    "meals": [
                        {"type": "breakfast", "name": "早", "estimated_cost": 30},
                        {"type": "lunch", "name": "午", "estimated_cost": 50},
                        {"type": "dinner", "name": "晚", "estimated_cost": 80},
                    ],
                },
            ],
        }

    # 1) 上海 2天1晚 3人 舒适档（需 2 间房）
    it_sh = _make_itinerary(hotel_cost=550)
    b_sh = reconcile_budget(
        it_sh, city="上海", travel_days=2, people_count=3,
        budget_level="舒适", transportation="公共交通", accommodation="舒适型酒店",
        include_hotel=True, include_ticket=True, price_type="总价",
        ticket_details=[{"name": "东方明珠", "price": 199, "ticket_type": "paid"}],
    )
    # 门票 = 199 * 3
    assert b_sh["total_attractions"] == 597
    # 酒店 = 1晚 * 2间 * hotel.estimated_cost
    assert b_sh["rooms"] == 2 and b_sh["nights"] == 1
    assert b_sh["total_hotels"] == it_sh["days"][0]["hotel"]["estimated_cost"] * 1 * 2
    # 每日三餐回写之和 * 人数 必须严格等于 total_meals
    meals_sum_per_person = sum(m["estimated_cost"] for d in it_sh["days"] for m in d["meals"])
    assert b_sh["total_meals"] == meals_sum_per_person * 3
    # 总价严格等于四项明细之和
    assert b_sh["total"] == (
        b_sh["total_attractions"] + b_sh["total_hotels"]
        + b_sh["total_meals"] + b_sh["total_transportation"]
    )

    # 2) 同配置对比性价比城市（南昌）应明显低于上海
    it_nc = _make_itinerary(hotel_cost=260)
    b_nc = reconcile_budget(
        it_nc, city="南昌", travel_days=2, people_count=3,
        budget_level="舒适", transportation="公共交通", accommodation="舒适型酒店",
        include_hotel=True, include_ticket=True, price_type="总价",
        ticket_details=[{"name": "滕王阁", "price": 50, "ticket_type": "paid"}],
    )
    assert b_nc["total_meals"] < b_sh["total_meals"]
    assert b_nc["total_hotels"] < b_sh["total_hotels"]

    # 3) include_hotel=False 时酒店费必须强制为 0
    b_no_hotel = reconcile_budget(
        _make_itinerary(), city="上海", travel_days=2, people_count=2,
        budget_level="经济", transportation="打车", accommodation="经济型酒店",
        include_hotel=False, include_ticket=False, price_type="人均",
        ticket_details=[{"name": "东方明珠", "price": 199, "ticket_type": "paid"}],
    )
    assert b_no_hotel["total_hotels"] == 0
    assert b_no_hotel["total_attractions"] == 0
    assert b_no_hotel["display_cost"] == b_no_hotel["per_person_cost"]

