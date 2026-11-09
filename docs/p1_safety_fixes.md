# 실제 API 연동 전 P1 보완

공식 과제명: 실시간 병동 병상 현황 모니터링 앱 개발

## 시각과 최종 추천

`build_nearby_medical_data`, `recommend_from_nearby_data`, `recommend_nearby`는 선택 인자 `clock`을 받는다. `now`를 명시하면 기존처럼 평가 시각을 고정한다. `now`가 없으면 기본 UTC 시계 또는 주입한 clock을 경계마다 다시 읽는다. clock은 시간대가 있는 datetime을 반환해야 한다.

결과의 `timing`에는 요청 시작 `request_started_at_utc`, 의료 조회 완료 `medical_collection_completed_at_utc`, 최종 평가 `final_evaluated_at_utc`, `evaluation_mode`가 들어간다. 추천 결과에는 `recommendation_started_at_utc`도 있다. 준비된 nearby 결과를 직접 전달하고 그 결과에 수집 완료 시각이 없다면 이를 새로 만들어 넣지 않는다. `medical_queries`의 시작·완료 시각은 조회 처리 시각이다. 원천 `hvidate`와 원본 `_fetched_at_utc`는 별도 보존하며 로컬 파일을 읽은 시각을 실제 API 수집 시각으로 대체하지 않는다.

의료 조회가 끝난 시각으로 정규화하고, 추천은 ETA 요청이 끝난 후 모든 고유 후보를 다시 분류한다. 그동안 만료된 양수·Y는 미확인이 되어 추천에서 제외된다. 나머지 유효한 ETA로 초→도로거리→ID 정렬과 최대 5곳 제한을 유지한다. 시간이 지나 유효해진 원천 시각의 후보가 있으면 그 후보에도 ETA를 조회한다. 동일 병원은 한 번만 조회하므로 실패를 반복하거나 무한 재조회하지 않는다.

`counts.eta_attempted`는 실제 요청 시도 수, `data_conditions_confirmed`는 최종 시각의 조건 확인 수이다. 조회 중 만료되면 둘은 다를 수 있다.

## 중복 후보

준비된 추천 입력도 ID별로 다시 검사한다. 같은 ID의 후보가 여럿이면 내용이 같아도 전체를 격리하고 ETA를 요청하지 않는다. `validation.recommendation_candidates`에 `duplicate_ids`, `duplicate_records`, `invalid_records`를 보존한다. 다른 고유 후보의 추천은 계속한다. `counts.evaluated`는 평가한 고유 후보 수이며 `quarantined_candidates`는 격리한 입력 행 수다.

## 안전한 import와 전국 스냅샷

`test_kakao.py`, `real_hospital_routes.py`는 실행 코드를 main과 실행 가드로 옮겼다. import 시 환경파일·키·데이터를 읽거나 네트워크·파일 저장을 하지 않는다. 선택 의존성도 실제 실행 경로에서 로딩한다. 기존 실험용 요청·ETA 계산 기능은 유지한다. real_hospital_routes의 결과 저장도 기존 파일을 덮어쓰지 않는다.

`fetch_hospitals.py`는 `MedicalApiClient.fetch_hospitals()`의 페이지·총수 검증을 재사용한다. 빈 중간 페이지, 총수 불일치, 중복 ID, 잘못된 ID, 불완전 수집, 0건은 정상 스냅샷으로 저장하지 않는다. `save_snapshot(rows, total_count, output_path=None)`가 저장 직전에도 검증한다. 기본 신규 경로는 `output/hospital_api_nationwide_<UTC시각>_<임의문자>.json`이며 폴더는 먼저 있어야 한다. `--output`으로도 새 파일만 지정할 수 있다. 독점 생성 모드 x를 사용하고 기존 전국 JSON은 보호한다.

전국 수집기의 import에는 선택 외부 의존성이 필요 없다. 명시적 CLI 실행 시에만 프로세스 환경변수 NMC_API_KEY를 사용하며 `.env`는 자동으로 읽지 않는다. 서비스 키를 명령행에 전달하지 않는다.

## V13 중증질환 요청 계약

로컬 V13 21쪽은 STAGE1·STAGE2·SM_TYPE을 필수로 명시하고 SM_TYPE을 선택 항목이 Y인 병원 검색으로 설명한다. 23쪽 요청 예제에는 `SM_TYPE=1`이 있다. SM_TYPE을 생략한 지역 전체 조회는 문서로 확인되지 않았다.

따라서 실의료 `MedicalApiClient`는 `severe_sm_type` 또는 `fetch_severe(region, sm_type=...)`를 명시해야 중증질환 전송을 시도한다. 없으면 네트워크 호출 전에 `sm_type_required`로 실패한다. 로컬 스냅샷 제공자는 기존처럼 읽는다.

중증 수집 CLI에는 `--sm-type`이 필수다. nearby CLI의 `--live --sm-type`으로도 지정할 수 있다. `--live`에 SM_TYPE이 없으면 의료자원 조회는 독립적으로 진행하고 중증 조회는 실패·미확인으로 남긴다. wrapper에도 선택 인자 `sm_type`을 제공한다.

프로젝트는 번호 입력을 1..28로 제한한다. 이는 응답의 28개 항목에 맞춘 입력 검증이며, 예제 1 이외의 모든 번호를 서버가 동일하게 해석한다는 통합 검증은 아니다. 번호별 실제 동작, 필터 생략 지원 여부, 복수 시술 조회 전략은 아직 미검증이다. 시술명을 임의의 자원이나 요청 필터로 자동 변환하지 않는다.

실중증 원본에는 `_query_sm_type`, `_query_scope=procedure_filtered`를 보존하고 조회 결과에도 범위를 기록한다. 필터에 포함되지 않은 병원은 `filtered_query_not_returned` 및 `record_missing`으로 미확인이다. N으로 만들지 않는다. 실제 중증질환의 원천 갱신 시각은 여전히 미확인이며 수집 시각으로 대신하지 않는다.

## 검증 범위

`tests/test_p1_safety.py`는 가상 데이터·모의 HTTP와 가변 시계만 사용한다. 기존 API 계약 테스트 중 중증 요청은 명시적 SM_TYPE을 전달하도록 수정했다. 실제 의료·카카오 API, 인증 설정, 현 행정구역 이름·서버 필터 의미·시간대 계약은 검증하지 않았다. 기존 JSON 보존은 작업 전후 SHA256으로 확인한다.
