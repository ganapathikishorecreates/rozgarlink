from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.database import get_db
from app.models.user import User, UserType
from app.schemas.user import UserResponse, UserUpdate
from app.schemas.review import ReviewSummary
from app.models.review import Review
from app.api.auth import get_current_user
from typing import Optional, List
import uuid

router = APIRouter(prefix="/workers", tags=["Workers"])

@router.get("/profile/{worker_id}", response_model=UserResponse)
async def get_worker_profile(
    worker_id: str,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(User).where(
            User.id == uuid.UUID(worker_id),
            User.user_type == UserType.worker
        )
    )
    worker = result.scalar_one_or_none()
    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found")
    return worker

@router.put("/profile/update")
async def update_worker_profile(
    token: str,
    data: UserUpdate,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)
    if user.user_type != UserType.worker:
        raise HTTPException(status_code=403, detail="Only workers can access this")

    update_data = data.model_dump(exclude_none=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No data provided to update")

    for field, value in update_data.items():
        setattr(user, field, value)

    return {"message": "Profile updated successfully"}

@router.put("/availability")
async def toggle_availability(
    token: str,
    is_available: bool,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)
    if user.user_type != UserType.worker:
        raise HTTPException(status_code=403, detail="Only workers can access this")

    user.is_available = is_available
    status_text = "available" if is_available else "unavailable"
    return {"message": f"You are now marked as {status_text}"}

@router.get("/search")
async def search_workers(
    category: Optional[str] = Query(None),
    min_rating: Optional[float] = Query(None),
    is_available: Optional[bool] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    query = select(User).where(User.user_type == UserType.worker)

    if category:
        from app.models.user import WorkerCategory
        try:
            cat = WorkerCategory[category]
            query = query.where(User.worker_category == cat)
        except KeyError:
            raise HTTPException(status_code=400, detail="Invalid category")

    if min_rating is not None:
        query = query.where(User.rating >= min_rating)

    if is_available is not None:
        query = query.where(User.is_available == is_available)

    query = query.order_by(User.rating.desc())
    result = await db.execute(query)
    workers = result.scalars().all()
    return workers

@router.get("/reviews/{worker_id}")
async def get_worker_reviews(
    worker_id: str,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Review).where(
            Review.reviewed_id == uuid.UUID(worker_id),
            Review.is_hirer_reviewing_worker == True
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

@router.get("/leaderboard")
async def get_worker_leaderboard(
    category: Optional[str] = Query(None),
    limit: int = Query(10, le=50),
    db: AsyncSession = Depends(get_db)
):
    query = select(User).where(
        User.user_type == UserType.worker,
        User.total_reviews > 0
    )

    if category:
        from app.models.user import WorkerCategory
        try:
            cat = WorkerCategory[category]
            query = query.where(User.worker_category == cat)
        except KeyError:
            raise HTTPException(status_code=400, detail="Invalid category")

    query = query.order_by(
        User.rating.desc(),
        User.total_reviews.desc(),
        User.total_jobs_completed.desc()
    ).limit(limit)

    result = await db.execute(query)
    workers = result.scalars().all()

    leaderboard = []
    for rank, worker in enumerate(workers, start=1):
        leaderboard.append({
            "rank": rank,
            "worker_id": str(worker.id),
            "full_name": worker.full_name,
            "category": worker.worker_category.value if worker.worker_category else None,
            "rating": worker.rating,
            "total_reviews": worker.total_reviews,
            "total_jobs_completed": worker.total_jobs_completed,
            "profile_photo_url": worker.profile_photo_url
        })

    return leaderboard