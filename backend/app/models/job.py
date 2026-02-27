from sqlalchemy import Column, String, Boolean, Float, DateTime, Enum, Text, Integer, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
import uuid
import enum

class JobStatus(enum.Enum):
    open = "open"
    accepted = "accepted"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"

class JobCategory(enum.Enum):
    construction = "construction"
    plumbing = "plumbing"
    electrical = "electrical"
    tailoring = "tailoring"
    painting = "painting"
    carpentry = "carpentry"
    cleaning = "cleaning"
    other = "other"

class Job(Base):
    __tablename__ = "jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    hirer_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    worker_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(Enum(JobCategory), nullable=False)
    status = Column(Enum(JobStatus), default=JobStatus.open)
    fare = Column(Float, nullable=False)
    is_urgent = Column(Boolean, default=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    address = Column(Text, nullable=False)
    image_urls = Column(Text, nullable=True)
    workers_needed = Column(Integer, default=1)
    duration_days = Column(Integer, default=1)
    platform_fee = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    accepted_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    hirer = relationship("User", foreign_keys=[hirer_id])
    worker = relationship("User", foreign_keys=[worker_id])