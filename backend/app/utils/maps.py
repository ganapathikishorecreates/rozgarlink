import httpx
from app.config import settings

async def get_distance_and_duration(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float
) -> dict:
    try:
        if settings.GOOGLE_MAPS_API_KEY == "fill_later":
            return {
                "distance": "Calculating...",
                "duration": "Calculating...",
                "distance_meters": 0,
                "duration_seconds": 0
            }

        url = "https://maps.googleapis.com/maps/api/distancematrix/json"
        params = {
            "origins": f"{origin_lat},{origin_lng}",
            "destinations": f"{dest_lat},{dest_lng}",
            "mode": "driving",
            "language": "en",
            "key": settings.GOOGLE_MAPS_API_KEY
        }

        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params)
            data = response.json()

        if data["status"] == "OK":
            element = data["rows"][0]["elements"][0]
            if element["status"] == "OK":
                return {
                    "distance": element["distance"]["text"],
                    "duration": element["duration"]["text"],
                    "distance_meters": element["distance"]["value"],
                    "duration_seconds": element["duration"]["value"]
                }
        return None
    except Exception as e:
        print(f"Error getting distance: {e}")
        return None

async def get_address_from_coordinates(lat: float, lng: float) -> str:
    try:
        if settings.GOOGLE_MAPS_API_KEY == "fill_later":
            return f"Location at {lat}, {lng}"

        url = "https://maps.googleapis.com/maps/api/geocode/json"
        params = {
            "latlng": f"{lat},{lng}",
            "key": settings.GOOGLE_MAPS_API_KEY
        }

        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params)
            data = response.json()

        if data["status"] == "OK":
            return data["results"][0]["formatted_address"]
        return None
    except Exception as e:
        print(f"Error getting address: {e}")
        return None

async def get_nearby_jobs(
    worker_lat: float,
    worker_lng: float,
    jobs: list,
    max_distance_km: float = 10.0
) -> list:
    try:
        nearby = []
        for job in jobs:
            distance = calculate_straight_distance(
                worker_lat, worker_lng,
                job.latitude, job.longitude
            )
            if distance <= max_distance_km:
                job_dict = {
                    "job": job,
                    "distance_km": round(distance, 2)
                }
                nearby.append(job_dict)

        nearby.sort(key=lambda x: x["distance_km"])
        return nearby
    except Exception as e:
        print(f"Error getting nearby jobs: {e}")
        return []

def calculate_straight_distance(
    lat1: float, lng1: float,
    lat2: float, lng2: float
) -> float:
    from math import radians, sin, cos, sqrt, atan2
    R = 6371
    lat1, lng1, lat2, lng2 = map(radians, [lat1, lng1, lat2, lng2])
    dlat = lat2 - lat1
    dlng = lng2 - lng1
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlng/2)**2
    c = 2 * atan2(sqrt(a), sqrt(1-a))
    return R * c