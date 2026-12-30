"""JWT 鉴权：与门户（/api/auth/login，见 DatabaseAgent/server.py）共用同一套令牌。

门户签发 payload {sub, role, exp}，HS256，密钥取环境变量 NL2SQL_SECRET。
当配置了共享用户库 HISTORY_DB（或同级默认位置）时，实时只读校验账号是否存在、是否禁用及最新 role，
确保管理员禁用账号后在 trip-planner 侧立即生效；若独立部署无共享库，则平滑降级为无状态验签。
"""

import logging
import os
import sqlite3
from pathlib import Path
from typing import Optional

import jwt as pyjwt
from dotenv import load_dotenv
from fastapi import HTTPException, Request

load_dotenv()

logger = logging.getLogger(__name__)

JWT_ALGORITHM = "HS256"
JWT_SECRET = os.getenv("NL2SQL_SECRET", "")


def _resolve_shared_user_db() -> Optional[str]:
    """定位共享用户库（优先环境变量 HISTORY_DB，其次云服 Docker 卷路径，最后本地开发相对路径）"""
    env_path = os.getenv("HISTORY_DB", "").strip()
    if env_path and Path(env_path).is_file():
        return env_path
    # 阿里云线上默认位置：nl2sql-backend 命名卷挂载目录
    cloud_vol = Path("/var/lib/docker/volumes/nl2sql_backend-data/_data/history.db")
    if cloud_vol.is_file():
        return str(cloud_vol)
    # 本地开发默认相对路径：trip-planner/backend/app/services/auth.py → BYSJ/DatabaseAgent/history.db
    candidate = Path(__file__).resolve().parents[5] / "DatabaseAgent" / "history.db"
    if candidate.is_file():
        return str(candidate)
    return None


def _lookup_user_status(username: str) -> Optional[dict]:
    """只读查询共享 users 表，返回 {username, role, disabled}；无共享库时返回 None 表示跳过"""
    db_path = _resolve_shared_user_db()
    if not db_path:
        return None
    try:
        uri = f"file:{Path(db_path).as_posix()}?mode=ro"
        with sqlite3.connect(uri, uri=True, timeout=3) as conn:
            cols = {r[1] for r in conn.execute("PRAGMA table_info(users)")}
            if "disabled" in cols:
                row = conn.execute(
                    "SELECT username, role, COALESCE(disabled, 0) FROM users WHERE username = ?",
                    (username,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT username, role, 0 FROM users WHERE username = ?",
                    (username,),
                ).fetchone()
            if row is None:
                return {"exists": False}
            return {
                "exists": True,
                "username": row[0],
                "role": row[1] or "user",
                "disabled": bool(row[2]),
            }
    except Exception as e:
        logger.warning("读取共享用户库失败（降级为无状态JWT校验）: %s", e)
        return None


def current_auth(request: Request) -> dict:
    """鉴权依赖：Bearer JWT → {username, role}；失败 401/403"""
    if not JWT_SECRET:
        raise HTTPException(503, "服务端鉴权未配置")
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "未登录")
    try:
        payload = pyjwt.decode(auth[7:], JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except pyjwt.ExpiredSignatureError:
        raise HTTPException(401, "登录已过期")
    except Exception:
        raise HTTPException(401, "无效令牌")

    username = payload.get("sub", "")
    role = payload.get("role", "user")

    status = _lookup_user_status(username)
    if status is not None:
        if not status.get("exists"):
            raise HTTPException(401, "账号不存在或已失效")
        if status.get("disabled"):
            raise HTTPException(403, "账号已被禁用")
        role = status.get("role", role)

    return {"username": username, "role": role}
