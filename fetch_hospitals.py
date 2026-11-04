
import os
import json
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import requests
from dotenv import load_dotenv

# ==========================================
# 1. 기본 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("NMC_API_KEY")

if not API_KEY:
    raise RuntimeError("NMC_API_KEY가 없습니다.")

API_URL = (
    "https://apis.data.go.kr/B552657/"
    "ErmctInfoInqireService/"
    "getEgytListInfoInqire"
)

PAGE_SIZE = 100
MAX_PAGES = 50

OUTPUT_FILE = BASE_DIR / "hospital_api_nationwide.json"


# ==========================================
# 2. 전국 병원정보 조회
# ==========================================

def fetch_hospitals():
    hospitals = {}
    total_count = None

    for page in range(1, MAX_PAGES + 1):
        params = {
            "serviceKey": API_KEY,
            "pageNo": page,
            "numOfRows": PAGE_SIZE
        }

        response = requests.get(
            API_URL,
            params=params,
            timeout=20
        )

        print(
            f"{page}페이지 HTTP:",
            response.status_code
        )

        response.raise_for_status()

        root = ET.fromstring(response.content)

        result_code = root.findtext(".//resultCode")

        if result_code != "00":
            raise RuntimeError(
                f"API 결과 코드: {result_code}"
            )

        items = root.findall(".//items/item")

        if total_count is None:
            total_text = root.findtext(".//totalCount")
            if total_text is not None:
                total_count = int(total_text)
                print("API 전체 건수:", total_count)

        if not items:
            break

        for item in items:
            hospital = {
                child.tag: (
                    child.text.strip()
                    if child.text else None
                )
                for child in item
            }

            hospital_id = hospital.get("hpid")

            if hospital_id:
                hospitals[hospital_id] = hospital

        print(
            "이번 페이지:",
            len(items),
            "건 / 누적 고유 병원:",
            len(hospitals),
            "곳"
        )

        if total_count is not None:
            if page * PAGE_SIZE >= total_count:
                break
        elif len(items) < PAGE_SIZE:
            break

        time.sleep(0.2)

    else:
        raise RuntimeError(
            "최대 페이지 제한에 도달했습니다. "
            "전체 데이터를 수집했는지 확인해야 합니다."
        )

    return list(hospitals.values()), total_count


# ==========================================
# 3. 결과 저장
# ==========================================

def main():
    print("전국 응급의료기관 수집 시작...")

    try:
        hospitals, total_count = fetch_hospitals()

        if not hospitals:
            print("조회된 병원이 없습니다.")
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
        print("========== 수집 결과 ==========")
        print("API 전체 건수:", total_count)
        print("수집된 고유 병원:", len(hospitals))
        print("저장 파일:", OUTPUT_FILE.name)

        print("\n처음 5곳:")

        for hospital in hospitals[:5]:
            print(
                hospital.get("hpid"),
                hospital.get("dutyName")
            )

    except (
        requests.RequestException,
        ET.ParseError,
        RuntimeError,
        ValueError
    ) as error:
        print("수집 실패:", type(error).__name__)
        print("기존 데이터 파일은 유지됩니다.")


if __name__ == "__main__":
    main()
