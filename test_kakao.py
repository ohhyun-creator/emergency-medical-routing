"""Manual demo: python test_kakao.py [hospital JSON path]."""
import argparse
import json
import os
from pathlib import Path
import time

from kakao_client import KakaoClient
from recommendation import analyze_hospitals

patient = {
    "latitude": 37.4024648, "longitude": 127.1076419,
    "needs_icu": False, "needs_surgery": False,
}


def main():
    from dotenv import load_dotenv

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hospitals", nargs="?", type=Path,
                        default=Path(__file__).with_name("hospitals.json"))
    args = parser.parse_args()
    load_dotenv(Path(__file__).with_name(".env"))
    api_key = os.getenv("KAKAO_REST_API_KEY")
    if not api_key:
        parser.error(".env 또는 환경변수에 KAKAO_REST_API_KEY가 필요합니다.")
    with args.hospitals.open(encoding="utf-8") as source:
        hospitals = json.load(source)
    if not isinstance(hospitals, list) or not all(isinstance(h, dict) for h in hospitals):
        parser.error("병원 JSON은 객체 배열이어야 합니다.")
    client = KakaoClient(api_key)

    def get_travel_time(origin, hospital):
        result = client.get_travel_time(origin, hospital)
        time.sleep(0.2)
        return result

    analyses, results = analyze_hospitals(hospitals, patient, get_travel_time)
    print("\n========== 병원별 분석 결과 ==========\n")
    for item in analyses:
        print(f"병원: {item['hospital'].get('name', '이름 미확인')}")
        travel = item["travel"]
        if travel is not None:
            print(f"도로 이동거리: {travel['distance_km']:.2f} km")
            print(f"예상 이동시간: {travel['duration_min']:.1f} 분")
        else:
            print("예상 이동시간: 조회 실패 또는 위치 정보 미확인")
        if item["reasons"]:
            print("의료조건: 미충족 또는 미확인")
            print("사유:", ", ".join(item["reasons"]))
        else:
            print("의료조건: 입력 데이터상 충족")
        print("-" * 40)
    print("\n========== 추천 후보 결과 ==========\n")
    if not results:
        print("입력 조건과 경로 조회를 충족한 후보 병원이 없습니다.")
    for rank, hospital in enumerate(results, 1):
        print(f"{rank}순위: {hospital['name']} | {hospital['duration_min']:.1f}분 "
              f"| {hospital['distance_km']:.2f}km")
    print("※ 입력 데이터 기준 참고용 후보이며, 정보의 최신성은 별도 확인이 필요합니다.")
    print("※ 실제 환자 수용 가능 여부는 의료기관 확인이 필요합니다.")


if __name__ == "__main__":
    main()
