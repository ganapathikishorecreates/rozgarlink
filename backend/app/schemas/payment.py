from pydantic import BaseModel, validator
from typing import Optional
from enum import Enum
from uuid import UUID
from datetime import datetime

class PaymentStatus(str, Enum):
    pending = "pending"
    completed = "completed"
    failed = "failed"
    refunded = "refunded"

class PaymentType(str, Enum):
    job_payment = "job_payment"
    platform_fee_worker = "platform_fee_worker"
    platform_fee_hirer = "platform_fee_hirer"

class PaymentCreate(BaseModel):
    job_id: UUID
    amount: float

    @validator("amount")
    def validate_amount(cls, v):
        if v <= 0:
            raise ValueError("Amount must be greater than 0")
        return round(v, 2)

class PaymentVerify(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str

class PaymentResponse(BaseModel):
    id: UUID
    job_id: UUID
    payer_id: UUID
    receiver_id: UUID
    amount: float
    platform_fee: float
    total_amount: float
    payment_type: PaymentType
    status: PaymentStatus
    razorpay_order_id: Optional[str] = None
    razorpay_payment_id: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class PaymentSummary(BaseModel):
    job_id: UUID
    job_fare: float
    platform_fee_percentage: float
    platform_fee_amount: float
    total_amount: float
    worker_receives: float