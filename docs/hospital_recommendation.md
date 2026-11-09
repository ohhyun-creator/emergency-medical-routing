# 의료조건 확인과 자동차 ETA 추천 엔진

공식 과제명: **실시간 병동 병상 현황 모니터링 앱 개발**

## 오프라인 실행

Python 3.10 이상, 표준 라이브러리만 사용한다. 다음 명령은 가상 데이터와 모의 Kakao 응답으로 9개 시나리오를 실행한다. 실제 의료 API·Kakao API·`.env`·인증키를 사용하지 않는다.

```powershell
python simulation_recommendations.py --output output/recommendation_simulation.json
python -m unittest discover -s tests -v
```

출력 폴더는 먼저 존재해야 한다. 기존 출력 파일은 덮어쓰지 않는다. 예시 파일을 이미 생성한 경우 다른 출력 이름을 지정한다.

## 입력과 함수

```python
from hospital_recommendation import PatientRequirements, recommend_nearby

patient = PatientRequirements.from_dict({
    "latitude": 37.4,
    "longitude": 127.1,
    "needs_icu": True,
    "needs_general_inpatient": True,
    "needs_surgery_resources": False,
    "selected_procedures": []
})

result = recommend_nearby(
    patient, hospitals,
    medical_client=medical_provider,
    eta_client=eta_provider,
    candidate_limit=20,
    recommendation_limit=5,
)
```

위도·경도만 필수다. 선택하지 않은 ICU·수술 관련 자원·일반 입원실은 검사하지 않는다. 중증질환 선택은 V13의 `MKioskTy1`–`MKioskTy28` 코드 배열이며 중복은 제거한다. 알 수 없는 코드나 입력 필드, 문자열 `"false"`, 불리언 좌표는 거부한다.

`needs_emergency_bed` 기본값은 true다. 이는 이 서비스가 기본으로 검사하는 자원에 대한 제품 정책이며 질환에서 추론한 의료적 조건이 아니다. 명시적으로 false로 설정할 수 있다. 모든 자원 검사와 시술 선택이 비어 있으면 정보 미확인으로 분류하며 자동 추천하지 않는다.

`recommend_nearby`는 기존 전국 검색·지역별 결합·표준화를 호출한다. 이미 결합한 결과는 `recommend_from_nearby_data(nearby, patient, eta_client=...)`에 전달할 수 있다. 준비된 결과의 위치는 환자 입력과 같아야 하며 평가 시각에 원천 시각을 다시 검사한다. 수량·시술·조건 메시지는 캐시된 정제 항목을 그대로 믿지 않고 `raw_records`에서 다시 표준화한다.

## 조건 판정

| 선택 입력 | 확인하는 원본 필드 | 확인 범위 |
|---|---|---|
| needs_emergency_bed | hvec | 응급실 일반병상 보고 수량 |
| needs_icu | hvicc | 일반 ICU 보고 수량 |
| needs_surgery_resources | hvoc | 수술실 보고 수량만 확인 |
| needs_general_inpatient | hvgc | 일반 입원실 보고 수량 |
| selected_procedures | MKioskTy1–28 | 선택한 공식 진료·시술 보고값 |

수량이 신뢰 조건을 만족하는 양수이면 해당 **수량 조건**이 확인된다. 실제 0이면 그 조건은 미충족이다. 누락·음수·형식 오류·중복·원천 시각 미상·유효기간 초과·API 조회 실패는 미확인이다. `hvs38`은 기준 수량으로 출력에 보존하지만 `hvgc`를 대신하거나 채우지 않는다. 응급실 병상도 일반 입원실을 대신하지 않는다. 일반 ICU와 다른 세부 ICU 수량을 임의로 합하지 않는다.

수술실 수량 확인은 특정 수술의 시행 가능 여부를 뜻하지 않는다. 인력·장비·수술 종류에 대한 관계를 추론하지 않으며 `surgery_availability=not_assessed`다. 선택한 시술에서 ICU·수술실 등의 추가 요구를 임의로 생성하지 않는다.

선택한 중증질환 보고값은 Y=가능 정보, N/불가/불가능=불가 정보, 정보미제공/누락=미확인이다. 원천 시각이 유효하지 않으면 오래된 N도 현재의 불가로 확정하지 않는다. Y에 조건 메시지가 있거나 문서상 가능연령 등 상세 조건이 필요한 항목이면 사람이 확인할 정보로 남긴다. 연령·체중·임상적 적합성을 자동 해석하지 않는다.

전체 분류는 다음 세 상태다.

| classification | classification_label | 규칙 |
|---|---|---|
| data_conditions_confirmed | 데이터상 조건 확인 | 모든 선택 조건이 데이터상 확인됨 |
| conditions_not_met | 조건 미충족 | 확인된 미충족 조건이 하나 이상 있음 |
| information_unknown | 정보 미확인 | 확인된 미충족은 없지만 미확인 조건이 있음 |

미충족과 미확인이 함께 있으면 미충족 목록에 두되 미확인 검사 결과도 `checks`와 `reasons`에 남긴다. 모든 상태는 실제 환자 수용을 확정하지 않으며 `acceptance_status=not_assessed`다.

## 최신성·실제 데이터·가상 데이터

기존 `FreshnessPolicy`를 사용한다. 기본 유효기간 60분과 시간대 없는 hvidate의 UTC+09:00 해석은 앞 단계의 프로젝트 설정이다. 분류할 때 원본 시각을 다시 계산하므로 과거에 생성한 보고서를 나중에 읽어도 이전의 fresh 표시를 그대로 신뢰하지 않는다. 재검사한 시각·유효값·미확인 사유를 결과에 반영한다. 원문은 변경하지 않는다.

실제 V13 중증질환 API에는 원천 갱신 시각이 확인되지 않았다. 실제 데이터를 사용하면 선택 시술이 Y여도 `source_time_missing`으로 미확인에 남는다. 최근 API 수집 시각이나 의료자원 hvidate를 대신 쓰지 않는다. 따라서 실제 시술 조건까지 확인된 추천을 제공하려면 검증 가능한 원천 갱신 근거를 먼저 확보해야 한다.

가상 중증질환 분기 검증에는 별도 `_simulated_source_updated_at`을 사용한다. 오직 `simulation=True`, `data_mode=synthetic`, `SIM_` 병원 ID의 조합에서만 이를 해석한다. 직접 `classify_hospital`을 호출하는 경우에도 simulation과 data_mode를 모두 명시해야 한다. 실제 데이터 경로에서는 해당 필드를 무시한다. 시뮬레이션은 데이터상 판정 규칙을 검증하며 실제 병원 능력을 증명하지 않는다.

## ETA와 추천 개수

직선거리 후보 기본 20곳과 최종 추천 상한 5곳을 분리한다. 주변 후보는 기존 20·50·100km 확장 정책으로 검색한다. 이 후보 범위 안에서만 평가하며 전국 모든 병원의 최단 ETA를 보장하지 않는다.

`data_conditions_confirmed` 후보에만 ETA를 조회한다. 첫 5곳에서 멈추지 않고 해당 후보 전체의 ETA를 비교한다. 경로 실패는 `eta_failures`에 두고 다음 후보를 계속 확인한다. 조건 미충족·정보 미확인 병원에 ETA 조회를 시도하지 않는다.

정렬은 원래 초 단위 ETA → 도로거리(m) → 병원 ID 순이다. 분·km 반올림은 표시용이며 순위를 결정하지 않는다. 유효한 ETA가 있는 후보가 5곳보다 적으면 해당 개수만 반환한다. 정보 미확인 병원으로 추천 수를 채우지 않는다.

`kakao_eta.py`는 기존 nearby_hospitals.py의 경도,위도 순서, priority=RECOMMEND, summary=true, 15초 timeout, 단위 변환을 공통화한 모듈이다. 기존 ETA 함수도 이 파라미터/파서를 재사용하며 기존 반환 형태(distance_km, duration_min)를 유지한다. 새 엔진의 KakaoEtaClient는 transport를 반드시 주입해야 하며 자체적으로 인증정보나 실제 네트워크 연결을 만들지 않는다.

## 웹·안드로이드 공통 결과 JSON

```json
{
  "schema_version": "recommendations-1.0",
  "generated_at_utc": "2026-11-05T03:00:00+00:00",
  "patient": {
    "latitude": 37.4,
    "longitude": 127.1,
    "needs_emergency_bed": true,
    "needs_icu": true,
    "needs_surgery_resources": false,
    "needs_general_inpatient": true,
    "selected_procedures": []
  },
  "data_context": {
    "is_simulation": true,
    "medical_mode": "synthetic",
    "eta_mode": "mock_kakao_response"
  },
  "acceptance_status": "not_assessed",
  "ranking_type": "confirmed_data_then_car_eta",
  "candidate_limit": 20,
  "recommendation_limit": 5,
  "recommendations": [],
  "unmet_conditions": [],
  "unknown_information": [],
  "eta_failures": [],
  "qualified_not_selected": [],
  "search": {},
  "counts": {},
  "medical_queries": [],
  "validation": {}
}
```

각 병원 객체에는 병원 ID·이름·주소·좌표, 분류 코드/한글명, `checks`, `reasons`(코드·한글 상세), `recommendation_reasons`, `medical_resources`, `severe_conditions`, 재검사된 `timestamps`와 원본이 들어 있다. 추천 객체는 추가로 `rank`와 `eta.duration_seconds`, `duration_min`, `distance_m`, `distance_km`, `fetched_at_utc`를 갖는다.

`unmet_conditions`는 조건 미충족, `unknown_information`은 의료정보 미확인이다. 의료조건이 확인됐지만 경로가 없으면 `eta_failures`, 유효한 ETA가 있어도 상위 5곳 밖이면 `qualified_not_selected`에 들어간다. 중복 ID나 잘못된 좌표로 검색 단계에서 격리된 원본은 `validation`에 있다.

## 기본 가상 환자 예시

위치 37.4, 127.1, 응급실·ICU·일반 입원실 필요, 수술실 자원 미선택, 중증질환 미선택이다. 기준 시각은 2026-11-05 12:00 KST다. 모든 병원명·자원 수량·도로거리·ETA는 가상이다.

| 순위 | 가상 병원 | ETA | 가상 도로거리 |
|---|---|---|---|
| 1 | 제타병원 | 6분 | 4.5km |
| 2 | 베타병원 | 7분 | 2.5km |
| 3 | 엡실론병원 | 9분 | 4.0km |
| 4 | 알파병원 | 10분 | 2.0km |
| 5 | 감마병원 | 12분 | 3.0km |

응급실0·ICU0·입원실0 병원은 조건 미충족이다. ICU누락·입원실누락·ICU음수·갱신지연·갱신시각없음 병원은 정보 미확인이다. 경로실패 병원은 ETA 실패, 델타병원은 상위 5곳 밖이다. 교통 지연 시나리오에서는 제타병원의 ETA가 30분으로 바뀌어 베타병원이 1위가 된다.

## 실제 API 연동 전 남은 작업

- backend에서 관리하는 인증과 HTTP transport를 새 KakaoEtaClient에 연결하고 실제 응답·교통 변화·실패를 검증한다.
- 지역별 의료 API 실제 응답, 행정구역 필터 보정과 페이지 처리의 운영 동작을 검증한다.
- 실제 중증질환 원천 갱신 시각·조건 메시지의 확인 근거를 확보한다. 근거가 없으면 계속 미확인으로 유지한다.
- 운영 호출량·캐시 유효기간·제한 응답 처리 정책을 정한다. 가상 수량과 실제 데이터를 분리한다.

웹사이트·안드로이드 UI와 배포는 이번 범위에 포함하지 않는다.

## P1 보완 후 추가 계약

운영 시각의 최종 재평가, `timing`, 준비된 후보의 중복 격리와 실제 ETA 시도 수는 [P1 보완 문서](p1_safety_fixes.md)를 따른다. 고정 `now`의 기존 재현 방식은 유지한다. 실중증 조회에는 명시적 SM_TYPE이 필요하고 필터 미반환은 미확인이다.
