from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.user import User, UserType
from app.models.job import Job, JobStatus
from app.schemas.user import UserResponse, UserUpdate
from app.schemas.review import ReviewSummary
from app.models.review import Review
from app.api.auth import get_current_user
from typing import Optional
import uuid

router = APIRouter(prefix="/hirers", tags=["Hirers"])

@router.get("/profile/{hirer_id}", response_model=UserResponse)
async def get_hirer_profile(
    hirer_id: str,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(User).where(
            User.id == uuid.UUID(hirer_id),
            User.user_type == UserType.hirer
        )
    )
    hirer = result.scalar_one_or_none()
    if not hirer:
        raise HTTPException(status_code=404, detail="Hirer not found")
    return hirer

@router.put("/profile/update")
async def update_hirer_profile(
    token: str,
    data: UserUpdate,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)
    if user.user_type != UserType.hirer:
        raise HTTPException(status_code=403, detail="Only hirers can access this")

    update_data = data.model_dump(exclude_none=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No data provided to update")

    for field, value in update_data.items():
        setattr(user, field, value)

    return {"message": "Profile updated successfully"}

@router.get("/my-jobs")
async def get_hirer_jobs(
    token: str,
    status: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)
    if user.user_type != UserType.hirer:
        raise HTTPException(status_code=403, detail="Only hirers can access this")

    query = select(Job).where(Job.hirer_id == user.id)

    if status:
        try:
            job_status = JobStatus[status]
            query = query.where(Job.status == job_status)
        except KeyError:
            raise HTTPException(status_code=400, detail="Invalid status")

    query = query.order_by(Job.created_at.desc())
    result = await db.execute(query)
    jobs = result.scalars().all()

    return {
        "total": len(jobs),
        "jobs": jobs
    }

@router.get("/dashboard")
async def get_hirer_dashboard(
    token: str,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)
    if user.user_type != UserType.hirer:
        raise HTTPException(status_code=403, detail="Only hirers can access this")

    all_jobs_result = await db.execute(
        select(Job).where(Job.hirer_id == user.id)
    )
    all_jobs = all_jobs_result.scalars().all()

    open_jobs = [j for j in all_jobs if j.status == JobStatus.open]
    active_jobs = [j for j in all_jobs if j.status == JobStatus.in_progress]
    completed_jobs = [j for j in all_jobs if j.status == JobStatus.completed]
    cancelled_jobs = [j for j in all_jobs if j.status == JobStatus.cancelled]

    total_spent = sum(j.fare for j in completed_jobs)
    total_platform_fee = sum(j.platform_fee or 0 for j in completed_jobs)

    return {
        "hirer_name": user.full_name,
        "total_jobs_posted": len(all_jobs),
        "open_jobs": len(open_jobs),
        "active_jobs": len(active_jobs),
        "completed_jobs": len(completed_jobs),
        "cancelled_jobs": len(cancelled_jobs),
        "total_spent": round(total_spent, 2),
        "total_platform_fee_paid": round(total_platform_fee, 2),
        "recent_jobs": all_jobs[:5]
    }

@router.get("/reviews/{hirer_id}")
async def get_hirer_reviews(
    hirer_id: str,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Review).where(
            Review.reviewed_id == uuid.UUID(hirer_id),
            Review.is_hirer_reviewing_worker == False
        )
    )
    reviews = result.scalars().all()

    if not reviews:
        return {
            "total_reviews": 0,
            "average_rating": 0.0,
            "reviews": []
        }

    total = len(reviews)
    average = sum(r.rating for r in reviews) / total
    five_star = sum(1 for r in reviews if r.rating >= 4.5)
    four_star = sum(1 for r in reviews if 3.5 <= r.rating < 4.5)
    three_star = sum(1 for r in reviews if 2.5 <= r.rating < 3.5)
    two_star = sum(1 for r in reviews if 1.5 <= r.rating < 2.5)
    one_star = sum(1 for r in reviews if r.rating < 1.5)

    summary = ReviewSummary(
        total_reviews=total,
        average_rating=round(average, 1),
        five_star=five_star,
        four_star=four_star,
        three_star=three_star,
        two_star=two_star,
        one_star=one_star
    )

    return {
        "summary": summary,
        "reviews": reviews
    }

@router.get("/search")
async def search_hirers(
    min_rating: Optional[float] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    query = select(User).where(User.user_type == UserType.hirer)

    if min_rating is not None:
        query = query.where(User.rating >= min_rating)

    query = query.order_by(User.rating.desc())
    result = await db.execute(query)
    hirers = result.scalars().all()
    return hirers