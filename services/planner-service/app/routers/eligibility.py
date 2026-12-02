import os
from fastapi import APIRouter, HTTPException
from pydantic import ValidationError
from app.schemas import EligibilityRequest, EligibilityResponse
from app.services import evaluator
from app.clients import fake_catalog
from app.clients.catalog import CatalogClient, CatalogUnavailableError

router = APIRouter()


def fetch_courses(codes):
    """Fake catalog if USE_FAKE_CATALOG=true, otherwise the real catalog service.
    Read at request time so tests can switch it with an environment variable."""
    if os.environ.get("USE_FAKE_CATALOG", "").lower() == "true":
        return fake_catalog.get_courses(codes)
    client = CatalogClient(base_url=os.environ.get("CATALOG_URL", "http://localhost:8001"))
    return client.get_courses(codes)


@router.post("/eligibility-checks", response_model=EligibilityResponse)
def create_eligibility_check(eligibilityRequest: EligibilityRequest):
    # normalize course codes
    eligibilityRequest.planned_codes = [c.upper().replace(" ", "") for c in eligibilityRequest.planned_codes]
    for completed_course in eligibilityRequest.completed_courses:
        completed_course.code = completed_course.code.upper().replace(" ", "")

    try:
        catalogResponseList = fetch_courses(eligibilityRequest.planned_codes)
    except CatalogUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Catalog service unavailable: {exc}") from exc
    except ValidationError as exc:
        raise HTTPException(status_code=502, detail="Catalog service returned data in an unexpected format") from exc

    return evaluator.evaluate(eligibilityRequest, catalogResponseList)