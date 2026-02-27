from pydantic import BaseModel, validator
from typing import Optional
from uuid import UUID
from datetime import datetime

class ReviewCreate(BaseModel):
    job_id: UUID
    rating: float
    comment: Optional[str] = None

    @validator("rating")
    def validate_rating(cls, v):
        if v < 1.0:
            raise ValueError("Rating must be at least 1")
        if v > 5.0:
            raise ValueError("Rating cannot be more than 5")
        return round(v, 1)

    @validator("comment")
    def validate_comment(cls, v):
        if v is not None and len(v.strip()) < 5:
            raise ValueError("Comment must be at least 5 characters")
        return v

class ReviewResponse(BaseModel):
    id: UUID
    job_id: UUID
    reviewer_id: UUID
    reviewed_id: UUID
    rating: float
    comment: Optional[str] = None
    is_hirer_reviewing_worker: bool
    created_at: datetime

    class Config:
        from_attributes = True

class ReviewSummary(BaseModel):
    total_reviews: int
    average_rating: float
    five_star: int
    four_star: int
    three_star: int
    two_star: int
    one_star: int