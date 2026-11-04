
import os
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import requests
from dotenv import load_dotenv

# ==========================================
# 1. 환경설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("NMC_API_KEY")

if not API_KEY:
    raise RuntimeError(
        ".env 파일에 NMC_API_KEY가 없습니다."
    )

# ==========================================
# 2. 응급실 실시간 가용정보 조회
# ==========================================

API_URL = (
    "https://apis.data.go.kr/B552657/"
    "ErmctInfoInqireService/"
    "getEmrrmRltmUsefulSckbdInfoInqire"
)

# 우선 경기도 용인시 처인구를 테스트
params = {
    "serviceKey": API_KEY,
    "STAGE1": "경기도",
    "STAGE2": "용인시 처인구",
    "pageNo": 1,
    "numOfRows": 100
}

print("응급실 실시간 가용정보 조회 시작...")

try:
    response = requests.get(
        API_URL,
        params=params,
        timeout=20
    )

    print("HTTP 상태 코드:", response.status_code)
    response.raise_for_status()

    root = ET.fromstring(response.content)

    result_code = root.findtext(".//resultCode")
    result_msg = root.findtext(".//resultMsg")

    print("API 결과 코드:", result_code)
    print("API 결과 메시지:", result_msg)

    if result_code not in (None, "00", "0"):
        print("API 오류가 발생했습니다.")
        raise SystemExit(1)

    items = root.findall(".//item")

    print("조회된 의료기관 수:", len(items))

    if not items:
        print("조회된 데이터가 없습니다.")
        print("응답 내용:", response.text[:500])
        raise SystemExit(0)

    # ======================================
    # 3. 전체 응답 필드 보존
    # ======================================

    hospitals = []

    for item in items:
        hospital = {
            child.tag: (
                child.text.strip()
                if child.text is not None
                else None
            )
            for child in item
        }

        hospitals.append(hospital)

    output_file = BASE_DIR / "emergency_beds_sample.json"

    with open(
        output_file,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            hospitals,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("\n========== 의료기관 정보 ==========\n")

    for hospital in hospitals[:5]:
        print("병원명:", hospital.get("dutyName"))
        print("병원 ID:", hospital.get("hpid"))
        print("-" * 40)

    print("\n========== 실제 반환된 필드 ==========\n")

    for key, value in hospitals[0].items():
        print(f"{key}: {value}")

    print("\n저장 완료:", output_file.name)
    print("※ 가용 병상 수 및 필드 의미는 아직 검증 전")

except requests.RequestException as error:
    print("API 요청 오류:", type(error).__name__)
    print("내용:", str(error).split("?")[0])

except ET.ParseError:
    print("XML 응답을 읽지 못했습니다.")
    if "response" in locals():
        print("응답 앞부분:", response.text[:300])
