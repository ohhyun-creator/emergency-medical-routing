"""Shared Kakao directions request/response logic with no credential or network I/O.

The request fields and unit conversion come from nearby_hospitals.py. A caller
must supply the transport explicitly. Offline tests supply mock JSON responses.
"""

import math
from datetime import datetime, timezone

API_URL = "https://apis-navi.kakaomobility.com/v1/directions"


class EtaError(Exception):
    pass


def _coordinate(value, lower, upper):
    if type(value) not in (int, float) or not math.isfinite(value) or not lower <= value <= upper:
        raise ValueError("Invalid route coordinate")
    return value


def build_route_parameters(position, hospital):
    for point in (position, hospital):
        _coordinate(point.get("latitude"), -90, 90)
        _coordinate(point.get("longitude"), -180, 180)
    return {"origin": f"{position['longitude']},{position['latitude']}",
            "destination": f"{hospital['longitude']},{hospital['latitude']}",
            "priority": "RECOMMEND", "summary": "true"}


def parse_eta_response(data):
    routes = data.get("routes") if isinstance(data, dict) else None
    if not isinstance(routes, list) or not routes or not isinstance(routes[0], dict):
        raise EtaError("invalid_response")
    route = routes[0]
    if type(route.get("result_code")) is not int or route["result_code"] != 0:
        raise EtaError("route_unavailable")
    summary = route.get("summary")
    if not isinstance(summary, dict):
        raise EtaError("invalid_summary")
    values = [summary.get("duration"), summary.get("distance")]
    if any(type(value) not in (int, float) or not math.isfinite(value) or value < 0 for value in values):
        raise EtaError("invalid_summary")
    duration, distance = values
    return {"duration_seconds": duration, "duration_min": round(duration / 60, 1),
            "distance_m": distance, "distance_km": round(distance / 1000, 2)}


class KakaoEtaClient:
    mode = "injected_kakao_transport"

    def __init__(self, transport, *, clock=None):
        if not callable(transport):
            raise ValueError("An explicit transport is required")
        self._transport = transport
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def get_eta(self, position, hospital):
        params = build_route_parameters(position, hospital)
        try:
            data = self._transport(API_URL, params, 15)
        except Exception:
            raise EtaError("transport_error") from None
        result = parse_eta_response(data)
        now = self._clock()
        if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("Route clock must be timezone-aware")
        result["fetched_at_utc"] = now.astimezone(timezone.utc).isoformat()
        return result
