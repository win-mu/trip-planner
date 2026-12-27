"""旅行规划API路由"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from ...models.schemas import (
    TripRequest,
    TripPlanResponse,
    ErrorResponse
)
from ...agents.trip_planner_agent import get_trip_planner_agent
from ...services.auth import current_auth
from ...services.ratelimit import client_ip, plan_limiter

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/trip", tags=["旅行规划"])


@router.post(
    "/plan",
    response_model=TripPlanResponse,
    summary="生成旅行计划",
    description="根据用户输入的旅行需求,生成详细的旅行计划"
)
def plan_trip(request: TripRequest, http_request: Request,
              auth: dict = Depends(current_auth)):
    """
    生成旅行计划（需登录；按用户/IP 限流；同步函数由 FastAPI 线程池执行，不阻塞事件循环）

    Args:
        request: 旅行请求参数

    Returns:
        旅行计划响应
    """
    plan_limiter.check(auth["username"], auth["role"], client_ip(http_request))
    try:
        logger.info(
            "收到旅行规划请求: city=%s dates=%s~%s days=%s user=%s",
            request.city, request.start_date, request.end_date,
            request.travel_days, auth.get("username"),
        )

        agent = get_trip_planner_agent()
        trip_plan = agent.plan_trip(request)

        logger.info("旅行计划生成成功: city=%s user=%s",
                    request.city, auth.get("username"))

        return TripPlanResponse(
            success=True,
            message="旅行计划生成成功",
            data=trip_plan
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("生成旅行计划失败")
        raise HTTPException(
            status_code=500,
            detail="生成旅行计划失败，请稍后重试"
        )


@router.get(
    "/health",
    summary="健康检查",
    description="检查旅行规划服务是否正常"
)
def health_check():
    """健康检查"""
    try:
        get_trip_planner_agent()
        return {
            "status": "healthy",
            "service": "trip-planner"
        }
    except Exception:
        logger.exception("旅行规划健康检查失败")
        raise HTTPException(
            status_code=503,
            detail="服务暂不可用，请稍后重试"
        )
