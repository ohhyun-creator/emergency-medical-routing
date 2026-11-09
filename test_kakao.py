
import os
import json
import time
from pathlib import Path

# ==========================================
# 1. API 키 및 테스트 데이터 불러오기
# ==========================================

API_KEY = None
BASE_DIR = Path(__file__).resolve().parent

# 환자 위치: 개발용 테스트 좌표
patient = {
    "latitude": 37.4024648,
    "longitude": 127.1076419,
    "needs_icu": False,
    "needs_surgery": False
}

API_URL = "https://apis-navi.kakaomobility.com/v1/directions"

# ==========================================
# 2. 병원까지 도로 이동시간 계산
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
        "priority": "RECOMMEND"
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

        data = response.json()
        route = data["routes"][0]

        if route.get("result_code") != 0:
            print(
                "경로 탐색 실패:",
                hospital["name"],
                route.get("result_msg")
            )
            return None

        summary = route["summary"]

        return {
            "distance_km": summary["distance"] / 1000,
            "duration_min": summary["duration"] / 60
        }

    except (
        requests.RequestException,
        KeyError,
        IndexError,
        ValueError
    ) as error:
        print(
            "API 오류:",
            hospital["name"],
            type(error).__name__
        )
        return None


# ==========================================
# 3. 병원별 의료조건 검사
# ==========================================

def check_hospital(hospital):
    reasons = []

    if hospital.get("emergency_beds", 0) <= 0:
        reasons.append("응급실 가용 병상 부족")

    if patient["needs_icu"]:
        if hospital.get("icu_beds", 0) <= 0:
            reasons.append("중환자실 가용 병상 부족")

    if patient["needs_surgery"]:
        if hospital.get("surgery_available") is not True:
            reasons.append("수술 가능 조건 미충족")

    return reasons


# ==========================================
# 4. 전체 병원 조회 및 추천
# ==========================================

def main():
    from dotenv import load_dotenv
    global API_KEY
    load_dotenv(BASE_DIR / ".env")
    API_KEY = os.getenv("KAKAO_REST_API_KEY")
    if not API_KEY:
        raise RuntimeError("카카오 인증정보가 없습니다.")
    with (BASE_DIR / "hospitals.json").open(encoding="utf-8") as stream:
        hospitals = json.load(stream)

    results = []

    print("\n========== 병원별 분석 결과 ==========\n")

    for hospital in hospitals:
        print(f"병원: {hospital['name']}")

        travel = get_travel_time(hospital)
        reasons = check_hospital(hospital)

        if travel:
            print(
                f"도로 이동거리: "
                f"{travel['distance_km']:.2f} km"
            )
            print(
                f"예상 이동시간: "
                f"{travel['duration_min']:.1f} 분"
            )
        else:
            print("예상 이동시간: 조회 실패")

        if reasons:
            print("의료조건: 미충족")
            print("사유:", ", ".join(reasons))
        else:
            print("의료조건: 충족 (가상 데이터 기준)")

        if not reasons and travel is not None:
            results.append({
                "name": hospital["name"],
                "distance_km": travel["distance_km"],
                "duration_min": travel["duration_min"]
            })

        print("-" * 40)

        # 요청을 짧은 간격으로 순차 실행
        time.sleep(0.2)


    # ==========================================
    # 5. 조건 충족 병원 추천 순위
    # ==========================================

    results.sort(
        key=lambda hospital: hospital["duration_min"]
    )

    print("\n========== 추천 결과 ==========\n")

    if not results:
        print("추천 가능한 후보 병원이 없습니다.")
    else:
        for rank, hospital in enumerate(results, start=1):
            print(
                f"{rank}순위: {hospital['name']} "
                f"| {hospital['duration_min']:.1f}분 "
                f"| {hospital['distance_km']:.2f}km"
            )

        print("\n※ 가상 데이터 기반 추천 결과입니다.")
        print("※ 실제 환자 수용 가능 여부는 의료기관 확인이 필요합니다.")


if __name__ == "__main__":
    main()
