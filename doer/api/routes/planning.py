from __future__ import annotations

import os

from fastapi import APIRouter, HTTPException

from ...planner.plan import plan_flow
from ..models import PlanRequest, PlanResponse

router = APIRouter()


@router.post("/plan", response_model=PlanResponse)
def plan(req: PlanRequest) -> PlanResponse:
    try:
        # Choose model from request, environment override, or sensible default
        selected_model = req.model or os.environ.get("DOER_PLANNER_MODEL") or "openai/gpt-5-mini"
        xml = plan_flow(
            task=req.task,
            model=selected_model,
            name=req.name or "planned_flow",
            attempts=req.attempts or 2,
            temperature=req.temperature or 0.1,
            max_tokens=req.max_tokens or 1200,
        )
        # Guard against blank or malformed results to avoid silent failures in UI
        if not isinstance(xml, str) or not xml.strip():
            raise HTTPException(status_code=502, detail="Planner returned empty result")
        if "<flow" not in xml:
            raise HTTPException(status_code=502, detail="Planner did not return DoerFlow XML")
        return PlanResponse(xml=xml)
    except Exception as exc:
        # Preserve raised HTTPException codes; otherwise wrap as 500
        if isinstance(exc, HTTPException):
            raise exc
        raise HTTPException(status_code=500, detail=str(exc))
