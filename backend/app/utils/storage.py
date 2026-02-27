import cloudinary
import cloudinary.uploader
from app.config import settings
import uuid

cloudinary.config(
    cloud_name=settings.CLOUDINARY_CLOUD_NAME,
    api_key=settings.CLOUDINARY_API_KEY,
    api_secret=settings.CLOUDINARY_API_SECRET
)

async def upload_image(file_bytes: bytes, folder: str, filename: str = None) -> str:
    try:
        if filename is None:
            filename = str(uuid.uuid4())

        result = cloudinary.uploader.upload(
            file_bytes,
            folder=f"rozgarlink/{folder}",
            public_id=filename,
            overwrite=True,
            resource_type="image",
            transformation=[
                {"width": 1000, "crop": "limit"},
                {"quality": "auto"},
                {"fetch_format": "auto"}
            ]
        )
        return result["secure_url"]
    except Exception as e:
        print(f"Error uploading image: {e}")
        return None

async def upload_profile_photo(file_bytes: bytes, user_id: str) -> str:
    return await upload_image(
        file_bytes,
        folder="profile_photos",
        filename=f"profile_{user_id}"
    )

async def upload_id_proof(file_bytes: bytes, user_id: str) -> str:
    return await upload_image(
        file_bytes,
        folder="id_proofs",
        filename=f"idproof_{user_id}"
    )

async def upload_job_image(file_bytes: bytes, job_id: str, image_number: int) -> str:
    return await upload_image(
        file_bytes,
        folder="job_images",
        filename=f"job_{job_id}_img{image_number}"
    )

async def delete_image(image_url: str) -> bool:
    try:
        public_id = image_url.split("/")[-1].split(".")[0]
        cloudinary.uploader.destroy(public_id)
        return True
    except Exception as e:
        print(f"Error deleting image: {e}")
        return False