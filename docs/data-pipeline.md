# 데이터 수집·정제·SQL 저장

## 데이터 파이프라인

아래는 독립 Docker 서버의 처리 흐름이다. 실데이터 모드는 국립중앙의료원 API를 사용하고, 시연 모드는 합성 데이터를 사용한다.

```mermaid
flowchart TD
    REQUEST["병원·약국·AED 조회 요청"] --> PRIVATE{"좌표 또는 자유검색어가 있는가?"}
    PRIVATE -->|있음| TRANSIENT["조회와 정제 후 응답 · SQL 기록 생략"]
    PRIVATE -->|없음| HIT{"같은 조건의 유효한 조회 결과가 있는가?"}
    HIT -->|있음| READ["PostgreSQL에서 이전 수집 결과를 읽어 응답"]
    HIT -->|없음| LOAD["공공데이터 수집 및 정제"]
    LOAD --> WRITE["PostgreSQL에 수집 결과 기록"]
    WRITE --> RESPONSE["조회 결과 응답 · 완전한 성공 결과만 재사용"]
```

## 실행 흐름
1. 좌표(lat/lon) 또는 자유검색어(keyword)가 있는 요청은 결과의 거리값·응답에 위치/입력이 드러날 수 있으므로 DB/원본 기록 없이 일시 처리한다. 나머지 지역·진료과·시설 종류 요청을 받는다. 요청 경로와 정렬한 매개변수는 SHA-256 조회 키로 바꾼다.
2. 같은 데이터 모드의 유효한 `query_snapshots`를 `collection_runs`와 JOIN하여 읽는다.
3. 캐시가 없으면 기존 공공데이터 API 핸들러로 조회한다. 동일 프로세스의 같은 요청은 진행 중 작업을 공유한다.
4. XML 응답을 정제하고, 결과/원본 기록/기관 기본정보/조회 스냅샷을 단일 트랜잭션으로 저장한다.
5. 실패하면 이전 성공 결과를 최신값으로 대체하지 않고 오류를 반환한다. 부분 결과는 부분 표시를 유지하고 유효 캐시로 재사용하지 않는다.

기본 TTL: 응급실 30초, 상세 60초, 병·의원/약국/AED 300초. 기존 API 핸들러에도 제한된 메모리 캐시가 있어 SQL 저장 시각이 원천 의료정보 갱신 시각과 다를 수 있다. `checked`, `updated`, `storage.collectedAt`을 구분한다. TTL은 의료적 유효기간을 뜻하지 않는다.

## 테이블

| 테이블 | 키/주요 항목 | 의미 |
|---|---|---|
| institutions | mode, kind, external_id 복합 PK; 이름·주소·전화·좌표·metadata | 수집한 기관 마스터. 병원 ID가 응급실/일반 조회에 공통이면 한 기관으로 병합 |
| collection_runs | id, collected_at, mode, kind, query_key, status, result JSONB, raw_responses JSONB | 시각별 정제 결과(병상 보고값 포함), 수집 성공/실패, 제한된 원본 응답 |
| query_snapshots | mode, query_key PK; run_id FK; expires_at | 현재 재사용 가능한 조회 결과의 포인터 |

기관 마스터는 최신 관측의 비어 있지 않은 기본정보로 보완하지만, 과거 주소·전화가 현재도 맞는지 보장하지 않는다. 화면 목록은 해당 수집 결과를 사용하므로 마스터의 오래된 메타데이터를 새 수집값처럼 표시하지 않는다. 진료과/시간 상세도 조회될 때 결과 이력으로 보존된다. 전국 모든 기관의 모든 필드를 미리 수집하는 배치 시스템은 아니다.

## 정제 규칙과 보존
- 공공데이터 식별자로 병합. 이름만 같은 기관을 같은 병원으로 합치지 않는다.
- 빈 문자열, null/none/- 등의 값은 미확인으로 처리. 가용 병상 미확인을 0으로 바꾸지 않는다.
- 국내 유효 좌표만 위치 정보로 사용하고 잘못된 좌표는 NULL.
- 병원 대표/응급 전화 의미를 구분. 전화번호를 추측 생성하지 않는다.
- 시간은 제공 필드의 형식을 확인한다. 시간 누락은 휴무 또는 24시간 운영으로 해석하지 않는다.
- 공개 정보의 수집 원본과 정제 결과를 분리한다. 기존 소스 데이터 파일은 이 작업에서 삭제하지 않는다.

원본은 **성공적으로 HTTP 응답을 받은 공공 API**에 대해서만, 요청당 최대 20개/총 약 1MiB/개별 256KiB의 범위로 보존한다. 초과 응답은 `truncated` 또는 `omitted`로 표시한다. 모든 원본을 무제한 보존하는 아카이브가 아니며 네트워크 실패에는 응답 원본이 없다. API 내부 메모리 캐시가 사용되면 새 원본 응답도 없다.

API 키는 원본 기록에서 마스킹하고 URL query·Authorization·요청 본문은 저장하지 않는다. 좌표/자유검색어 요청은 해시·결과·원본을 포함해 SQL에 저장하지 않는다. 경로 요청·대화·환자정보도 수집 테이블에 저장하지 않는다. 해시는 익명화의 완전한 보장을 뜻하지 않는다.

새 수집 이력은 `RETENTION_DAYS`(기본 7일) 이후 시작 시/매시간 정리한다. 만료 이력과 연결된 스냅샷도 제거되며 기관 마스터는 유지한다. 보존이 필요한 시연/분석 결과는 삭제 전 백업한다.

## SQL로 확인
```sh
docker compose exec db psql -U goldentime -d goldentime -c "SELECT mode,kind,count(*) FROM institutions GROUP BY mode,kind;"
docker compose exec db psql -U goldentime -d goldentime -c "SELECT id,kind,status,collected_at,jsonb_array_length(raw_responses) AS raw_count FROM collection_runs ORDER BY id DESC LIMIT 10;"
docker compose exec db psql -U goldentime -d goldentime -c "SELECT mode,expires_at FROM query_snapshots ORDER BY expires_at DESC LIMIT 10;"
```
