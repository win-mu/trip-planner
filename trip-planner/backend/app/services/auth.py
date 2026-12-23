"""JWT 鉴权：与门户（/api/auth/login，见 DatabaseAgent/server.py）共用同一套令牌。

门户签发 payload {sub, role, exp}，HS256，密钥取环境变量 NL2SQL_SECRET。
本模块只做校验，不另造账号体系。未配置密钥时一律拒绝（fail-closed）。
"""

import os

import jwt as pyjwt
from dotenv import load_dotenv
from fastapi import HTTPException, Request

load_dotenv()

JWT_ALGORITHM = "HS256"
JWT_SECRET = os.getenv("NL2SQL_SECRET", "")


def current_auth(request: Request) -> dict:
    """鉴权依赖：Bearer JWT → {username, role}；失败 401"""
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
    return {"username": payload.get("sub", ""),
            "role": payload.get("role", "user")}
