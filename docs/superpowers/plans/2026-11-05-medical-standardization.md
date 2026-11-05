# Medical data standardization implementation plan

**Goal:** 로컬 의료정보의 원본·값 상태·출처·최신성·병원 ID 검증을 제공한다.
**Architecture:** 표준 라이브러리만 사용하는 순수 변환 모듈과 오프라인 CLI를 추가한다. 기존 통합 코드에 표준화 결과를 추가하되 ETA 함수와 기존 결과 필드는 유지한다.
**Spec:** 사용자 요청(2026-11-05) 및 저장소 V13 PDF 15–17, 21–23쪽.
**Constraints:** API/외부 사이트/인증정보 접근 금지. 기존 JSON 변경 금지. GPS/UI/추천 판정/Push/Merge/배포 제외. 현재 작업 폴더에서 직접 구현한다.

## Design decisions

- 신규 모듈 우선: 원본 API 필드와 legacy ETA 출력을 유지하며 표준화 정보를 추가한다.
- 수량은 valid/zero/missing/negative/invalid_format으로 구분하고 원본을 보존한다.
- 중증질환은 available_reported/unavailable_reported/unknown이며 수용 확정 필드는 생성하지 않는다.
- hvidate와 _fetched_at_utc는 별도 검사한다. 중증질환 원천 갱신시각은 unknown이다.
- 날짜만 있거나 시간대 없는 ISO 시각은 거부한다. 14자리 hvidate는 설정된 원천 시간대(기본 +09:00, 프로젝트 가정)로 해석한다.
- 중복 ID는 동일 행이어도 자동 선택하지 않는다. 모든 원본을 보존하고 duplicate로 격리한다. 이름·구기관코드로 대체 결합하지 않는다.
- V13에서 확인한 필드만 명칭을 부여한다. 알려지지 않은 필드와 별칭 충돌은 미검증/충돌로 기록한다.
- 출력 파일은 exclusive create로 기존 파일을 보호한다.

## Tasks

- [x] 1. `tests/test_medical_data.py`: 수량, 질환, 최신성, 중복/불일치, 원본 보존 테스트를 작성하고 실패 확인. `medical_data.py` 및 `medical_field_definitions.py` 구현 후 통과 확인.
- [x] 2. `tests/test_standardize_medical_data.py`: CLI 로컬 변환·덮어쓰기 거부 테스트. `standardize_medical_data.py` 구현.
- [x] 3. 기존 통합 코드에 표준화 결과 연결, 수집기에 수집 시각 기록. mock ETA 회귀 테스트 및 로컬 JSON 전체 검사.
- [x] 4. 스키마/근거/사용법/제약 문서 작성, 최종 검토, 전체 unittest와 JSON SHA-256 보존 확인.

## Review focus

불리언·소수·잘못된 날짜·미래 시각·경계 시각, 문자열 ID 공백 및 중복, 대소문자 별칭 충돌, 원천 시각 없는 최근 수집, 기준 병상과 가용 병상의 혼동을 테스트한다.

## Progress

- 저장소 초기 git status는 clean. V13 PDF가 사용자에 의해 추가됨.
- Python 3.12.14 사용. requests/dotenv/pytest 미설치이므로 새 기능과 테스트는 표준 라이브러리만 사용. ETA 회귀는 의존 모듈과 응답을 mock 처리한다.
- 실제 API와 .env를 사용하는 기존 실행 스크립트는 검증 중 실행하지 않는다.
- 구현 전 새 모듈 부재와 import 시 .env 접근을 테스트로 재현한 뒤 수정했다.
- 별도 검토에서 통합 출력의 validation 소실을 확인했다. unmatched/invalid/duplicate 원본 보존 테스트를 실패 확인 후 수정했다.
- 문서에 없는 Msg 별칭은 미검증에 남기며, 문서에 있는 조건 메시지가 누락돼도 조건 충족을 가정하지 않는다. 해당 회귀 테스트도 실패 확인 후 통과했다.
- 전체 unittest 21개 통과(2026-11-05). 한국어 오전/오후 시각, 시간대 설정, 수집기 mock 테스트 포함.
- 기존 ETA 함수 본문 동일 확인. 기존 JSON 8개 SHA-256 변화 없음.
