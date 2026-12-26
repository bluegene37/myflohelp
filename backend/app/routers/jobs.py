# Gene - Dec, 25, 2026: Staff endpoints for inspecting background job progress and history
from fastapi import APIRouter, Depends, HTTPException, Query
from ..auth import require_staff
from ..database import get_db
from ..services.job_runner import get_job_row, list_job_rows, request_job_cancel

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


@router.get("")
def list_jobs(
    status: str | None = Query(default=None),
    job_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    user=Depends(require_staff),
    conn=Depends(get_db),
):
    scoped_user_id = None if user.get("is_super_admin") else user["id"]
    items = list_job_rows(
        conn,
        user_id=scoped_user_id,
        status_filter=status,
        job_type=job_type,
        limit=limit,
    )
    return {"items": items, "total": len(items)}


@router.get("/{job_id}")
def get_job(
    job_id: str,
    user=Depends(require_staff),
    conn=Depends(get_db),
):
    job = get_job_row(conn, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if not user.get("is_super_admin") and job.get("created_by") != user["id"]:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


# Gene - Dec 26, 2026: Allow job owner or Super Admin to cancel a queued or running background job
@router.post("/{job_id}/cancel")
def cancel_job(
    job_id: str,
    user=Depends(require_staff),
    conn=Depends(get_db),
):
    job = get_job_row(conn, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if not user.get("is_super_admin") and job.get("created_by") != user["id"]:
        raise HTTPException(status_code=404, detail="Job not found")
    updated = request_job_cancel(conn, job_id)
    return updated or job
