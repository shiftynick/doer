from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter

from ...engine.parser import parse_flow
from ...engine.validator import validate_flow
from ..models import ValidateRequest, ValidateResponse

router = APIRouter()


@router.post("/validate", response_model=ValidateResponse)
def validate(req: ValidateRequest) -> ValidateResponse:
    # Write XML to a temporary in-memory file is not supported by parse_flow; use a temp file under a scratch dir.
    tmp_dir = Path(".doer/api-tmp")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = tmp_dir / "validate.xml"
    tmp_path.write_text(req.xml, encoding="utf-8")
    try:
        flow = parse_flow(tmp_path)
    except Exception as exc:
        # Surface XML parser error as a validation issue instead of 500
        return ValidateResponse(issues=[f"Parse error: {exc}"])
    issues = validate_flow(flow, tmp_path, strict_xsd=bool(req.strict_xsd))
    return ValidateResponse(issues=issues)

