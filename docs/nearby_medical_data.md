# 전국 주변 응급의료기관 검색과 의료데이터 결합

공식 과제명: **실시간 병동 병상 현황 모니터링 앱 개발**

## 오프라인 사용

Python 3.10 이상, 표준 라이브러리만 사용한다.

```powershell
python nearby_medical_data.py --latitude 37.4024648 --longitude 127.1076419 --candidate-limit 20 --final-limit 5 --output nearby_medical_data_result.json
python -m unittest discover -s tests -v
```

기본 입력은 기존 전국 530곳 기본정보와 의료자원·중증질환 샘플 JSON이다. API, `.env`, 카카오모빌리티 호출 없이 실행한다. `--hospitals`에는 원본 병원 배열 또는 앞 단계에서 만든 표준화 JSON 객체를 지정할 수 있다. 표준화 입력의 `raw_hospital_records`를 재사용하므로 의료정보가 없는 병원도 검색에서 제외하지 않는다.

`output/nearby_medical_data_sample.json`은 용인 개발용 좌표(37.24, 127.214), 기준 시각 2026-11-05T03:00:00Z로 생성한 오프라인 예시다. 후보20곳 중 의료자원·중증질환 각3곳이 연결됐다. 값의 최신성을 의미하지 않으며 결과의 미확인 사유를 함께 확인해야 한다.

`--resources`, `--severe`는 로컬 배열 파일이며 수집 시각을 새로 만들지 않는다. 샘플이 없는 지역은 미확인으로 남는다. `--now 2026-11-05T03:00:00Z`와 `--max-age-minutes 60`으로 최신성 검사를 재현할 수 있다. 입력은 읽기만 하며 결과는 새 `.json` 파일만 생성한다. 출력 폴더는 미리 있어야 한다.

## 함수와 처리 순서

```python
from nearby_medical_data import LocalMedicalDataClient, build_nearby_medical_data

provider = LocalMedicalDataClient(hospitals, resource_rows, severe_rows)
result = build_nearby_medical_data(
    hospitals, latitude, longitude,
    client=provider, candidate_limit=20, final_limit=5,
)
```

1. 전체 전국 좌표에서 직선거리를 계산한다. 사용자 행정구역으로 먼저 제한하지 않는다.
2. 기본 반경 20·50·100km를 순서대로 검사해 직선거리 후보 최대 20곳을 선택한다. 20곳이 확보되지 않으면 마지막 반경의 후보만 반환한다.
3. 후보 병원들의 주소에서 서로 다른 시도·시군구를 모은다. 시 경계와 도 경계 양쪽의 후보가 포함되면 양쪽을 모두 조회한다.
4. 각 지역에 대해 의료자원과 중증질환을 독립적으로 조회하고 페이지를 수집한다. 한 종류가 실패해도 다른 종류와 다른 지역은 계속 처리한다.
5. 정확한 `hpid`로 연결해 앞 단계 표준화 모듈을 적용한다. 이름·`phpid`로 대체 연결하지 않는다.
6. 데이터 출처, 최신성, 실패·누락 사유를 붙인다. 실제 수용이나 의료조건별 순위는 계산하지 않는다.

직선거리 후보 수(`candidate_limit`)와 향후 최종 표시 수(`final_limit`)는 별도다. 이번 결과 `candidates`는 최대 candidate_limit개 전체를 반환하며 final_limit로 자르지 않는다. 정렬은 **직선거리** 기준이고 의료적 추천·ETA 순위가 아니다. 원시 거리로 정렬하며 반올림한 값으로 후보를 자르지 않는다.

API의 `pageNo`·`totalCount`가 없거나 요청 페이지/수집 수량과 맞지 않으면 완전한 응답으로 취급하지 않는다. XML item에 동일 필드(대소문자 별칭 포함)가 중복되면 임의 값을 고르지 않고 해당 조회를 실패로 표시한다. 충돌 필드는 `_xml_fields` 배열로 보존하며 잘못된 행 검증 보고서에 남긴다.

## 지역 해석과 경계

`경기도 성남시 분당구 ...`는 STAGE1=`경기도`, STAGE2=`성남시 분당구`로, `서울특별시 강남구 ...`는 `서울특별시`·`강남구`로 해석한다. 지역 필터명은 저장된 주소를 사용하며 실제 API가 현 행정구역 명칭을 받아들이는지는 미검증이다.

제공된 V13의 14·21쪽은 두 조회의 STAGE1·STAGE2를 필수로 명시한다. 따라서 STAGE2를 생략한 시도 전체 조회나 임의 전국 조회에 의존하지 않는다. 세종특별자치시처럼 주소에 시군구가 없거나 주소 형식이 모호하면 요청을 추측하지 않고 후보를 남긴 채 `region_unresolved`로 표시한다.

확인된 API 지역 이름이 있으면 `--region-overrides region_overrides.json` 또는 함수의 `region_overrides`로 지정할 수 있다. 형식은 병원 ID별 `{"stage1": "확인한 시도", "stage2": "확인한 시군구"}` 객체다. 현재 단계에서는 별도 역지오코딩·행정구역 경계지도·실제 GPS 센서 연동을 하지 않는다.

## 결과 구조

최상위에 `schema_version=nearby-medical-1.0`, `position`, `input_count`, `candidate_count`, `candidate_limit`, `final_limit`, `search_radius_km`, `data_mode`, `queries`, `validation`, `candidates`가 있다.

- `queries`: 지역·소스별 success/failed, 안전한 실패 코드, 수집한 행 수
- `validation.search`: 중복 ID·중복 원본, 불량 좌표, 잘못된 ID, 지역 해석 불가 ID
- `validation.medical`: 앞 단계의 병원 ID 일치·불일치·중복·잘못된 행 보고서
- `validation.provider`: 로컬 샘플 중 지역을 연결할 수 없었던 원본
- 각 후보: 기존 표준화 필드, 직선거리, 지역·해석 출처, `medical_resources`, `severe_conditions`

일반 입원실 `hvgc`는 기존 `medical_resources.items.general_inpatient_beds`에 포함돼 있다. `hvs38`은 기존 `baseline_capacity.hvs38`에 있다. 기준 수량을 가용 수량 대신 쓰거나 두 수량을 더하지 않는다.

## 미확인 사유와 유효값

원본과 표준화된 보고값(`value`, `state`)은 유지한다. 이번 검색 결과에는 후속 추천이 사용할 수 있도록 `effective_value`/`effective_state`와 `information_status`, `information_label`, `unknown_reasons`를 추가한다. 오래된 양수라도 유효값은 null이고 오래된 Y도 유효상태는 unknown이다. 실제 0은 원천 시각이 유효하면 0으로 유지한다.

| 사유 예시 | 의미 |
|---|---|
| region_unresolved | 조회할 행정구역을 확인하지 못함 |
| api_transport_error | HTTP·연결·타임아웃 등 전송 실패 |
| api_page_limit / api_incomplete_response | 전체 페이지를 확보하지 못함 |
| record_missing | 해당 병원의 원본 행이 없음 |
| duplicate_hpid | 중복 행을 임의 선택하지 않음 |
| source_stale | 원천 갱신 시각이 유효기간을 넘음 |
| source_time_missing | 원천 갱신 시각 없음 |
| source_time_invalid_format / source_time_future | 원천 시각 오류 |
| collection_stale | 수집된 자료가 설정 유효기간을 넘음 |
| value_absent / value_negative_reported_count 등 | 개별 필드의 누락·음수·형식 오류 |

각 소스의 `verification.label`은 문제가 있으면 `미확인`이다. 문제가 없는 경우의 `원천 시각 확인`도 의료자원이 실제 가용하다는 보장은 아니다. 부분 페이지 수집 중 실패한 경우 이미 받은 행은 원문으로 보존하지만 유효값으로 사용하지 않는다.

중증질환은 V13에 원천 갱신 시각이 없어 최근 수집된 Y라도 `source_time_missing`이다. 이 단계에서는 원천 시각을 수집 시각이나 의료자원 hvidate로 대체하지 않는다. 조건 메시지를 자동 해석하지 않으며 `acceptance_status=not_assessed`, `ranking_status=not_implemented`다.

## 명시적 실제 API 실행 경로

구현된 `MedicalApiClient(service_key)`를 함수에 주입하거나 CLI의 `--live`를 명시하면 지역별 API를 호출하는 경로를 사용할 수 있다. CLI는 프로세스 환경변수 `NMC_API_KEY`만 사용하며 `.env`를 자동으로 읽지 않는다. 키를 명령행 인자나 JSON 결과에 넣지 않는다. **이번 작업에서는 실제 API를 호출하지 않았으며 실제 응답·현 행정구역 필터는 미검증이다.**

기존 수집기는 이제 `--stage1`, `--stage2`, `--output`이 필수다. 처인구 고정 조건을 제거했으며 기존 샘플을 덮어쓰지 않는다. `fetch_emergency_beds(stage1, stage2, client=...)`, `fetch_severe_conditions(stage1, stage2, client=...)`를 import해 사용할 수 있다. 이전의 인자 없는 수집 실행은 새 인터페이스로 변경됐다.

기존 카카오모빌리티 요청·ETA 함수는 수정하지 않았다. 새 검색/결합 단계에서는 카카오 API를 호출하지 않는다. 실제 의료조건별 후보 선정, ETA 최종 순위, 웹사이트 연동은 다음 단계다.

## P1 보완 후 실제 조회 주의점

실중증 요청은 V13의 필수 SM_TYPE을 명시해야 한다. `--live --sm-type 1` 또는 `MedicalApiClient(..., severe_sm_type=1)`처럼 선택하며, 생략하면 전송 전에 중증 조회 실패로 남긴다. 필터 미반환은 N이 아니다. 조회 범위·시각·신규 전국 스냅샷의 자세한 규칙은 [P1 보완 문서](p1_safety_fixes.md)를 따른다. 추천 기능은 이후 단계의 `hospital_recommendation.py`에 구현되어 있다.
