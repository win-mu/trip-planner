"""安全回归测试：JWT 鉴权（未登录 401）+ plan 限流（429）+ 健康检查放行。

运行：cd backend && python -m pytest tests/test_security.py -q
"""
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
from app.services import ratelimit

SECRET = os.environ["NL2SQL_SECRET"]


def make_token(username="alice", role="user", exp_delta=3600, secret=None):
    now = int(time.time())
    return pyjwt.encode(
        {"sub": username, "role": role, "iat": now, "exp": now + exp_delta},
        secret or SECRET, algorithm="HS256")


VALID_BODY = {
    "city": "北京",
    "start_date": "2026-06-01",
    "end_date": "2026-06-03",
    "travel_days": 3,
    "transportation": "公共交通",
    "accommodation": "经济型酒店",
}

STUB_PLAN = {
    "city": "北京", "start_date": "2026-06-01", "end_date": "2026-06-03",
    "days": [], "overall_suggestions": "ok",
}


class StubAgent:
    def plan_trip(self, request):
        return STUB_PLAN


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr("app.services.auth._resolve_shared_user_db", lambda: None)
    monkeypatch.setattr("app.api.routes.trip.get_trip_planner_agent",
                        lambda: StubAgent())
    monkeypatch.setattr("app.api.routes.poi.webimage_search",
                        lambda name: "http://img.example/x.jpg")
    # 清空限流窗口，避免用例互相影响
    ratelimit.plan_limiter._user_min.clear()
    ratelimit.plan_limiter._user_day.clear()
    ratelimit.plan_limiter._ip_day.clear()
    with TestClient(app) as c:
        yield c


def _auth(token):
    return {"Authorization": "Bearer " + token}


# ---------- 鉴权：未登录一律 401 ----------
def test_plan_without_token_401_not_422(client):
    """空 body 无 token 必须 401（而不是 422 参数校验错误）"""
    r = client.post("/api/trip/plan", json={})
    assert r.status_code == 401


def test_photo_without_token_401(client):
    r = client.get("/api/poi/photo", params={"name": "故宫"})
    assert r.status_code == 401


def test_poi_and_map_without_token_401(client):
    assert client.get("/api/poi/detail/abc").status_code == 401
    assert client.get("/api/poi/search", params={"keywords": "故宫"}).status_code == 401
    assert client.get("/api/map/poi", params={"keywords": "故宫", "city": "北京"}).status_code == 401
    assert client.get("/api/map/weather", params={"city": "北京"}).status_code == 401
    assert client.post("/api/map/route", json={}).status_code == 401


def test_bad_token_401(client):
    r = client.post("/api/trip/plan", json=VALID_BODY, headers=_auth("garbage"))
    assert r.status_code == 401


def test_expired_token_401(client):
    r = client.post("/api/trip/plan", json=VALID_BODY,
                    headers=_auth(make_token(exp_delta=-10)))
    assert r.status_code == 401
    assert "过期" in r.json()["detail"]


def test_wrong_secret_token_401(client):
    r = client.post("/api/trip/plan", json=VALID_BODY,
                    headers=_auth(make_token(secret="another-secret-xxxxxxxxxxxxxxxx")))
    assert r.status_code == 401


# ---------- 鉴权通过后的正常流程 ----------
def test_valid_token_passes_auth_then_body_validation(client):
    """有合法 token 但 body 非法 → 422（说明鉴权已通过、走到参数校验）"""
    r = client.post("/api/trip/plan", json={}, headers=_auth(make_token()))
    assert r.status_code == 422


def test_plan_success_with_valid_token(client):
    r = client.post("/api/trip/plan", json=VALID_BODY, headers=_auth(make_token()))
    assert r.status_code == 200
    assert r.json()["success"] is True


def test_photo_success_with_valid_token(client):
    r = client.get("/api/poi/photo", params={"name": "故宫"},
                   headers=_auth(make_token()))
    assert r.status_code == 200
    assert r.json()["data"]["photo_url"]


def test_health_open_without_token(client):
    assert client.get("/health").status_code == 200
    assert client.get("/api/trip/health").status_code == 200


# ---------- 限流 ----------
def test_rate_limit_per_minute(client, monkeypatch):
    monkeypatch.setattr(ratelimit, "RATE_PER_MIN", 2)
    monkeypatch.setattr(ratelimit, "DAILY_PER_USER", 100)
    h = _auth(make_token(username="bob"))
    assert client.post("/api/trip/plan", json=VALID_BODY, headers=h).status_code == 200
    assert client.post("/api/trip/plan", json=VALID_BODY, headers=h).status_code == 200
    r = client.post("/api/trip/plan", json=VALID_BODY, headers=h)
    assert r.status_code == 429


def test_rate_limit_daily_demo_quota(client, monkeypatch):
    monkeypatch.setattr(ratelimit, "RATE_PER_MIN", 100)
    monkeypatch.setattr(ratelimit, "DAILY_PER_USER", 100)
    monkeypatch.setattr(ratelimit, "DAILY_PER_DEMO", 2)
    demo = _auth(make_token(username="demo", role="demo"))
    user = _auth(make_token(username="carol"))
    assert client.post("/api/trip/plan", json=VALID_BODY, headers=demo).status_code == 200
    assert client.post("/api/trip/plan", json=VALID_BODY, headers=demo).status_code == 200
    assert client.post("/api/trip/plan", json=VALID_BODY, headers=demo).status_code == 429
    # 普通用户不受演示配额影响
    assert client.post("/api/trip/plan", json=VALID_BODY, headers=user).status_code == 200


def test_rate_limit_daily_per_user(client, monkeypatch):
    monkeypatch.setattr(ratelimit, "RATE_PER_MIN", 100)
    monkeypatch.setattr(ratelimit, "DAILY_PER_USER", 3)
    monkeypatch.setattr(ratelimit, "DAILY_PER_IP", 10000)
    h = _auth(make_token(username="dave"))
    for _ in range(3):
        assert client.post("/api/trip/plan", json=VALID_BODY, headers=h).status_code == 200
    assert client.post("/api/trip/plan", json=VALID_BODY, headers=h).status_code == 429


def test_rate_limit_per_ip(client, monkeypatch):
    monkeypatch.setattr(ratelimit, "RATE_PER_MIN", 100)
    monkeypatch.setattr(ratelimit, "DAILY_PER_USER", 100)
    monkeypatch.setattr(ratelimit, "DAILY_PER_DEMO", 100)
    monkeypatch.setattr(ratelimit, "DAILY_PER_IP", 2)
    ip_headers = {"X-Real-IP": "203.0.113.9"}
    for name in ("u1", "u2"):
        h = dict(_auth(make_token(username=name)), **ip_headers)
        assert client.post("/api/trip/plan", json=VALID_BODY, headers=h).status_code == 200
    h = dict(_auth(make_token(username="u3")), **ip_headers)
    assert client.post("/api/trip/plan", json=VALID_BODY, headers=h).status_code == 429
