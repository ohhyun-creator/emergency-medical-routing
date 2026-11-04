
import os
import json
import requests
import xml.etree.ElementTree as ET

from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv


# ==========================================
# 1. 기본 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("NMC_API_KEY")

if not API_KEY:
    raise RuntimeError(
        ".env 파일에 NMC_API_KEY가 없습니다."
    )

API_URL = (
    "https://apis.data.go.kr/B552657/"
    "ErmctInfoInqireService/"
    "getSrsillDissAceptncPosblInfoInqire"
)

OUTPUT_FILE = BASE_DIR / "severe_conditions_sample.json"

# 기존 응급실 의료자원 조회와 같은 지역
STAGE1 = "경기도"
STAGE2 = "용인시 처인구"

PAGE_SIZE = 100
MAX_PAGES = 30


# ==========================================
# 2. 중증응급질환 정보 조회
# ==========================================

def fetch_severe_conditions():

    hospitals = []

    fetched_at = datetime.now(
        timezone.utc
    ).isoformat(timespec="seconds")

    for page_no in range(1, MAX_PAGES + 1):

        params = {
            "serviceKey": API_KEY,
            "STAGE1": STAGE1,
            "STAGE2": STAGE2,
            "pageNo": page_no,
            "numOfRows": PAGE_SIZE
        }

        response = requests.get(
            API_URL,
            params=params,
            timeout=20
        )

        print(
            "HTTP 상태 코드:",
            response.status_code
        )

        response.raise_for_status()

        root = ET.fromstring(response.content)

        result_code = root.findtext(".//resultCode")
        result_message = root.findtext(".//resultMsg")

        print("API 결과 코드:", result_code)
        print("API 결과 메시지:", result_message)

        if result_code not in ("00", "0"):
            raise ValueError(
                "API에서 정상 응답을 받지 못했습니다."
            )

        items = root.findall(".//items/item")

        for item in items:

            hospital = {
                child.tag.split("}")[-1]: (
                    child.text.strip()
                    if child.text is not None
                    else None
                )
                for child in item
            }

            # 의료정보 갱신 시각과 구분되는
            # 이번 프로그램의 데이터 수집 시각
            hospital["_fetched_at_utc"] = fetched_at

            hospitals.append(hospital)

        print(
            f"{page_no}페이지 조회:",
            len(items),
            "건"
        )

        total_text = root.findtext(".//totalCount")

        total_count = (
            int(total_text)
            if total_text and total_text.isdigit()
            else None
        )

        if not items:
            break

        if (
            total_count is not None
            and len(hospitals) >= total_count
        ):
            break

        if (
            total_count is None
            and len(items) < PAGE_SIZE
        ):
            break

    else:
        raise RuntimeError(
            "페이지 조회 제한에 도달했습니다."
        )

    return hospitals


# ==========================================
# 3. 실행 및 JSON 저장
# ==========================================

def main():

    print(
        "중증응급질환 진료 가능 정보 조회 시작..."
    )

    try:
        hospitals = fetch_severe_conditions()

    except (
        requests.RequestException,
        ET.ParseError,
        ValueError,
        RuntimeError
    ) as error:

        # API 키가 오류 메시지에 노출되지 않도록
        # 오류 종류만 출력
        print(
            "조회 실패:",
            type(error).__name__
        )
        return

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            hospitals,
            file,
            ensure_ascii=False,
            indent=2
        )

    print()
    print("========== 조회 결과 ==========")
    print("조회된 데이터:", len(hospitals), "건")

    for hospital in hospitals[:5]:

        print("------------------------------")
        print(
            "병원명:",
            hospital.get("dutyName", "미확인")
        )
        print(
            "병원 ID:",
            hospital.get("hpid", "미확인")
        )

    if hospitals:
        print()
        print("========== 실제 반환된 필드 ==========")

        for key, value in hospitals[0].items():
            print(f"{key}: {value}")

    print()
    print("저장 완료:", OUTPUT_FILE.name)
    print(
        "※ 진료 가능 여부의 의미는 "
        "실제 응답과 공식 안내서 확인 후 적용"
    )


if __name__ == "__main__":
    main()
