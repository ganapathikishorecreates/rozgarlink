from app.config import settings
from datetime import datetime

notification_storage = {}

def create_notification(user_id: str, title: str, message: str, notification_type: str, data: dict = None):
    try:
        if user_id not in notification_storage:
            notification_storage[user_id] = []

        notification = {
            "id": f"notif_{datetime.now().timestamp()}",
            "title": title,
            "message": message,
            "type": notification_type,
            "data": data or {},
            "is_read": False,
            "created_at": datetime.now().isoformat()
        }

        notification_storage[user_id].append(notification)
        return notification
    except Exception as e:
        print(f"Error creating notification: {e}")
        return None

def get_user_notifications(user_id: str) -> list:
    try:
        notifications = notification_storage.get(user_id, [])
        notifications.sort(key=lambda x: x["created_at"], reverse=True)
        return notifications
    except Exception as e:
        print(f"Error getting notifications: {e}")
        return []

def mark_notification_read(user_id: str, notification_id: str) -> bool:
    try:
        if user_id not in notification_storage:
            return False
        for notification in notification_storage[user_id]:
            if notification["id"] == notification_id:
                notification["is_read"] = True
                return True
        return False
    except Exception as e:
        print(f"Error marking notification: {e}")
        return False

def mark_all_read(user_id: str) -> bool:
    try:
        if user_id not in notification_storage:
            return False
        for notification in notification_storage[user_id]:
            notification["is_read"] = True
        return True
    except Exception as e:
        print(f"Error marking all notifications: {e}")
        return False

def get_unread_count(user_id: str) -> int:
    try:
        notifications = notification_storage.get(user_id, [])
        return sum(1 for n in notifications if not n["is_read"])
    except Exception as e:
        print(f"Error getting unread count: {e}")
        return 0

def notify_job_posted(hirer_id: str, job_title: str, job_id: str):
    create_notification(
        user_id=hirer_id,
        title="Job Posted Successfully!",
        message=f"Your job '{job_title}' is now live and visible to workers.",
        notification_type="job_posted",
        data={"job_id": job_id}
    )

def notify_job_accepted(hirer_id: str, worker_name: str, job_title: str, job_id: str):
    create_notification(
        user_id=hirer_id,
        title="Worker Accepted Your Job!",
        message=f"{worker_name} has accepted your job '{job_title}'.",
        notification_type="job_accepted",
        data={"job_id": job_id}
    )

def notify_worker_job_available(worker_id: str, job_title: str, job_id: str, distance_km: float):
    create_notification(
        user_id=worker_id,
        title="New Job Near You!",
        message=f"A new job '{job_title}' is available {distance_km} km from you.",
        notification_type="job_available",
        data={"job_id": job_id}
    )

def notify_payment_received(user_id: str, amount: float, job_title: str):
    create_notification(
        user_id=user_id,
        title="Payment Received!",
        message=f"You received ₹{amount} for job '{job_title}'.",
        notification_type="payment_received",
        data={"amount": amount}
    )

def notify_review_received(user_id: str, rating: float, reviewer_name: str):
    create_notification(
        user_id=user_id,
        title="New Review Received!",
        message=f"{reviewer_name} gave you a {rating} star rating.",
        notification_type="review_received",
        data={"rating": rating}
    )

def notify_job_completed(worker_id: str, job_title: str, job_id: str):
    create_notification(
        user_id=worker_id,
        title="Job Marked Complete!",
        message=f"The job '{job_title}' has been marked as completed.",
        notification_type="job_completed",
        data={"job_id": job_id}
    )
