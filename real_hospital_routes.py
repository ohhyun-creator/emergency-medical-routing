
import os
import json
import math
import time
from pathlib import Path


# ==========================================
# 1. 환경설정 및 데이터 불러오기
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

KAKAO_API_KEY = None
DATA_FILE = BASE_DIR / "hospital_api_sample.json"
OUTPUT_FILE = BASE_DIR / "real_hospital_routes.json"

# ==========================================
# 2. 환자 위치 (기존 테스트 좌표)
# ==========================================

patient = {
    "latitude": 37.4024648,
    "longitude": 127.1076419
}

# 개발용 검색 설정
SEARCH_RADIUS_KM = 50
MAX_HOSPITALS = 5

API_URL = (
    "https://apis-navi.kakaomobility.com/v1/directions"
)

# ==========================================
# 3. 두 좌표 사이 직선거리 계산
# ==========================================

def calculate_distance(lat1, lon1, lat2, lon2):
    radius = 6371.0

    lat1 = math.radians(lat1)
    lon1 = math.radians(lon1)
    lat2 = math.radians(lat2)
    lon2 = math.radians(lon2)

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 2 * radius * math.asin(
        min(1.0, math.sqrt(a))
    )


# ==========================================
# 4. 주변 병원 검색
# ==========================================

def find_nearby_hospitals(hospitals):
    nearby_hospitals = []

    for hospital in hospitals:
        try:
            latitude = float(hospital["wgs84Lat"])
            longitude = float(hospital["wgs84Lon"])

            distance = calculate_distance(
                patient["latitude"],
                patient["longitude"],
                latitude,
                longitude
            )

            if distance <= SEARCH_RADIUS_KM:
                nearby_hospitals.append({
                    "hospital_id": hospital.get("hpid"),
                    "name": hospital.get("dutyName", "이름 미확인"),
                    "address": hospital.get("dutyAddr"),
                    "phone": hospital.get("dutyTel3")
                             or hospital.get("dutyTel1"),
                    "latitude": latitude,
                    "longitude": longitude,
                    "straight_distance_km": distance,
                    "medical_status": "unknown"
                })

        except (KeyError, TypeError, ValueError):
            continue

    nearby_hospitals.sort(
        key=lambda h: h["straight_distance_km"]
    )

    nearby_hospitals = nearby_hospitals[:MAX_HOSPITALS]

    return nearby_hospitals


# ==========================================
# 5. 카카오모빌리티 이동시간 계산
# ==========================================

def get_travel_time(hospital):
    import requests
    params = {
        "origin": (
            f"{patient['longitude']},"
            f"{patient['latitude']}"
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
                "Authorization": f"KakaoAK {KAKAO_API_KEY}"
            },
            params=params,
            timeout=15
        )

        response.raise_for_status()

        data = response.json()
        routes = data.get("routes", [])

        if not routes:
            return None

        route = routes[0]

        if route.get("result_code") != 0:
            print(
                "경로 탐색 실패:",
                route.get("result_msg", "원인 미확인")
            )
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
        ValueError,
        TypeError
    ) as error:
        print("경로 조회 오류:", type(error).__name__)
        return None


# ==========================================
# 6. 실제 병원 이동시간 비교
# ==========================================

def main():
    from dotenv import load_dotenv
    global KAKAO_API_KEY
    if OUTPUT_FILE.exists():
        raise FileExistsError("기존 결과 파일은 보존됩니다.")
    load_dotenv(BASE_DIR / ".env")
    KAKAO_API_KEY = os.getenv("KAKAO_REST_API_KEY")
    if not KAKAO_API_KEY:
        raise RuntimeError("카카오 인증정보가 없습니다.")
    with DATA_FILE.open(encoding="utf-8") as stream:
        hospitals = json.load(stream)
    nearby_hospitals = find_nearby_hospitals(hospitals)
    print("검색된 병원:", len(nearby_hospitals), "곳")

    results = []

    for hospital in nearby_hospitals:
        print("\n병원:", hospital["name"])

        travel = get_travel_time(hospital)

        if travel is None:
            print("이동시간 조회 실패")
        else:
            hospital.update(travel)
            results.append(hospital)

            print("도로 이동거리:", travel["distance_km"], "km")
            print("예상 이동시간:", travel["duration_min"], "분")

        print("의료자원 상태: 미확인")

        time.sleep(0.2)

    # ==========================================
    # 7. 이동시간 기준 정렬
    # ==========================================

    results.sort(
        key=lambda h: h["duration_min"]
    )

    for rank, hospital in enumerate(results, start=1):
        hospital["rank"] = rank

    print("\n========== 자동차 이동시간 비교 ==========\n")

    if not results:
        print("이동시간을 비교할 수 있는 병원이 없습니다.")
    else:
        for hospital in results:
            print(
                f"{hospital['rank']}순위: "
                f"{hospital['name']} | "
                f"{hospital['duration_min']}분 | "
                f"{hospital['distance_km']}km"
            )

    # ==========================================
    # 8. 결과 JSON 저장
    # ==========================================

    output = {
        "patient": patient,
        "search_radius_km": SEARCH_RADIUS_KM,
        "ranking_type": "travel_time_only",
        "medical_data_verified": False,
        "recommendations": results,
        "notice": (
            "이 결과는 자동차 이동시간 비교용입니다. "
            "응급실 병상과 중증진료 가능 여부는 미확인 상태이며, "
            "실제 환자 수용 가능성을 의미하지 않습니다."
        )
    }


    with open(OUTPUT_FILE, "x", encoding="utf-8") as file:
        json.dump(
            output,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("\n결과 저장:", OUTPUT_FILE.name)
    print("※ 의료자원 및 병원 수용 가능 여부 미확인")
    print("※ 실제 이송 판단에는 의료기관 및 119 확인 필요")


if __name__ == "__main__":
    main()
