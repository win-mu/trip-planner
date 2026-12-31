"""旅行计划云端持久化存储（SQLite WAL）：跨设备同步、版本历史与只读分享链接"""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_TRIP_DB = str(Path(__file__).resolve().parents[2] / "trips.db")


class TripStore:
    def __init__(self, path: Optional[str] = None):
        self.path = path or os.getenv("TRIP_DB", DEFAULT_TRIP_DB)
        self._ensure()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def _ensure(self):
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS saved_trips (
                    id TEXT PRIMARY KEY,
                    owner TEXT NOT NULL,
                    title TEXT NOT NULL,
                    city TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    request_json TEXT,
                    plan_json TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 1,
                    share_token TEXT UNIQUE,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS trip_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trip_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    note TEXT DEFAULT '',
                    plan_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_saved_trips_owner ON saved_trips(owner, updated_at DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_trip_versions_trip ON trip_versions(trip_id, version DESC)"
            )

    def save_trip(
        self,
        owner: str,
        plan: Dict[str, Any],
        request_data: Optional[Dict[str, Any]] = None,
        title: Optional[str] = None,
        trip_id: Optional[str] = None,
        note: str = "",
    ) -> Dict[str, Any]:
        """新建或更新行程（自动递增版本号并写入版本快照）"""
        now = datetime.now().isoformat(timespec="seconds")
        city = str(plan.get("city") or "未知城市")
        start_date = str(plan.get("start_date") or "")
        end_date = str(plan.get("end_date") or "")
        trip_title = (title or f"{city} {len(plan.get('days') or [])}日游").strip()[:80]
        plan_str = json.dumps(plan, ensure_ascii=False, default=str)
        req_str = json.dumps(request_data, ensure_ascii=False, default=str) if request_data else None

        with self._conn() as conn:
            if trip_id:
                existing = conn.execute(
                    "SELECT owner, version, share_token FROM saved_trips WHERE id=?",
                    (trip_id,),
                ).fetchone()
                if existing:
                    if existing[0] != owner:
                        raise PermissionError("无权修改他人行程")
                    new_ver = int(existing[1]) + 1
                    conn.execute(
                        "UPDATE saved_trips SET title=?, city=?, start_date=?, end_date=?, "
                        "request_json=COALESCE(?, request_json), plan_json=?, version=?, updated_at=? "
                        "WHERE id=? AND owner=?",
                        (trip_title, city, start_date, end_date, req_str, plan_str,
                         new_ver, now, trip_id, owner),
                    )
                    conn.execute(
                        "INSERT INTO trip_versions (trip_id, version, note, plan_json, created_at) "
                        "VALUES (?,?,?,?,?)",
                        (trip_id, new_ver, note[:200], plan_str, now),
                    )
                    return {
                        "id": trip_id,
                        "title": trip_title,
                        "version": new_ver,
                        "share_token": existing[2],
                        "updated_at": now,
                    }

            new_id = trip_id or uuid.uuid4().hex[:16]
            conn.execute(
                "INSERT INTO saved_trips "
                "(id, owner, title, city, start_date, end_date, request_json, plan_json, version, created_at, updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,1,?,?)",
                (new_id, owner, trip_title, city, start_date, end_date, req_str, plan_str, now, now),
            )
            conn.execute(
                "INSERT INTO trip_versions (trip_id, version, note, plan_json, created_at) "
                "VALUES (?,1,?,?,?)",
                (new_id, note[:200] or "初始版本", plan_str, now),
            )
            return {
                "id": new_id,
                "title": trip_title,
                "version": 1,
                "share_token": None,
                "updated_at": now,
            }

    def list_trips(self, owner: str, limit: int = 50) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, title, city, start_date, end_date, version, share_token, created_at, updated_at "
                "FROM saved_trips WHERE owner=? ORDER BY updated_at DESC LIMIT ?",
                (owner, min(max(1, limit), 100)),
            ).fetchall()
        cols = ["id", "title", "city", "start_date", "end_date", "version", "share_token", "created_at", "updated_at"]
        return [dict(zip(cols, r)) for r in rows]

    def get_trip(self, trip_id: str, owner: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT id, owner, title, city, start_date, end_date, request_json, plan_json, "
                "version, share_token, created_at, updated_at "
                "FROM saved_trips WHERE id=? AND owner=?",
                (trip_id, owner),
            ).fetchone()
            if not row:
                return None
            versions = conn.execute(
                "SELECT version, note, created_at FROM trip_versions WHERE trip_id=? ORDER BY version DESC LIMIT 20",
                (trip_id,),
            ).fetchall()
        return {
            "id": row[0],
            "owner": row[1],
            "title": row[2],
            "city": row[3],
            "start_date": row[4],
            "end_date": row[5],
            "request": json.loads(row[6]) if row[6] else None,
            "plan": json.loads(row[7]),
            "version": row[8],
            "share_token": row[9],
            "created_at": row[10],
            "updated_at": row[11],
            "versions": [{"version": v[0], "note": v[1], "created_at": v[2]} for v in versions],
        }

    def delete_trip(self, trip_id: str, owner: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM saved_trips WHERE id=? AND owner=?", (trip_id, owner))
            if cur.rowcount > 0:
                conn.execute("DELETE FROM trip_versions WHERE trip_id=?", (trip_id,))
                return True
            return False

    def create_share_token(self, trip_id: str, owner: str) -> Optional[str]:
        """生成或复用只读分享令牌"""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT share_token FROM saved_trips WHERE id=? AND owner=?",
                (trip_id, owner),
            ).fetchone()
            if not row:
                return None
            if row[0]:
                return row[0]
            token = secrets.token_urlsafe(12)
            conn.execute(
                "UPDATE saved_trips SET share_token=? WHERE id=? AND owner=?",
                (token, trip_id, owner),
            )
            return token

    def get_by_share_token(self, token: str) -> Optional[Dict[str, Any]]:
        """公开只读查看分享行程（不暴露 owner 敏感信息）"""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT id, title, city, start_date, end_date, plan_json, version, updated_at "
                "FROM saved_trips WHERE share_token=?",
                (token,),
            ).fetchone()
            if not row:
                return None
        return {
            "id": row[0],
            "title": row[1],
            "city": row[2],
            "start_date": row[3],
            "end_date": row[4],
            "plan": json.loads(row[5]),
            "version": row[6],
            "updated_at": row[7],
        }


_trip_store: Optional[TripStore] = None


def get_trip_store() -> TripStore:
    global _trip_store
    if _trip_store is None:
        _trip_store = TripStore()
    return _trip_store
