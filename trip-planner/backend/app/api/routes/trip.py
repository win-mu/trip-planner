"""旅行规划API路由（同步/SSE流式规划、局部修订、导出ICS/Markdown、云端保存与分享）"""

import json
import logging
import os
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from ...models.schemas import (
    TripRequest,
    TripPlanResponse,
)
from ...agents.trip_planner_agent import get_trip_planner_agent
from ...services.auth import current_auth
from ...services.ratelimit import client_ip, plan_limiter
from ...services.export_service import export_trip_to_ics, export_trip_to_markdown
from ...services.trip_store import get_trip_store

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/trip", tags=["旅行规划"])


class PatchDayRequest(BaseModel):
    """局部单日修订请求（不重跑整单）"""
    plan: Dict[str, Any] = Field(..., description="当前完整 TripPlan 对象")
    day_index: int = Field(..., ge=0, le=30, description="需要修订的天数索引（从 0 开始）")
    instruction: str = Field(..., min_length=2, max_length=300, description="局部修改要求")


class ExportPlanRequest(BaseModel):
    """导出请求"""
    plan: Dict[str, Any] = Field(..., description="完整 TripPlan 对象")


class SaveCloudTripRequest(BaseModel):
    """云端保存行程请求"""
    trip_id: Optional[str] = None
    title: Optional[str] = Field(default=None, max_length=80)
    plan: Dict[str, Any]
    request: Optional[Dict[str, Any]] = None
    note: str = Field(default="", max_length=200)


def _sse(event_type: str, payload: dict) -> str:
    body = json.dumps(payload, ensure_ascii=False, default=str)
    return f"event: {event_type}\ndata: {body}\n\n"


@router.post(
    "/plan",
    response_model=TripPlanResponse,
    summary="生成旅行计划",
    description="根据用户输入的旅行需求，并行多智能体协作生成详细的旅行计划"
)
def plan_trip(request: TripRequest, http_request: Request,
              auth: dict = Depends(current_auth)):
    plan_limiter.check(auth["username"], auth["role"], client_ip(http_request))
    try:
        logger.info(
            "收到旅行规划请求: city=%s dates=%s~%s days=%s user=%s",
            request.city, request.start_date, request.end_date,
            request.travel_days, auth.get("username"),
        )
        agent = get_trip_planner_agent()
        trip_plan = agent.plan_trip(request)
        return TripPlanResponse(
            success=True,
            message="旅行计划生成成功",
            data=trip_plan
        )
    except HTTPException:
        raise
    except Exception:
        logger.exception("生成旅行计划失败")
        raise HTTPException(status_code=500, detail="生成旅行计划失败，请稍后重试")


@router.post(
    "/plan/stream",
    summary="SSE 流式生成旅行计划",
    description="并行抓取景点/天气/酒店并通过 SSE 实时推送各阶段进度与最终行程，避免长请求超时"
)
def plan_trip_stream(request: TripRequest, http_request: Request,
                     auth: dict = Depends(current_auth)):
    plan_limiter.check(auth["username"], auth["role"], client_ip(http_request))
    agent = get_trip_planner_agent()

    def event_gen():
        try:
            for ev in agent.plan_trip_stream(request):
                yield _sse(ev.get("type", "message"), ev)
        except Exception:
            logger.exception("SSE 流式规划异常")
            yield _sse("error", {"type": "error", "message": "生成旅行计划失败，请稍后重试"})

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream; charset=utf-8",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post(
    "/patch",
    response_model=TripPlanResponse,
    summary="局部修订指定天数行程",
    description="仅修改指定某一天并重排顺路动线，保留其余天数不动"
)
def patch_trip_day(req: PatchDayRequest, http_request: Request,
                   auth: dict = Depends(current_auth)):
    plan_limiter.check(auth["username"], auth["role"], client_ip(http_request))
    try:
        agent = get_trip_planner_agent()
        updated = agent.patch_day(req.plan, req.day_index, req.instruction)
        return TripPlanResponse(
            success=True,
            message=f"第 {req.day_index + 1} 天行程已局部更新",
            data=updated,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception:
        logger.exception("局部修订行程失败")
        raise HTTPException(status_code=500, detail="局部修订失败，请稍后重试")


# ============ 导出接口（ICS 日历 / Markdown） ============

@router.post("/export/ics", summary="导出 RFC 5545 标准日历 (.ics)")
def export_ics(req: ExportPlanRequest, auth: dict = Depends(current_auth)):
    from urllib.parse import quote
    content = export_trip_to_ics(req.plan)
    city = str(req.plan.get("city") or "trip").replace(" ", "_")
    encoded = quote(f"trip_{city}.ics")
    return Response(
        content=content.encode("utf-8"),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename=\"trip.ics\"; filename*=UTF-8''{encoded}"},
    )


@router.post("/export/markdown", summary="导出 Markdown 行程文档")
def export_markdown(req: ExportPlanRequest, auth: dict = Depends(current_auth)):
    from urllib.parse import quote
    content = export_trip_to_markdown(req.plan)
    city = str(req.plan.get("city") or "trip").replace(" ", "_")
    encoded = quote(f"trip_{city}.md")
    return Response(
        content=content.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename=\"trip.md\"; filename*=UTF-8''{encoded}"},
    )


# ============ 云端行程持久化与只读分享 ============

@router.get("/trips", summary="获取我的云端行程列表")
def list_cloud_trips(auth: dict = Depends(current_auth)):
    store = get_trip_store()
    return {"success": True, "items": store.list_trips(auth["username"])}


@router.post("/trips", summary="保存/更新行程到云端")
def save_cloud_trip(req: SaveCloudTripRequest, auth: dict = Depends(current_auth)):
    store = get_trip_store()
    try:
        saved = store.save_trip(
            owner=auth["username"],
            plan=req.plan,
            request_data=req.request,
            title=req.title,
            trip_id=req.trip_id,
            note=req.note,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    return {"success": True, "data": saved}


@router.get("/trips/{trip_id}", summary="获取单条云端行程详情")
def get_cloud_trip(trip_id: str, auth: dict = Depends(current_auth)):
    store = get_trip_store()
    rec = store.get_trip(trip_id, auth["username"])
    if not rec:
        raise HTTPException(status_code=404, detail="行程不存在或无权访问")
    return {"success": True, "data": rec}


@router.delete("/trips/{trip_id}", summary="删除云端行程")
def delete_cloud_trip(trip_id: str, auth: dict = Depends(current_auth)):
    store = get_trip_store()
    if not store.delete_trip(trip_id, auth["username"]):
        raise HTTPException(status_code=404, detail="行程不存在或无权删除")
    return {"success": True}


@router.post("/trips/{trip_id}/share", summary="生成只读分享链接令牌")
def create_trip_share(trip_id: str, auth: dict = Depends(current_auth)):
    store = get_trip_store()
    token = store.create_share_token(trip_id, auth["username"])
    if not token:
        raise HTTPException(status_code=404, detail="行程不存在或无权分享")
    return {"success": True, "share_token": token}


@router.get("/share/{token}", summary="公开只读查看分享行程")
def view_shared_trip(token: str):
    store = get_trip_store()
    rec = store.get_by_share_token(token)
    if not rec:
        raise HTTPException(status_code=404, detail="分享链接无效或已失效")
    return {"success": True, "data": rec}


@router.post("/asr", summary="可选云端语音转文字（兼容 OpenAI /audio/transcriptions）")
async def trip_speech_to_text(
    file: UploadFile = File(...),
    auth: dict = Depends(current_auth),
):
    import httpx

    api_key = (os.getenv("ASR_API_KEY") or "").strip()
    if not api_key:
        raise HTTPException(status_code=503, detail="未配置云端 ASR_API_KEY，请使用浏览器原生语音识别或配置密钥")
    base_url = (os.getenv("ASR_BASE_URL") or "https://api.siliconflow.cn/v1").rstrip("/")
    model = (os.getenv("ASR_MODEL") or "FunAudioLLM/SenseVoiceSmall").strip()
    audio_bytes = await file.read()
    if not audio_bytes or len(audio_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="音频为空或超过 10MB 限制")
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{base_url}/audio/transcriptions",
                headers={"Authorization": f"Bearer {api_key}"},
                data={"model": model},
                files={"file": (file.filename or "audio.webm", audio_bytes, file.content_type or "audio/webm")},
            )
        if resp.status_code != 200:
            raise HTTPException(status_code=502, detail=f"ASR 服务返回 {resp.status_code}")
        data = resp.json()
        return {"success": True, "text": (data.get("text") or "").strip()}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Trip ASR 转写失败")
        raise HTTPException(status_code=502, detail=f"语音识别失败: {e}")


@router.get(
    "/health",
    summary="健康检查",
    description="检查旅行规划服务是否正常"
)
def health_check():
    try:
        get_trip_planner_agent()
        return {"status": "healthy", "service": "trip-planner"}
    except Exception:
        logger.exception("旅行规划健康检查失败")
        raise HTTPException(status_code=503, detail="服务暂不可用，请稍后重试")
