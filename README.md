# GoldenTime119 emergency-medical-routing

공공데이터 기반 응급의료기관 추천 후보 및 이송경로 서비스.

- kakao_client.py: 카카오 길찾기 API, 오류/응답/좌표 처리
- recommendation.py: 의료조건 검사와 예상 이동시간 오름차순 정렬
- test_kakao.py: 기존 병원별 분석 및 추천 후보 출력용 수동 실행 진입점
- hospitals.json: 기존 테스트 병원 3곳 유지
- [실제 병원 JSON 입력 규약](docs/hospital-input.md)

## 설치 및 실행

Python 3.10 이상:
```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python test_kakao.py
python test_kakao.py path/to/collected_hospitals.json
```

자동 테스트는 외부 네트워크를 차단하고 가짜 HTTP 응답을 사용하므로 API 키가 필요 없습니다.
수동 실행만 환경변수 또는 로컬 .env의 KAKAO_REST_API_KEY를 읽습니다.
.env와 키 파일은 커밋하지 마세요.

기존 도로 거리/시간 조회, 응급실/ICU/수술 조건, 병원별 출력, 요청 간격 0.2초를 유지합니다.
API 조회 실패 병원은 출력에는 남고 추천 후보에서는 제외됩니다.
미확인 병상은 필요한 조건을 충족했다고 취급하지 않습니다.

추천은 입력 데이터와 경로 정보에 따른 참고용 후보입니다.
실제 환자 수용 가능 여부 및 정보 최신성은 의료기관 확인이 필요합니다.
갱신 시각에 따른 자동 제외와 실제 의료데이터 수집 API 연결은 아직 구현하지 않았습니다.
