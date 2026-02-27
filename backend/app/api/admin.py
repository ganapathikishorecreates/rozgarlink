from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.database import get_db
from app.models.user import User, UserType
from app.models.job import Job, JobStatus
from app.models.payment import Payment, PaymentStatus
from app.models.review import Review
from app.api.auth import get_current_user
from typing import Optional
import uuid

router = APIRouter(prefix="/admin", tags=["Admin"])

async def verify_admin(token: str, db: AsyncSession) -> User:
    user = await get_current_user(token, db)
    if user.user_type != UserType.admin:
        raise HTTPException(
            status_code=403,
            detail="Access denied. Admins only."
        )
    return user

@router.get("/dashboard")
async def get_admin_dashboard(
    token: str,
    db: AsyncSession = Depends(get_db)
):
    await verify_admin(token, db)

    total_users_result = await db.execute(
        select(func.count(User.id))
    )
    total_users = total_users_result.scalar()

    total_workers_result = await db.execute(
        select(func.count(User.id)).where(
            User.user_type == UserType.worker
        )
    )
    total_workers = total_workers_result.scalar()

    total_hirers_result = await db.execute(
        select(func.count(User.id)).where(
            User.user_type == UserType.hirer
        )
    )
    total_hirers = total_hirers_result.scalar()

    total_jobs_result = await db.execute(
        select(func.count(Job.id))
    )
    total_jobs = total_jobs_result.scalar()

    active_jobs_result = await db.execute(
        select(func.count(Job.id)).where(
            Job.status == JobStatus.in_progress
        )
    )
    active_jobs = active_jobs_result.scalar()

    completed_jobs_result = await db.execute(
        select(func.count(Job.id)).where(
            Job.status == JobStatus.completed
        )
    )
    completed_jobs = completed_jobs_result.scalar()

    total_revenue_result = await db.execute(
        select(func.sum(Payment.platform_fee)).where(
            Payment.status == PaymentStatus.completed
        )
    )
    total_revenue = total_revenue_result.scalar() or 0.0

    total_transactions_result = await db.execute(
        select(func.count(Payment.id)).where(
            Payment.status == PaymentStatus.completed
        )
    )
    total_transactions = total_transactions_result.scalar()

    return {
        "platform_overview": {
            "total_users": total_users,
            "total_workers": total_workers,
            "total_hirers": total_hirers,
            "total_jobs": total_jobs,
            "active_jobs": active_jobs,
            "completed_jobs": completed_jobs,
        },
        "financial_overview": {
            "total_revenue": round(total_revenue, 2),
            "total_transactions": total_transactions,
        }
    }

@router.get("/users")
async def get_all_users(
    token: str,
    user_type: Optional[str] = Query(None),
    is_verified: Optional[bool] = Query(None),
    is_active: Optional[bool] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, le=100),
    db: AsyncSession = Depends(get_db)
):
    await verify_admin(token, db)

    query = select(User)

    if user_type:
        try:
            ut = UserType[user_type]
            query = query.where(User.user_type == ut)
        except KeyError:
            raise HTTPException(status_code=400, detail="Invalid user type")

    if is_verified is not None:
        query = query.where(User.is_verified == is_verified)

    if is_active is not None:
        query = query.where(User.is_active == is_active)

    offset = (page - 1) * limit
    query = query.offset(offset).limit(limit)
    query = query.order_by(User.created_at.desc())

    result = await db.execute(query)
    users = result.scalars().all()

    return {
        "page": page,
        "limit": limit,
        "total": len(users),
        "users": users
    }

@router.put("/users/verify-id/{user_id}")
async def verify_user_id(
    user_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    await verify_admin(token, db)

    result = await db.execute(
        select(User).where(User.id == uuid.UUID(user_id))
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.id_proof_verified = True

    return {
        "message": f"ID proof verified for {user.full_name}",
        "user_id": user_id
    }

@router.put("/users/ban/{user_id}")
async def ban_user(
    user_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    await verify_admin(token, db)

    result = await db.execute(
        select(User).where(User.id == uuid.UUID(user_id))
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.user_type == UserType.admin:
        raise HTTPException(status_code=403, detail="Cannot ban an admin")

    user.is_active = False

    return {
        "message": f"{user.full_name} has been banned",
        "user_id": user_id
    }

@router.put("/users/unban/{user_id}")
async def unban_user(
    user_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    await verify_admin(token, db)

    result = await db.execute(
        select(User).where(User.id == uuid.UUID(user_id))
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.is_active = True

    return {
        "message": f"{user.full_name} has been unbanned",
        "user_id": user_id
    }

@router.get("/jobs")
async def get_all_jobs(
    token: str,
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, le=100),
    db: AsyncSession = Depends(get_db)
):
    await verify_admin(token, db)

    query = select(Job)

    if status:
        try:
            job_status = JobStatus[status]
            query = query.where(Job.status == job_status)
        except KeyError:
            raise HTTPException(status_code=400, detail="Invalid status")

    offset = (page - 1) * limit
    query = query.offset(offset).limit(limit)
    query = query.order_by(Job.created_at.desc())

    result = await db.execute(query)
    jobs = result.scalars().all()

    return {
        "page": page,
        "limit": limit,
        "total": len(jobs),
        "jobs": jobs
    }

@router.delete("/jobs/remove/{job_id}")
async def remove_job(
    job_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    await verify_admin(token, db)

    result = await db.execute(
        select(Job).where(Job.id == uuid.UUID(job_id))
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    await db.delete(job)

    return {
        "message": "Job removed successfully",
        "job_id": job_id
    }

@router.get("/payments")
async def get_all_payments(
    token: str,
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, le=100),
    db: AsyncSession = Depends(get_db)
):
    await verify_admin(token, db)

    query = select(Payment)

    if status:
        try:
            payment_status = PaymentStatus[status]
            query = query.where(Payment.status == payment_status)
        except KeyError:
            raise HTTPException(status_code=400, detail="Invalid status")

    offset = (page - 1) * limit
    query = query.offset(offset).limit(limit)
    query = query.order_by(Payment.created_at.desc())

    result = await db.execute(query)
    payments = result.scalars().all()

    return {
        "page": page,
        "limit": limit,
        "total": len(payments),
        "payments": payments
    }

@router.delete("/reviews/remove/{review_id}")
async def remove_review(
    review_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    await verify_admin(token, db)

    result = await db.execute(
        select(Review).where(Review.id == uuid.UUID(review_id))
    )
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    reviewed_id = review.reviewed_id
    await db.delete(review)

    reviewed_user_result = await db.execute(
        select(User).where(User.id == reviewed_id)
    )
    reviewed_user = reviewed_user_result.scalar_one_or_none()

    if reviewed_user:
        remaining_result = await db.execute(
            select(Review).where(Review.reviewed_id == reviewed_id)
        )
        remaining = remaining_result.scalars().all()

        if remaining:
            total = len(remaining)
            average = sum(r.rating for r in remaining) / total
            reviewed_user.rating = round(average, 1)
            reviewed_user.total_reviews = total
        else:
            reviewed_user.rating = 0.0
            reviewed_user.total_reviews = 0

    return {"message": "Review removed by admin successfully"}