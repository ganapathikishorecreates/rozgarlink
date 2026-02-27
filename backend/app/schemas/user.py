from pydantic import BaseModel, validator
from typing import Optional
from enum import Enum
from uuid import UUID
from datetime import datetime

class UserType(str, Enum):
    worker = "worker"
    hirer = "hirer"
    admin = "admin"

class WorkerCategory(str, Enum):
    construction = "construction"
    plumbing = "plumbing"
    electrical = "electrical"
    tailoring = "tailoring"
    painting = "painting"
    carpentry = "carpentry"
    cleaning = "cleaning"
    other = "other"

class UserRegister(BaseModel):
    full_name: str
    phone_number: str
    user_type: UserType
    worker_category: Optional[WorkerCategory] = None
    address: Optional[str] = None
    bio: Optional[str] = None

    @validator("phone_number")
    def validate_phone(cls, v):
        v = v.strip()
        if not v.startswith("+91"):
            raise ValueError("Phone number must start with +91")
        if len(v) != 13:
            raise ValueError("Phone number must be 13 characters including +91")
        if not v[3:].isdigit():
            raise ValueError("Phone number must contain only digits after +91")
        return v

    @validator("full_name")
    def validate_name(cls, v):
        if len(v.strip()) < 2:
            raise ValueError("Name must be at least 2 characters")
        return v.strip()

    @validator("worker_category")
    def validate_worker_category(cls, v, values):
        if values.get("user_type") == UserType.worker and v is None:
            raise ValueError("Worker category is required for workers")
        return v

class OTPRequest(BaseModel):
    phone_number: str

class OTPVerify(BaseModel):
    phone_number: str
    otp_code: str

class UserResponse(BaseModel):
    id: UUID
    full_name: str
    phone_number: str
    user_type: UserType
    is_verified: bool
    profile_photo_url: Optional[str] = None
    rating: float
    total_reviews: int
    total_jobs_completed: int
    is_available: bool
    worker_category: Optional[WorkerCategory] = None
    bio: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    address: Optional[str] = None
    bio: Optional[str] = None
    is_available: Optional[bool] = None
    worker_category: Optional[WorkerCategory] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse