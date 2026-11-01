"""Kakao routing adapter; imports never trigger network calls."""
import math
import requests

API_URL = "https://apis-navi.kakaomobility.com/v1/directions"


def valid_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def valid_coordinates(location):
    lat, lon = location.get("latitude"), location.get("longitude")
    return (valid_number(lat) and -90 <= lat <= 90
            and valid_number(lon) and -180 <= lon <= 180)


class KakaoClient:
    def __init__(self, api_key, get=None):
        if not api_key:
            raise ValueError("KAKAO_REST_API_KEY가 필요합니다.")
        self.api_key = api_key
        self.get = get or requests.get

    def get_travel_time(self, patient, hospital):
        """Return km/min, or None for invalid coordinates/API/route data."""
        if not valid_coordinates(patient) or not valid_coordinates(hospital):
            return None
        try:
            response = self.get(
                API_URL,
                headers={"Authorization": f"KakaoAK {self.api_key}"},
                params={
                    "origin": f"{patient['longitude']},{patient['latitude']}",
                    "destination": f"{hospital['longitude']},{hospital['latitude']}",
                    "priority": "RECOMMEND",
                }, timeout=15,
            )
            response.raise_for_status()
            route = response.json()["routes"][0]
            if route.get("result_code") != 0:
                return None
            summary = route["summary"]
            distance, duration = summary["distance"], summary["duration"]
            if not all(valid_number(v) and v >= 0 for v in (distance, duration)):
                return None
            return {"distance_km": distance / 1000, "duration_min": duration / 60}
        except (requests.RequestException, KeyError, IndexError, ValueError, TypeError, AttributeError):
            # Do not expose response bodies, headers, or credentials.
            return None
