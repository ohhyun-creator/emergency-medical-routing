
import os
import json
import time
from pathlib import Path
from datetime import datetime

import requests
from dotenv import load_dotenv

from medical_data import normalize_count, normalize_dataset, normalize_timestamps


# ==========================================
# 1. 기본 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

KAKAO_API_KEY = None

def configure_kakao():
    """Load credentials only when the live integration script is executed."""
    global KAKAO_API_KEY
    load_dotenv(BASE_DIR / ".env")

    KAKAO_API_KEY = os.getenv("KAKAO_REST_API_KEY")

    if not KAKAO_API_KEY:
        raise RuntimeError(
            ".env 파일에 KAKAO_REST_API_KEY가 없습니다."
        )

HOSPITAL_FILE = BASE_DIR / "hospital_api_sample.json"
RESOURCE_FILE = BASE_DIR / "emergency_beds_sample.json"
SEVERE_FILE = BASE_DIR / "severe_conditions_sample.json"
OUTPUT_FILE = BASE_DIR / "integrated_hospitals.json"

# 기존 테스트 출발지: 판교 인근
PATIENT = {
    "latitude": 37.4024648,
    "longitude": 127.1076419
}

KAKAO_URL = (
    "https://apis-navi.kakaomobility.com/v1/directions"
)


# ==========================================
# 2. JSON 파일 불러오기
# ==========================================

def load_json(file_path):
    if not file_path.exists():
        raise FileNotFoundError(
            f"필요한 파일이 없습니다: {file_path.name}"
        )

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError(
            f"{file_path.name}은 JSON 배열이어야 합니다."
        )

    return data


# ==========================================
# 3. 데이터 변환 도우미
# ==========================================

def to_float(value):
    if value is None or value == "":
        return None

    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_updated_at(value):
    return normalize_timestamps({"hvidate": value})["source_updated_at"]


def to_bed_count(value):
    # Compatibility helper; detailed value status lives in medical_data.
    return normalize_count(value)["value"]


def merge_hospital_data(hospitals, resources, severe_conditions=None, *, now=None, policy=None, validation_report=None):
    normalized = normalize_dataset(hospitals, resources, severe_conditions, now=now, policy=policy)
    if validation_report is not None:
        validation_report.update(normalized["validation"])
    merged = []
    for hospital in normalized["hospitals"]:
        # Keep legacy routing behavior; the common schema retains invalid coordinates too.
        if hospital["identity_status"] != "unique" or hospital["coordinate_status"] != "valid":
            continue
        resource_block = hospital["medical_resources"]
        severe_block = hospital["severe_conditions"]
        resource = resource_block["raw_records"][0] if resource_block["record_status"] == "matched" else None
        severe = severe_block["raw_records"][0] if severe_block["record_status"] == "matched" else None
        merged_hospital = {
            field: hospital[field] for field in
            ("hospital_id", "name", "address", "phone", "emergency_type", "latitude", "longitude")
        }
        merged_hospital.update({
            "medical_data": hospital,
            "medical_resources": resource,
            "medical_updated_at": resource_block["timestamps"]["source_updated_at"],
            "medical_status": "data_available" if resource is not None else "unknown",
            "severe_condition_data": severe,
            "severe_condition_status": "data_available" if severe is not None else "unknown",
            "surgery_available": None,
            "route_status": "not_checked", "distance_km": None, "duration_min": None,
        })
        for field in ("emergency_beds", "icu_beds", "operating_rooms", "trauma_icu_beds", "trauma_operating_rooms"):
            merged_hospital[field] = resource_block["items"][field]["value"]
        merged.append(merged_hospital)
    return merged


# ==========================================
# 5. 카카오모빌리티 이동시간 조회
# ==========================================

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
            KAKAO_URL,
            headers={
                "Authorization": (
                    f"KakaoAK {KAKAO_API_KEY}"
                )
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
        IndexError,
        TypeError,
        ValueError
    ) as error:

        # 오류 메시지에 인증키가 포함되지 않도록
        # 오류 종류만 표시
        print(
            "카카오 API 오류:",
            type(error).__name__
        )
        return None


# ==========================================
# 6. 전체 처리
# ==========================================

def main():

    configure_kakao()

    hospitals = load_json(HOSPITAL_FILE)
    resources = load_json(RESOURCE_FILE)
    severe_conditions = (
        load_json(SEVERE_FILE)
        if SEVERE_FILE.exists()
        else []
    )

    print("\n========== 데이터 불러오기 ==========\n")

    print("병원 기본정보:", len(hospitals), "곳")
    print("의료자원 데이터:", len(resources), "곳")

    validation_report = {}
    merged = merge_hospital_data(
        hospitals,
        resources,
        severe_conditions,
        validation_report=validation_report,
    )

    matched = [
        h for h in merged
        if h["medical_resources"] is not None
    ]

    print("좌표가 유효한 병원:", len(merged), "곳")
    print("의료자원 연결 성공:", len(matched), "곳")

    # 의료자원 정보가 연결된 병원부터
    # 이동시간을 조회한다.
    # 의료적 추천 가능을 뜻하지는 않는다.
    results = []

    print("\n========== 병원별 이동시간 ==========\n")

    for hospital in matched:

        print("병원:", hospital["name"])

        travel = get_travel_time(hospital)

        if travel:
            hospital.update(travel)
            hospital["route_status"] = "success"

            print(
                "도로 이동거리:",
                hospital["distance_km"],
                "km"
            )

            print(
                "예상 이동시간:",
                hospital["duration_min"],
                "분"
            )

        else:
            hospital["route_status"] = "failed"
            print("이동시간 조회 실패")

        print(
            "의료정보 갱신시각:",
            hospital["medical_updated_at"]
            or "미확인"
        )

        print("의료조건 판정: 미확인")
        print("-" * 40)

        results.append(hospital)

        time.sleep(0.2)

    # 성공한 경로를 앞에 두고 이동시간 순서 정렬
    results.sort(
        key=lambda h: (
            h["duration_min"] is None,
            h["duration_min"]
            if h["duration_min"] is not None
            else float("inf")
        )
    )

    rank = 1

    for hospital in results:
        if hospital["duration_min"] is not None:
            hospital["travel_time_rank"] = rank
            rank += 1
        else:
            hospital["travel_time_rank"] = None

    output = {
        "patient": PATIENT,
        "ranking_type": "travel_time_only",
        "medical_conditions_verified": False,
        "matched_hospital_count": len(matched),
        "validation": validation_report,
        "hospitals": results,
        "notice": (
            "실제 의료자원 원본 데이터를 연결했지만 "
            "가용 병상과 중증진료 가능 여부는 "
            "아직 검증되지 않았습니다. "
            "실제 환자 수용 가능성을 의미하지 않습니다."
        )
    }

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            output,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("\n========== 이동시간 비교 결과 ==========\n")

    if not results:
        print(
            "공통 병원 ID를 가진 데이터가 없습니다."
        )

    for hospital in results:

        rank = hospital["travel_time_rank"]

        if rank is None:
            print(
                hospital["name"],
                "| 경로 조회 실패"
            )
            continue

        print(
            f"{rank}순위: "
            f"{hospital['name']} | "
            f"{hospital['duration_min']}분 | "
            f"{hospital['distance_km']}km"
        )

    print("\n결과 저장 완료:", OUTPUT_FILE.name)
    print("※ 의료조건 충족 여부는 아직 미확인")
    print("※ 실제 수용 여부는 병원 및 119 확인 필요")


if __name__ == "__main__":
    main()
