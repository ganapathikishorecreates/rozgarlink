from pydantic import BaseModel, validator
from typing import Optional, List
from enum import Enum
from uuid import UUID
from datetime import datetime

class JobCategory(str, Enum):
    construction = "construction"
    plumbing = "plumbing"
    electrical = "electrical"
    tailoring = "tailoring"
    painting = "painting"
    carpentry = "carpentry"
    cleaning = "cleaning"
    other = "other"

class JobStatus(str, Enum):
    open = "open"
    accepted = "accepted"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"

class JobCreate(BaseModel):
    title: str
    description: str
    category: JobCategory
    fare: float
    is_urgent: bool = False
    latitude: float
    longitude: float
    address: str
    workers_needed: int = 1
    duration_days: int = 1

    @validator("title")
    def validate_title(cls, v):
        if len(v.strip()) < 5:
            raise ValueError("Title must be at least 5 characters")
        return v.strip()

    @validator("description")
    def validate_description(cls, v):
        if len(v.strip()) < 10:
            raise ValueError("Description must be at least 10 characters")
        return v.strip()

    @validator("fare")
    def validate_fare(cls, v):
        if v <= 0:
            raise ValueError("Fare must be greater than 0")
        return v

    @validator("workers_needed")
    def validate_workers_needed(cls, v):
        if v < 1:
            raise ValueError("At least 1 worker is needed")
        if v > 100:
            raise ValueError("Cannot hire more than 100 workers at once")
        return v

    @validator("duration_days")
    def validate_duration(cls, v):
        if v < 1:
            raise ValueError("Duration must be at least 1 day")
        return v

class JobUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    fare: Optional[float] = None
    is_urgent: Optional[bool] = None
    workers_needed: Optional[int] = None
    duration_days: Optional[int] = None
    status: Optional[JobStatus] = None

class JobResponse(BaseModel):
    id: UUID
    hirer_id: UUID
    worker_id: Optional[UUID] = None
    title: str
    description: str
    category: JobCategory
    status: JobStatus
    fare: float
    is_urgent: bool
    latitude: float
    longitude: float
    address: str
    image_urls: Optional[str] = None
    workers_needed: int
    duration_days: int
    platform_fee: Optional[float] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    accepted_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class JobFilter(BaseModel):
    category: Optional[JobCategory] = None
    is_urgent: Optional[bool] = None
    min_fare: Optional[float] = None
    max_fare: Optional[float] = None
    status: Optional[JobStatus] = None