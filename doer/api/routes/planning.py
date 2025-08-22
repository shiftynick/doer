from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ...planner.plan import plan_flow
from ..models import PlanRequest, PlanResponse

router = APIRouter()


@router.post("/plan", response_model=PlanResponse)
def plan(req: PlanRequest) -> PlanResponse:
    try:
        xml = plan_flow(
            task=req.task,
            model=req.model or "openai/gpt-5-mini",
            name=req.name or "planned_flow",
            attempts=req.attempts or 2,
            temperature=req.temperature or 0.1,
            max_tokens=req.max_tokens or 1200,
        )
        return PlanResponse(xml=xml)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

