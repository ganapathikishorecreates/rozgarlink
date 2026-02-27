from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.user import User, UserType
from app.models.job import Job, JobStatus
from app.models.review import Review
from app.schemas.review import ReviewCreate, ReviewResponse
from app.utils.notifications import notify_review_received
from app.api.auth import get_current_user
import uuid

router = APIRouter(prefix="/reviews", tags=["Reviews"])

@router.post("/create")
async def create_review(
    token: str,
    data: ReviewCreate,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)

    result = await db.execute(
        select(Job).where(Job.id == data.job_id)
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job.status != JobStatus.completed:
        raise HTTPException(
            status_code=400,
            detail="You can only review after job is completed"
        )

    if user.id != job.hirer_id and user.id != job.worker_id:
        raise HTTPException(
            status_code=403,
            detail="You are not part of this job"
        )

    is_hirer_reviewing = user.id == job.hirer_id

    if is_hirer_reviewing:
        reviewed_id = job.worker_id
    else:
        reviewed_id = job.hirer_id

    existing_review = await db.execute(
        select(Review).where(
            Review.job_id == data.job_id,
            Review.reviewer_id == user.id
        )
    )
    if existing_review.scalar_one_or_none():
        raise HTTPException(
            status_code=400,
            detail="You have already reviewed this job"
        )

    new_review = Review(
        id=uuid.uuid4(),
        job_id=data.job_id,
        reviewer_id=user.id,
        reviewed_id=reviewed_id,
        rating=data.rating,
        comment=data.comment,
        is_hirer_reviewing_worker=is_hirer_reviewing
    )
    db.add(new_review)
    await db.flush()

    reviewed_user_result = await db.execute(
        select(User).where(User.id == reviewed_id)
    )
    reviewed_user = reviewed_user_result.scalar_one_or_none()

    if reviewed_user:
        all_reviews_result = await db.execute(
            select(Review).where(Review.reviewed_id == reviewed_id)
        )
        all_reviews = all_reviews_result.scalars().all()
        total = len(all_reviews)
        average = sum(r.rating for r in all_reviews) / total
        reviewed_user.rating = round(average, 1)
        reviewed_user.total_reviews = total

        notify_review_received(
            str(reviewed_id),
            data.rating,
            user.full_name
        )

    return {
        "message": "Review submitted successfully!",
        "review_id": str(new_review.id),
        "rating_given": data.rating,
        "comment": data.comment
    }

@router.get("/job/{job_id}")
async def get_job_reviews(
    job_id: str,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Review).where(Review.job_id == uuid.UUID(job_id))
    )
    reviews = result.scalars().all()

    if not reviews:
        return {"message": "No reviews for this job yet", "reviews": []}

    return {
        "total": len(reviews),
        "reviews": reviews
    }

@router.get("/received/{user_id}")
async def get_reviews_received(
    user_id: str,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Review).where(Review.reviewed_id == uuid.UUID(user_id))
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

    return {
        "total_reviews": total,
        "average_rating": round(average, 1),
        "reviews": reviews
    }

@router.get("/given/{user_id}")
async def get_reviews_given(
    user_id: str,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Review).where(Review.reviewer_id == uuid.UUID(user_id))
    )
    reviews = result.scalars().all()

    return {
        "total": len(reviews),
        "reviews": reviews
    }

@router.delete("/delete/{review_id}")
async def delete_review(
    review_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)

    result = await db.execute(
        select(Review).where(Review.id == uuid.UUID(review_id))
    )
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    if review.reviewer_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="You can only delete your own reviews"
        )

    await db.delete(review)

    reviewed_user_result = await db.execute(
        select(User).where(User.id == review.reviewed_id)
    )
    reviewed_user = reviewed_user_result.scalar_one_or_none()

    if reviewed_user:
        remaining_reviews_result = await db.execute(
            select(Review).where(Review.reviewed_id == review.reviewed_id)
        )
        remaining_reviews = remaining_reviews_result.scalars().all()

        if remaining_reviews:
            total = len(remaining_reviews)
            average = sum(r.rating for r in remaining_reviews) / total
            reviewed_user.rating = round(average, 1)
            reviewed_user.total_reviews = total
        else:
            reviewed_user.rating = 0.0
            reviewed_user.total_reviews = 0

    return {"message": "Review deleted successfully"}