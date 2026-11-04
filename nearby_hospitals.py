
import os
import json
import math
import time
import requests
from pathlib import Path
from dotenv import load_dotenv

# =====================================
# 1. 기본 설정
# =====================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("KAKAO_REST_API_KEY")

DATA_FILE = BASE_DIR / "hospital_api_nationwide.json"
OUTPUT_FILE = BASE_DIR / "nearby_hospitals_result.json"

API_URL = "https://apis-navi.kakaomobility.com/v1/directions"

# 판교 인근 개발용 테스트 좌표
# 실제 사용자 GPS 위치가 아님
PATIENT = {
    "latitude": 37.4024648,
    "longitude": 127.1076419
}

# 최대 5개 병원 비교
MAX_HOSPITALS = 5

# 주변 병원이 적으면 검색 반경 확대
SEARCH_RADII = [20, 50, 100]


# =====================================
# 2. 좌표 사이 직선거리 계산
# =====================================

def distance_km(lat1, lon1, lat2, lon2):
    radius = 6371.0088

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)

    dlat = lat2 - lat1
    dlon = math.radians(lon2 - lon1)

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 2 * radius * math.asin(
        min(1, math.sqrt(max(0, a)))
    )


# =====================================
# 3. 전국 병원 중 주변 병원 검색
# =====================================

def find_nearby_hospitals(hospitals):
    candidates = []
    seen = set()

    for hospital in hospitals:
        if not isinstance(hospital, dict):
            continue

        hospital_id = hospital.get("hpid")

        if not hospital_id or hospital_id in seen:
            continue

        try:
            lat = float(hospital["wgs84Lat"])
            lon = float(hospital["wgs84Lon"])

            if not (
                math.isfinite(lat)
                and math.isfinite(lon)
                and -90 <= lat <= 90
                and -180 <= lon <= 180
            ):
                continue

            distance = distance_km(
                PATIENT["latitude"],
                PATIENT["longitude"],
                lat,
                lon
            )

            candidates.append({
                "hospital_id": hospital_id,
                "name": hospital.get("dutyName", "미확인"),
                "address": hospital.get("dutyAddr"),
                "phone": hospital.get("dutyTel3")
                         or hospital.get("dutyTel1"),
                "latitude": lat,
                "longitude": lon,
                "straight_distance_km": round(distance, 2),
                "medical_status": "unknown"
            })

            seen.add(hospital_id)

        except (KeyError, ValueError, TypeError):
            continue

    candidates.sort(
        key=lambda h: h["straight_distance_km"]
    )

    for radius in SEARCH_RADII:
        nearby = [
            h for h in candidates
            if h["straight_distance_km"] <= radius
        ]

        if len(nearby) >= MAX_HOSPITALS:
            return nearby[:MAX_HOSPITALS], radius

    return [
        h for h in candidates
        if h["straight_distance_km"] <= SEARCH_RADII[-1]
    ][:MAX_HOSPITALS], SEARCH_RADII[-1]


# =====================================
# 4. 카카오모빌리티 이동시간 계산
# =====================================

def get_travel_time(hospital):
    params = {
        "origin": (
            f"{PATIENT['longitude']},"
            f"{PATIENT['latitude']}"
        ),
        "destination": (
            f"{hospital['longitude']},"
            f"{hospital['latitude']}"
        ),
        "priority": "RECOMMEND",
        "summary": "true"
    }

    try:
        response = requests.get(
            API_URL,
            headers={
                "Authorization": f"KakaoAK {API_KEY}"
            },
            params=params,
            timeout=15
        )

        response.raise_for_status()

        route = response.json()["routes"][0]

        if route.get("result_code") != 0:
            return None

        summary = route["summary"]

        return {
            "distance_km": round(
                summary["distance"] / 1000, 2
            ),
            "duration_min": round(
                summary["duration"] / 60, 1
            )
        }

    except (
        requests.RequestException,
        KeyError,
        IndexError,
        ValueError,
        TypeError
    ):
        return None


# =====================================
# 5. 실행
# =====================================

def main():
    if not API_KEY:
        print("카카오 API 키가 없습니다.")
        return

    if not DATA_FILE.exists():
        print("hospital_api_nationwide.json 파일이 없습니다.")
        return

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        hospitals = json.load(f)

    print("\n전국 병원 데이터:", len(hospitals), "곳")

    nearby, radius = find_nearby_hospitals(hospitals)

    print("검색 직선반경:", radius, "km")
    print("경로 비교 후보:", len(nearby), "곳")

    results = []

    for hospital in nearby:
        print("\n경로 조회:", hospital["name"])

        travel = get_travel_time(hospital)

        if travel:
            hospital.update(travel)
            hospital["route_status"] = "success"
            results.append(hospital)

            print(
                f"이동시간: {travel['duration_min']}분"
            )
            print(
                f"도로거리: {travel['distance_km']}km"
            )
        else:
            print("경로 조회 실패")

        time.sleep(0.2)

    results.sort(
        key=lambda h: h["duration_min"]
    )

    print("\n========== 이동시간 비교 ==========")

    for rank, hospital in enumerate(results, start=1):
        hospital["rank"] = rank

        print(
            f"{rank}순위: {hospital['name']} | "
            f"{hospital['duration_min']}분 | "
            f"{hospital['distance_km']}km"
        )

    output = {
        "patient": PATIENT,
        "ranking_type": "travel_time_only",
        "medical_conditions_verified": False,
        "hospitals": results,
        "notice": (
            "의료조건은 미확인 상태입니다. "
            "실제 병원 수용 가능 여부는 별도 확인이 필요합니다."
        )
    }

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(
            output,
            f,
            ensure_ascii=False,
            indent=2
        )

    print("\n저장 완료:", OUTPUT_FILE.name)


if __name__ == "__main__":
    main()
