import math


def haversine_km(lat1, lng1, lat2, lng2) -> float:
    r = 6371.0
    p1, p2 = math.radians(float(lat1)), math.radians(float(lat2))
    dp = p2 - p1
    dl = math.radians(float(lng2) - float(lng1))
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def bounding_box(lat: float, lng: float, radius_km: float):
    dlat = radius_km / 111.0
    dlng = radius_km / (111.0 * max(math.cos(math.radians(lat)), 0.01))
    return lat - dlat, lat + dlat, lng - dlng, lng + dlng


def directions_links(lat, lng) -> dict:
    if lat is None or lng is None:
        return {}
    return {
        "neshan": f"https://neshan.org/maps/@{lat},{lng},16z",
        "balad": f"https://balad.ir/location?latitude={lat}&longitude={lng}&zoom=16",
        "google": f"https://www.google.com/maps/dir/?api=1&destination={lat},{lng}",
    }
