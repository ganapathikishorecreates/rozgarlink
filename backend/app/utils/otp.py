from twilio.rest import Client
from app.config import settings
import random
import string
from datetime import datetime, timedelta

otp_storage = {}

def generate_otp() -> str:
    return ''.join(random.choices(string.digits, k=6))

def store_otp(phone_number: str, otp: str):
    expiry = datetime.now() + timedelta(minutes=10)
    otp_storage[phone_number] = {
        "otp": otp,
        "expiry": expiry,
        "attempts": 0
    }

def verify_otp(phone_number: str, otp_code: str) -> bool:
    if phone_number not in otp_storage:
        return False
    
    stored = otp_storage[phone_number]
    
    if datetime.now() > stored["expiry"]:
        del otp_storage[phone_number]
        return False
    
    if stored["attempts"] >= 3:
        del otp_storage[phone_number]
        return False
    
    if stored["otp"] != otp_code:
        otp_storage[phone_number]["attempts"] += 1
        return False
    
    del otp_storage[phone_number]
    return True

async def send_otp(phone_number: str) -> bool:
    try:
        otp = generate_otp()
        store_otp(phone_number, otp)
        
        if settings.TWILIO_ACCOUNT_SID == "fill_later":
            print(f"DEV MODE - OTP for {phone_number}: {otp}")
            return True
        
        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        client.messages.create(
            body=f"Your RozgarLink OTP is: {otp}. Valid for 10 minutes. Do not share with anyone.",
            from_=settings.TWILIO_PHONE_NUMBER,
            to=phone_number
        )
        return True
    except Exception as e:
        print(f"Error sending OTP: {e}")
        return False