from sqlalchemy import Column, String, Boolean, Float, DateTime, Enum, Text, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from app.database import Base
import uuid
import enum

class UserType(enum.Enum):
    worker = "worker"
    hirer = "hirer"
    admin = "admin"

class WorkerCategory(enum.Enum):
    construction = "construction"
    plumbing = "plumbing"
    electrical = "electrical"
    tailoring = "tailoring"
    painting = "painting"
    carpentry = "carpentry"
    cleaning = "cleaning"
    other = "other"

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    full_name = Column(String(100), nullable=False)
    phone_number = Column(String(15), unique=True, nullable=False)
    user_type = Column(Enum(UserType), nullable=False)
    is_verified = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    profile_photo_url = Column(String(500), nullable=True)
    id_proof_url = Column(String(500), nullable=True)
    id_proof_verified = Column(Boolean, default=False)
    address = Column(Text, nullable=True)
    rating = Column(Float, default=0.0)
    total_reviews = Column(Integer, default=0)
    total_jobs_completed = Column(Integer, default=0)
    is_available = Column(Boolean, default=True)
    worker_category = Column(Enum(WorkerCategory), nullable=True)
    bio = Column(Text, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())