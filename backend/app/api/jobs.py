from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.user import User, UserType
from app.models.job import Job, JobStatus, JobCategory
from app.schemas.job import JobCreate, JobUpdate, JobResponse, JobFilter
from app.utils.storage import upload_job_image
from app.utils.maps import get_nearby_jobs, get_distance_and_duration
from app.utils.notifications import notify_job_posted, notify_job_accepted, notify_job_completed, notify_worker_job_available
from app.api.auth import get_current_user
from typing import Optional, List
from datetime import datetime
import uuid

router = APIRouter(prefix="/jobs", tags=["Jobs"])

@router.post("/create")
async def create_job(
    token: str,
    data: JobCreate,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)
    if user.user_type != UserType.hirer:
        raise HTTPException(status_code=403, detail="Only hirers can post jobs")

    platform_fee = data.fare * (5 / 100)

    new_job = Job(
        id=uuid.uuid4(),
        hirer_id=user.id,
        title=data.title,
        description=data.description,
        category=JobCategory[data.category.value],
        fare=data.fare,
        is_urgent=data.is_urgent,
        latitude=data.latitude,
        longitude=data.longitude,
        address=data.address,
        workers_needed=data.workers_needed,
        duration_days=data.duration_days,
        platform_fee=platform_fee,
        status=JobStatus.open
    )

    db.add(new_job)
    await db.flush()

    notify_job_posted(str(user.id), data.title, str(new_job.id))

    return {
        "message": "Job posted successfully",
        "job_id": str(new_job.id),
        "platform_fee": platform_fee,
        "total_cost": data.fare + platform_fee
    }

@router.post("/upload-images/{job_id}")
async def upload_job_images(
    job_id: str,
    token: str,
    files: List[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)

    result = await db.execute(
        select(Job).where(Job.id == uuid.UUID(job_id))
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.hirer_id != user.id:
        raise HTTPException(status_code=403, detail="You can only upload images to your own jobs")
    if len(files) > 5:
        raise HTTPException(status_code=400, detail="Maximum 5 images allowed per job")

    image_urls = []
    for i, file in enumerate(files):
        file_bytes = await file.read()
        url = await upload_job_image(file_bytes, job_id, i + 1)
        if url:
            image_urls.append(url)

    job.image_urls = ",".join(image_urls)

    return {
        "message": "Images uploaded successfully",
        "image_urls": image_urls
    }

@router.get("/browse")
async def browse_jobs(
    token: str,
    category: Optional[str] = Query(None),
    is_urgent: Optional[bool] = Query(None),
    min_fare: Optional[float] = Query(None),
    max_fare: Optional[float] = Query(None),
    max_distance_km: float = Query(10.0),
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)
    if user.user_type != UserType.worker:
        raise HTTPException(status_code=403, detail="Only workers can browse jobs")

    query = select(Job).where(Job.status == JobStatus.open)

    if category:
        try:
            cat = JobCategory[category]
            query = query.where(Job.category == cat)
        except KeyError:
            raise HTTPException(status_code=400, detail="Invalid category")

    if is_urgent is not None:
        query = query.where(Job.is_urgent == is_urgent)

    if min_fare is not None:
        query = query.where(Job.fare >= min_fare)

    if max_fare is not None:
        query = query.where(Job.fare <= max_fare)

    result = await db.execute(query)
    all_jobs = result.scalars().all()

    if user.latitude and user.longitude:
        nearby = await get_nearby_jobs(
            user.latitude,
            user.longitude,
            all_jobs,
            max_distance_km
        )
        return {
            "total": len(nearby),
            "jobs": nearby
        }

    return {
        "total": len(all_jobs),
        "jobs": all_jobs
    }

@router.get("/details/{job_id}")
async def get_job_details(
    job_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)

    result = await db.execute(
        select(Job).where(Job.id == uuid.UUID(job_id))
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    distance_info = None
    if user.latitude and user.longitude:
        distance_info = await get_distance_and_duration(
            user.latitude, user.longitude,
            job.latitude, job.longitude
        )

    return {
        "job": job,
        "distance_info": distance_info
    }

@router.post("/accept/{job_id}")
async def accept_job(
    job_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)
    if user.user_type != UserType.worker:
        raise HTTPException(status_code=403, detail="Only workers can accept jobs")

    result = await db.execute(
        select(Job).where(Job.id == uuid.UUID(job_id))
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != JobStatus.open:
        raise HTTPException(status_code=400, detail="This job is no longer available")
    if job.hirer_id == user.id:
        raise HTTPException(status_code=400, detail="You cannot accept your own job")

    job.worker_id = user.id
    job.status = JobStatus.accepted
    job.accepted_at = datetime.utcnow()

    notify_job_accepted(
        str(job.hirer_id),
        user.full_name,
        job.title,
        str(job.id)
    )

    directions_url = f"https://www.google.com/maps/dir/?api=1&destination={job.latitude},{job.longitude}"

    return {
        "message": "Job accepted successfully!",
        "job_id": str(job.id),
        "job_title": job.title,
        "job_address": job.address,
        "fare": job.fare,
        "hirer_id": str(job.hirer_id),
        "directions_url": directions_url
    }

@router.put("/start/{job_id}")
async def start_job(
    job_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)

    result = await db.execute(
        select(Job).where(Job.id == uuid.UUID(job_id))
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.worker_id != user.id:
        raise HTTPException(status_code=403, detail="You are not assigned to this job")
    if job.status != JobStatus.accepted:
        raise HTTPException(status_code=400, detail="Job must be accepted before starting")

    job.status = JobStatus.in_progress

    return {"message": "Job started! Good luck!", "job_id": str(job.id)}

@router.put("/complete/{job_id}")
async def complete_job(
    job_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)

    result = await db.execute(
        select(Job).where(Job.id == uuid.UUID(job_id))
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.hirer_id != user.id:
        raise HTTPException(status_code=403, detail="Only the hirer can mark job as complete")
    if job.status != JobStatus.in_progress:
        raise HTTPException(status_code=400, detail="Job must be in progress to complete")

    job.status = JobStatus.completed
    job.completed_at = datetime.utcnow()

    worker_result = await db.execute(
        select(User).where(User.id == job.worker_id)
    )
    worker = worker_result.scalar_one_or_none()
    if worker:
        worker.total_jobs_completed += 1
        notify_job_completed(str(worker.id), job.title, str(job.id))

    return {
        "message": "Job marked as complete!",
        "job_id": str(job.id),
        "please_review": "Don't forget to leave a review for the worker!"
    }

@router.put("/cancel/{job_id}")
async def cancel_job(
    job_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)

    result = await db.execute(
        select(Job).where(Job.id == uuid.UUID(job_id))
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.hirer_id != user.id and job.worker_id != user.id:
        raise HTTPException(status_code=403, detail="You are not part of this job")
    if job.status in [JobStatus.completed, JobStatus.cancelled]:
        raise HTTPException(status_code=400, detail="This job cannot be cancelled")

    job.status = JobStatus.cancelled

    return {"message": "Job cancelled successfully", "job_id": str(job.id)}