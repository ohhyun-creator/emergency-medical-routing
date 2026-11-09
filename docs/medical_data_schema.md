# 의료데이터 표준화 v1

공식 과제명: **실시간 병동 병상 현황 모니터링 앱 개발**

## 로컬 실행

Python 3.10 이상, 표준 라이브러리만 필요하다. 다음 실행은 의료 API와 `.env`를 사용하지 않는다.

```powershell
python standardize_medical_data.py --output normalized_medical_data.json --max-age-minutes 60
python -m unittest discover -s tests -v
```

입력 기본값은 `hospital_api_nationwide.json`, `emergency_beds_sample.json`, `severe_conditions_sample.json`이다. `--hospitals`, `--resources`, `--severe`로 다른 로컬 JSON 배열을 지정할 수 있다. 출력 폴더는 먼저 존재해야 하며 출력은 새 `.json` 파일만 허용한다. 이미 존재하는 출력은 실패 코드 1로 거부한다. 입력 파일은 읽기만 한다.

`--now 2026-11-05T03:00:00Z`로 재현 가능한 검사 시각을 지정할 수 있다. `--max-future-skew-seconds`의 기본값은 300초다. 이 허용치보다 미래인 시각은 `future`, 최신성은 `unknown`이다.

기존 수집 스크립트와 `integrate_hospitals.py`의 main은 여전히 API를 사용하는 실행 경로다. 오프라인 검사에는 위 CLI를 사용한다. 기존 통합의 ETA 요청·단위 변환·정렬은 유지되며, 병원별 `medical_data`에 새 구조를 추가했다. 통합 모듈을 import하는 것만으로는 `.env`를 읽지 않는다. 중복 ID는 기존 flat 필드에도 값을 전달하지 않는다.

## 공식 근거와 한계

저장소의 `NIA-IFT-OpenAPI활용가이드-01.국립중앙의료원-응급의료정보조회서비스_V13.pdf`를 사용했다.

| PDF 쪽 | 적용 내용 |
|---|---|
| 15 | hvec=응급실 일반병상, hvicc=일반 중환자실, hvoc=수술실, hv9=외상 중환자실, hvidate=입력일시 |
| 16 | hv38=외상전용 입원실, hv39=외상전용 수술실, hv60=외상소생실, hv61=외상환자진료구역 등 |
| 16–17 | HVS*_기준 수량: 가용 수량과 다른 `baseline_capacity`에 보관 |
| 21–22 | 중증질환/진료/시술 28항목과 Y/N 정의 |
| 22–23 | 가능연령 등 조건 메시지, 불가능·정보미제공 응답 예시 |

`definition_status=verified_v13`은 해당 필드 이름·의미를 이 문서에서 확인했다는 뜻이다. 현재 값의 정확도, 최신성, 인력·장비 충족, 실제 수용 가능 여부가 검증됐다는 뜻이 아니다. 알려지지 않은 코드와 아직 정제하지 않는 장비 플래그는 `unverified_fields`에 원문으로 남는다. 예를 들어 `N1`의 의미는 추측하지 않는다.

## 최상위 구조

```json
{
  "schema_version": "1.0",
  "generated_at_utc": "2026-11-05T03:00:00+00:00",
  "definition_guide": "V13 PDF 파일명",
  "policy": {
    "max_age_seconds": 3600,
    "max_future_skew_seconds": 300,
    "source_timezone_assumption": "UTC+09:00"
  },
  "acceptance_status": "not_assessed",
  "hospitals": [],
  "validation": {"hospitals": {}, "resources": {}, "severe": {}}
}
```

각 병원은 `hospital_id`, `identity_status`, 이름·연락처·좌표, `coordinate_status`, `raw_hospital_records`, `medical_resources`, `severe_conditions`, `acceptance_status`를 갖는다. 좌표가 없어도 표준화 결과에서 병원을 제거하지 않는다. 기존 경로 계산 어댑터는 유효한 좌표를 가진 고유 ID만 사용한다.

## 수량

`medical_resources.items`는 `emergency_beds`, `icu_beds`, `operating_rooms`, `trauma_icu_beds`, `trauma_inpatient_beds`, `trauma_operating_rooms` 등의 고정 키를 갖는다. 일반 ICU와 세부 ICU 수량을 합산하지 않는다.

각 항목은 `source_field`, `label`, `definition_status`, `definition_source`(PDF 쪽), `present`, `raw`, `raw_fields`, `value`, `status`, `reason`을 포함한다.

| status | value | 의미 |
|---|---|---|
| valid | 양의 정수 | 정수 형식의 보고값 |
| zero | 0 | 실제 보고된 0 |
| missing | null | absent / null / blank를 reason과 present로 구분 |
| negative | null | 음수 보고값, 원문 보존 |
| invalid_format | null | 소수·불리언·문자 등 정수 형식이 아님 |
| unknown | null | duplicate_hpid 또는 field_conflict로 선택 불가 |

원본의 공백·타입은 바꾸지 않는다. 숫자 문자열은 ASCII 정수만 변환하고 소수 절삭은 하지 않는다. 기준 수량은 가용 수량의 누락값을 채우는 데 사용하지 않는다.

## 중증질환

`severe_conditions.items`는 `MKioskTy1`부터 `MKioskTy28`까지 각 항목을 별도로 보관하며 V13의 항목명을 `label`로 제공한다. 예를 들어 `MKioskTy1`은 `[재관류중재술] 심근경색`, `MKioskTy28`은 `응급실(Emergency gate keeper)`다.

| 원본 | state | reason |
|---|---|---|
| Y | available_reported | reported_possible |
| N, 불가능, 불가 | unavailable_reported | reported_impossible |
| 정보미제공 | unknown | not_provided |
| 누락/null/공백 | unknown | missing |
| 그 외(N1 등) | unknown | unrecognized_value |

Y/N과 `정보미제공`은 원문 공백을 제거한 정확한 문자열로 해석한다. 소문자 값 `y`를 임의로 Y로 바꾸지 않는다. 필드 이름은 문서와 실제 응답의 대소문자 차이를 허용하지만 동일 코드의 별칭이 한 레코드에 여럿이면 `field_conflict`로 표시하고 모두 `raw_fields`에 보존한다.

`MKioskTy*Msg`는 `message_raw`, `message_raw_fields`로 보존한다. V13에 명시된 10·12·14·15·27번 메시지는 누락됐더라도 `requires_manual_review=true`이며, 상세 조건을 알 수 없으면 `condition_details_status=unknown`이다. 메시지 상태는 missing/null/blank/present/conflict/invalid_format으로 구분한다. 문서에 없는 메시지 필드는 `message_definition_status=unverified`와 `unverified_fields`에도 남는다. 연령·체중 등을 자동 해석하지 않으며 수용 확정이나 환자별 적합성 판정은 수행하지 않는다.

## 시각과 최신성

각 의료정보 블록의 `timestamps`는 다음을 분리한다.

- `source_updated_at`: 의료자원의 원천 `hvidate`(V13의 입력일시)를 UTC로 변환한 시각
- `fetched_at`: `_fetched_at_utc`에 기록된 API 수집 시각
- 각 시각의 원문(`*_raw`), 파싱 상태(`*_time_status`), 경과 초(`*_age_seconds`), 최신성(`*_freshness`)

중증질환 명세에는 갱신 시각이 확인되지 않아 항상 `source_updated_field=null`이다. 수집 시각 또는 다른 API의 hvidate를 대신 사용하지 않는다. 기존 의료자원 JSON에 없는 수집 시각은 파일 수정 시각이나 현재 시각으로 만들지 않는다.

`fresh`는 경과 시간이 설정 기준 이하라는 뜻이며 기준을 넘으면 `stale`이다. 원천 시각이 없거나 잘못됐으면 `unknown`이다. 기준 60분과 미래 허용치 5분은 프로젝트 설정값이며 공식 보장이나 의료적 기준이 아니다.

시간대 없는 14자리 hvidate와 문서의 한국어 오전/오후 예시는 기본 UTC+09:00으로 해석한다. **이는 프로젝트의 명시적 가정으로 V13에 시간대 보장은 확인되지 않았다.** `--source-offset-hours`로 변경할 수 있다. ISO 시각에는 시간대가 필수다. 날짜만 있는 값은 거부한다.

## 식별번호와 충돌

공백 없는 문자열 `hpid`만 정확히 일치시킨다. 이름·`phpid`로 대체 결합하지 않는다. 빈 ID, 숫자 ID, 앞뒤 공백 ID와 비객체 행은 `invalid_records`에 원본과 위치를 보관한다.

같은 소스 안에서 중복 ID가 있으면 내용이 같아도 선택하지 않는다. `record_status=duplicate`, 값은 unknown/null이며 모든 원문은 `raw_records`에 보존한다. 기본정보 ID 중복은 `identity_status=duplicate`이고 이름·좌표를 선택하지 않는다. 이후 추천에서는 ID 충돌을 먼저 해결해야 한다.

`validation.resources`와 `validation.severe`는 `matched_ids`, `missing_ids`, `unmatched_ids`, `unmatched_records`, `duplicate_ids`, `duplicate_records`, `invalid_records`를 제공한다. 기본정보의 중복 원본도 `validation.hospitals.duplicate_records`에 보존한다. 기존 통합 출력에도 `validation`을 추가해 경로 계산에서 제외된 행의 검증 근거를 유지한다. matched는 ID 교집합을 뜻하며 중복 해소·값 검증·실제 수용 가능을 뜻하지 않는다.

## 이번 검증의 범위

로컬 JSON과 합성 입력, mock HTTP 응답으로 검증한다. 실제 의료 API, 실제 ETA 최신값, 의료적 판단, GPS, 화면과 배포는 검증 범위에 포함하지 않는다.
