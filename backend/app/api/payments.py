from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.user import User, UserType
from app.models.job import Job, JobStatus
from app.models.payment import Payment, PaymentStatus, PaymentType
from app.schemas.payment import PaymentCreate, PaymentVerify, PaymentResponse, PaymentSummary
from app.utils.notifications import notify_payment_received
from app.api.auth import get_current_user
from app.config import settings
import razorpay
import uuid
import hmac
import hashlib

router = APIRouter(prefix="/payments", tags=["Payments"])

def get_razorpay_client():
    if settings.RAZORPAY_KEY_ID == "fill_later":
        return None
    return razorpay.Client(
        auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
    )

@router.get("/summary/{job_id}")
async def get_payment_summary(
    job_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)

    result = await db.execute(
        select(Job).where(Job.id == uuid.UUID(job_id))
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    platform_fee_amount = job.fare * (settings.PLATFORM_FEE_PERCENTAGE / 100)
    total_amount = job.fare + platform_fee_amount
    worker_receives = job.fare - platform_fee_amount

    return PaymentSummary(
        job_id=uuid.UUID(job_id),
        job_fare=job.fare,
        platform_fee_percentage=settings.PLATFORM_FEE_PERCENTAGE,
        platform_fee_amount=round(platform_fee_amount, 2),
        total_amount=round(total_amount, 2),
        worker_receives=round(worker_receives, 2)
    )

@router.post("/create-order/{job_id}")
async def create_payment_order(
    job_id: str,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)
    if user.user_type != UserType.hirer:
        raise HTTPException(status_code=403, detail="Only hirers can make payments")

    result = await db.execute(
        select(Job).where(Job.id == uuid.UUID(job_id))
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.hirer_id != user.id:
        raise HTTPException(status_code=403, detail="This is not your job")
    if job.status != JobStatus.completed:
        raise HTTPException(status_code=400, detail="Job must be completed before payment")

    existing_payment = await db.execute(
        select(Payment).where(
            Payment.job_id == uuid.UUID(job_id),
            Payment.status == PaymentStatus.completed
        )
    )
    if existing_payment.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Payment already made for this job")

    platform_fee = job.fare * (settings.PLATFORM_FEE_PERCENTAGE / 100)
    total_amount = job.fare + platform_fee

    client = get_razorpay_client()

    if client is None:
        new_payment = Payment(
            id=uuid.uuid4(),
            job_id=uuid.UUID(job_id),
            payer_id=user.id,
            receiver_id=job.worker_id,
            amount=job.fare,
            platform_fee=platform_fee,
            total_amount=total_amount,
            payment_type=PaymentType.job_payment,
            status=PaymentStatus.pending,
            razorpay_order_id="dev_mode_order"
        )
        db.add(new_payment)
        await db.flush()

        return {
            "dev_mode": True,
            "message": "DEV MODE - Razorpay not configured yet",
            "payment_id": str(new_payment.id),
            "amount": total_amount,
            "platform_fee": platform_fee
        }

    order = client.order.create({
        "amount": int(total_amount * 100),
        "currency": "INR",
        "receipt": str(uuid.uuid4()),
        "notes": {
            "job_id": job_id,
            "hirer_id": str(user.id),
            "worker_id": str(job.worker_id)
        }
    })

    new_payment = Payment(
        id=uuid.uuid4(),
        job_id=uuid.UUID(job_id),
        payer_id=user.id,
        receiver_id=job.worker_id,
        amount=job.fare,
        platform_fee=platform_fee,
        total_amount=total_amount,
        payment_type=PaymentType.job_payment,
        status=PaymentStatus.pending,
        razorpay_order_id=order["id"]
    )
    db.add(new_payment)
    await db.flush()

    return {
        "order_id": order["id"],
        "amount": total_amount,
        "currency": "INR",
        "platform_fee": platform_fee,
        "payment_id": str(new_payment.id)
    }

@router.post("/verify")
async def verify_payment(
    data: PaymentVerify,
    token: str,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)

    result = await db.execute(
        select(Payment).where(
            Payment.razorpay_order_id == data.razorpay_order_id
        )
    )
    payment = result.scalar_one_or_none()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    client = get_razorpay_client()
    if client is not None:
        try:
            key_secret = settings.RAZORPAY_KEY_SECRET.encode()
            message = f"{data.razorpay_order_id}|{data.razorpay_payment_id}".encode()
            generated_signature = hmac.new(key_secret, message, hashlib.sha256).hexdigest()

            if generated_signature != data.razorpay_signature:
                payment.status = PaymentStatus.failed
                raise HTTPException(status_code=400, detail="Payment verification failed")
        except Exception:
            payment.status = PaymentStatus.failed
            raise HTTPException(status_code=400, detail="Payment verification failed")

    payment.status = PaymentStatus.completed
    payment.razorpay_payment_id = data.razorpay_payment_id

    worker_result = await db.execute(
        select(User).where(User.id == payment.receiver_id)
    )
    worker = worker_result.scalar_one_or_none()

    job_result = await db.execute(
        select(Job).where(Job.id == payment.job_id)
    )
    job = job_result.scalar_one_or_none()

    if worker and job:
        notify_payment_received(
            str(worker.id),
            payment.amount,
            job.title
        )

    return {
        "message": "Payment successful!",
        "payment_id": str(payment.id),
        "amount_paid": payment.total_amount,
        "worker_receives": payment.amount - payment.platform_fee
    }

@router.get("/history")
async def get_payment_history(
    token: str,
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)

    if user.user_type == UserType.hirer:
        result = await db.execute(
            select(Payment).where(Payment.payer_id == user.id)
        )
    else:
        result = await db.execute(
            select(Payment).where(Payment.receiver_id == user.id)
        )

    payments = result.scalars().all()

    total_amount = sum(
        p.total_amount for p in payments
        if p.status == PaymentStatus.completed
    )

    return {
        "total_transactions": len(payments),
        "total_amount": round(total_amount, 2),
        "payments": payments
    }