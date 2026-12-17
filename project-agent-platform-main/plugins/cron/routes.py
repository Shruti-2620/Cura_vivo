# pyrefly: ignore [missing-import]
from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
import croniter

from app.database.database import get_db
from app.database.models import User
from app.api.auth.auth import get_current_user
from plugins.organizations.models import OrganizationMembership
from plugins.cron.models import CronJob
from plugins.cron.timezone_utils import compute_next_run

router = APIRouter(prefix="/cron", tags=["CronJobs"])

class CronJobCreate(BaseModel):
    title: str
    description: Optional[str] = None
    cron_expression: str
    timezone: Optional[str] = "UTC"

@router.post("/")
async def create_cron_job(
    job_data: CronJobCreate,
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Verify access to org
    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.user_id == current_user.id,
        OrganizationMembership.organization_id == x_organization_id,
        OrganizationMembership.is_active == True
    ).first()
    
    if not membership:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    if not croniter.croniter.is_valid(job_data.cron_expression):
        raise HTTPException(status_code=400, detail="Invalid cron expression")

    next_run = compute_next_run(job_data.cron_expression, job_data.timezone)

    new_job = CronJob(
        organization_id=x_organization_id,
        created_by=current_user.id,
        title=job_data.title,
        description=job_data.description,
        cron_expression=job_data.cron_expression,
        user_timezone=job_data.timezone,
        is_active=True,
        next_run=next_run
    )
    db.add(new_job)
    db.commit()
    db.refresh(new_job)
    
    return {"status": "success", "job_id": new_job.id, "next_run": next_run}

@router.get("/")
async def list_cron_jobs(
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.user_id == current_user.id,
        OrganizationMembership.organization_id == x_organization_id,
        OrganizationMembership.is_active == True
    ).first()
    
    if not membership:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    jobs = db.query(CronJob).filter(
        CronJob.organization_id == x_organization_id,
        CronJob.created_by == current_user.id
    ).order_by(CronJob.id.desc()).all()
    
    return jobs

@router.delete("/{job_id}")
async def delete_cron_job(
    job_id: int,
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.user_id == current_user.id,
        OrganizationMembership.organization_id == x_organization_id,
        OrganizationMembership.is_active == True
    ).first()
    
    if not membership:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    job = db.query(CronJob).filter(
        CronJob.id == job_id,
        CronJob.organization_id == x_organization_id,
        CronJob.created_by == current_user.id
    ).first()
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    db.delete(job)
    db.commit()
    
    return {"status": "success", "message": "Cron job deleted"}
