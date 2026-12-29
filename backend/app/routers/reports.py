from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from app.database import get_db
from app.deps import require_roles
from app.schemas.ai import ReportIn
from app.services import pdf_service, report_service
from app.utils.serialization import clean, clean_many

router = APIRouter(prefix="/api/reports", tags=["Reports"])
ROLES = ("admin", "manager")


@router.get("")
def list_reports(limit: int = Query(30, ge=1, le=100), user: dict = Depends(require_roles(*ROLES))):
    rows = get_db().reports.find({}, {"_id": 0, "content_md": 0, "data": 0}).sort("created_at", -1).limit(limit)
    return clean_many(rows)


@router.post("/generate", status_code=201)
def generate(body: ReportIn, user: dict = Depends(require_roles(*ROLES))):
    return report_service.generate(get_db(), body.report_type, body.month, user)


@router.get("/{report_id}")
def get_report(report_id: str, user: dict = Depends(require_roles(*ROLES))):
    r = get_db().reports.find_one({"report_id": report_id}, {"_id": 0})
    if not r:
        raise HTTPException(404, "Report not found")
    return clean(r)


@router.get("/{report_id}/download")
def download(report_id: str, format: Literal["md", "pdf"] = "md", user: dict = Depends(require_roles(*ROLES))):
    r = get_db().reports.find_one({"report_id": report_id}, {"_id": 0})
    if not r:
        raise HTTPException(404, "Report not found")
    if format == "pdf":
        return Response(pdf_service.report_pdf(r), media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{report_id}.pdf"'})
    return Response(r["content_md"], media_type="text/markdown",
                    headers={"Content-Disposition": f'attachment; filename="{report_id}.md"'})
