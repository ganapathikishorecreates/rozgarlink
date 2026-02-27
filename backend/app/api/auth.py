from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.user import User, UserType, WorkerCategory
from app.schemas.user import UserRegister, OTPRequest, OTPVerify, UserResponse, Token
from app.utils.otp import send_otp, verify_otp
from app.utils.storage import upload_profile_photo, upload_id_proof
from app.config import settings
from datetime import datetime, timedelta
from jose import jwt
import uuid

router = APIRouter(prefix="/auth", tags=["Authentication"])

def create_access_token(user_id: str) -> str:
    expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "exp": expire
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

async def get_current_user(token: str, db: AsyncSession) -> User:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=401, detail="User not found")
        return user
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")

@router.post("/request-otp")
async def request_otp(data: OTPRequest):
    success = await send_otp(data.phone_number)
    if not success:
        raise HTTPException(
            status_code=500,
            detail="Failed to send OTP. Please try again."
        )
    return {"message": "OTP sent successfully", "phone_number": data.phone_number}

@router.post("/register")
async def register(
    data: UserRegister,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(User).where(User.phone_number == data.phone_number)
    )
    existing_user = result.scalar_one_or_none()
    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Phone number already registered"
        )

    new_user = User(
        id=uuid.uuid4(),
        full_name=data.full_name,
        phone_number=data.phone_number,
        user_type=UserType[data.user_type.value],
        worker_category=WorkerCategory[data.worker_category.value] if data.worker_category else None,
        address=data.address,
        bio=data.bio,
        is_verified=False,
        is_active=True,
        rating=0.0,
        total_reviews=0,
        total_jobs_completed=0,
        is_available=True
    )

    db.add(new_user)
    await db.flush()

    token = create_access_token(str(new_user.id))

    return {
        "message": "Registration successful. Please verify your phone number.",
        "token": token,
        "user_id": str(new_user.id)
    }

@router.post("/verify-otp")
async def verify_otp_endpoint(
    data: OTPVerify,
    db: AsyncSession = Depends(get_db)
):
    is_valid = verify_otp(data.phone_number, data.otp_code)
    if not is_valid:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired OTP"
        )

    result = await db.execute(
        select(User).where(User.phone_number == data.phone_number)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.is_verified = True
    token = create_access_token(str(user.id))

    return Token(
        access_token=token,
        token_type="bearer",
        user=UserResponse.model_validate(user)
    )

@router.post("/login")
async def login(
    data: OTPRequest,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(User).where(User.phone_number == data.phone_number)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=404,
            detail="No account found with this number. Please register first."
        )

    success = await send_otp(data.phone_number)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to send OTP")

    return {"message": "OTP sent successfully", "phone_number": data.phone_number}

@router.post("/upload-id-proof")
async def upload_id_proof_endpoint(
    token: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)
    file_bytes = await file.read()
    url = await upload_id_proof(file_bytes, str(user.id))
    if not url:
        raise HTTPException(status_code=500, detail="Failed to upload ID proof")
    user.id_proof_url = url
    return {"message": "ID proof uploaded successfully", "url": url}

@router.post("/upload-profile-photo")
async def upload_profile_photo_endpoint(
    token: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    user = await get_current_user(token, db)
    file_bytes = await file.read()
    url = await upload_profile_photo(file_bytes, str(user.id))
    if not url:
        raise HTTPException(status_code=500, detail="Failed to upload photo")
    user.profile_photo_url = url
    return {"message": "Profile photo uploaded successfully", "url": url}