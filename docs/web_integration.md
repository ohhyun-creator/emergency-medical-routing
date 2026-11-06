# GoldenTime119 React + FastAPI 로컬 통합
공식 과제명: 실시간 병동 병상 현황 모니터링 앱 개발

## 범위
모의 데이터 전용입니다. 실제 의료/카카오 전송 기능, .env 로딩, 키 입력 기능은 웹 서버에 연결하지 않았습니다.
기존 Python 엔진/실제 API 실행기/Streamlit/병원 JSON은 변경하지 않았습니다.
서버는 기존 nationwide_recommendation.recommend_for_location과 build_nearby_medical_data를 호출합니다.

## 실행
작업 폴더: C:\Users\82102\Desktop\goldentime119_react
VS Code PowerShell 터미널 두 개를 열고 각각 실행합니다.
```powershell
cd C:\Users\82102\Desktop\goldentime119_react
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-backend.ps1
```
```powershell
cd C:\Users\82102\Desktop\goldentime119_react
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-frontend.ps1
```
화면 http://127.0.0.1:5173 / 상태 http://127.0.0.1:8000/health / API 명세 http://127.0.0.1:8000/docs
종료는 각 터미널 Ctrl+C. 이미 실행 중이면 같은 포트를 중복 실행하지 않습니다.
스크립트는 PATH의 Node를 우선하고 이 PC의 기존 Codex Node 런타임을 대안으로 사용합니다.
새 환경에는 .venv 및 frontend/node_modules가 따로 있습니다.
Python 전체 버전은 requirements-web-lock.txt, React 의존성은 frontend/pnpm-lock.yaml에 기록합니다.
재설치는 별도 승인 후 Python pip install -r requirements-web-lock.txt, pnpm install --frozen-lockfile을 사용합니다.
기존 PC 런타임의 pnpm을 사용했으며 pnpm 자체를 새로 설치하지 않았습니다. 패키지 관리자 다운로드 캐시는 시스템 기본 위치를 사용합니다.

## 사용
- 기본 위치를 선택하고 추천 검색. 이후 지역/조건/교통 지연을 바꾸면 결과가 갱신됩니다.
- 현재 위치 버튼을 클릭할 때만 브라우저 권한을 요청합니다. 거부/수신 실패/정확도 500m 초과/위치 120초 초과는 대체 지역을 안내합니다.
- 가상 병원은 분당/서울/춘천/부산 네 군집입니다. 실제 GPS 주변에 가상 후보가 없으면 결과가 비어 있을 수 있습니다.
- 모든 관측/ETA는 고정 모의 시각 2026-11-05 03:00 UTC 기준입니다. API 응답 시각은 response_at_utc로 따로 기록합니다.
- 중증질환은 28개 보고값을 갖지만 원천 시각이 없어 Y여도 미확인입니다.
- 응급실, ICU, 일반 입원실, 수술실을 분리합니다. hvs38은 기준 수량이며 hvgc와 대체하지 않습니다.
- 숫자 0은 0, 누락/음수/오래된 값은 미확인. 병원 상세에 원본 보고값도 별도로 보여줍니다.
- Leaflet 지도 배경은 로컬 SVG 모식도입니다. 실제 도로/타일/경로가 아닙니다. 외부 지도 서버를 호출하지 않습니다.
- 모의 ETA는 고정 시나리오이며 입력 위치로 계산한 실제 도로 ETA가 아닙니다.
- 늦은 응답은 요청 세대 번호로 무시하고 이전 HTTP 요청을 취소합니다.

## API 계약
GET /health: 로컬 상태, simulation, 실제 요청 0.
GET /v1/medical-fields: 공식 항목과 개발 위치 목록.
POST /v1/recommendations: 위치/의료조건, recommendations-1.0 그대로 반환 + simulation 출처와 응답 시각.
POST /v1/medical-status: 위치/의료조건, medical-status-1.0. 후보 최대 20, ETA 호출 없음.
입력: latitude, longitude, needs_emergency_bed(기본 true), needs_icu, needs_general_inpatient,
needs_surgery_resources, selected_procedures, traffic_delay(가상), location_context(선택).
알 수 없는 필드/잘못된 타입은 안전한 422. 오류에 입력값/예외/URL을 반사하지 않습니다.
로컬 단일 프로세스 전체 POST 한도: 분당 60. 처리 동시성 4. 요청 본문 한도 16KiB.
검색: 20/50/100km, 최초 후보20/최대60, 최종5, 모의 의료요청16/ETA40 상한.
캐시: 기존 지역 의료 캐시60초, ETA는 요청별. 캐시로 원천 시각을 바꾸지 않습니다.
빈 추천은 정상 200이며 조건 미충족/미확인/ETA실패는 별도 목록입니다.

## 보호 정책 및 다음 단계
.env는 읽지 않고 키도 요구하지 않습니다. 실제 연동 시 키는 backend 전송 계층의 서버 환경변수에서만 사용해야 합니다.
VITE_*에 비밀키를 넣지 않습니다. GPS/의료조건/응답 전체를 서버 로그나 localStorage에 저장하지 않습니다.
응답 no-store, API access log 비활성, 외부 CORS 허용 없음. Vite /api 프록시로 연결합니다.
현재 운영용 인증/분산 요청 제한/실제 API/실제 지도/약국/AED/RDS 분석은 미연결입니다.
실제 API 연결은 별도 승인과 호출 계획, 운영용 보안 검토 후 진행해야 합니다.
R Shiny ZIP 코드/키/과거 병상은 가져오지 않았습니다. 디자인 구성만 참고했습니다.

## 검증 기록 (2026-11-06)
- Python 전체 161개 통과: 기존 147개 + 새 FastAPI 14개.
- React 10개 통과, TypeScript 검사 및 Vite 빌드 성공.
- Edge에서 로컬 JSON 연결, TOP5, 교통 지연 순위 변경, 지역 변경, 중증질환 미확인, GPS 거부 안내, 모바일 화면을 확인했습니다. 외부 요청과 브라우저 오류는 0건입니다.
- 요청 본문 제한은 Content-Length 헤더뿐 아니라 실제 수신 바이트를 검사합니다. 늦은 GPS 응답은 이후 대체 지역 선택을 덮지 않습니다.
- 기존 실패 경로 테스트가 출력하는 예외 메시지와 Streamlit 실행 문맥 경고는 예상 출력입니다. Starlette의 httpx 테스트 클라이언트 지원 종료 예고 경고가 있으나 테스트 실패는 없습니다.

재검증 명령:
```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -q
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check-frontend.ps1
```
브라우저 검증은 scripts/verify-browser.cjs를 기존 개발용 Playwright 런타임과 Edge로 실행합니다. 별도 Playwright 패키지는 설치하지 않았습니다. 화면 캡처는 Git 제외된 output 폴더에 보관합니다.
