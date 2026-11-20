# GoldenTime119

공공데이터를 이용해 응급실 병상·병의원·약국·AED 정보를 조회하고, 구급대원의 병원 후보 비교와 수용 확인 기록을 보조하는 캡스톤 시제품입니다. **병상 보고값은 실제 환자 수용 확정이 아니며, 챗봇은 진단·응급도 판정 도구가 아닙니다.**

- 기존 웹 시제품: https://goldentime119-emergency-woh.topbull1.chatgpt.site/
- Android 시험 APK: https://goldentime119-emergency-woh.topbull1.chatgpt.site/downloads/GoldenTime119-android-trial-0.1.3.apk
- 이 저장소의 Docker 버전은 별도 실행 환경입니다. 위 웹사이트와 설치된 APK의 서버를 자동으로 바꾸지 않습니다.
- iOS 빌드·배포는 이번 제출 범위에서 제외했습니다. 기존 생성 프로젝트는 이력 보존용입니다.

## 1. API 키 없이 실행하기 — 권장 첫 확인

필수: Git, Docker Engine 또는 Docker Desktop, Docker Compose v2. 두 컨테이너를 위한 메모리 여유가 필요합니다. 처음 실행할 때 Node/PostgreSQL 이미지와 npm 패키지를 내려받으므로 인터넷이 필요합니다.

기본 브랜치 `main`을 제출용 최신 소스로 사용합니다. 변경은 기능 브랜치와 PR에서 검증합니다. 비공개 저장소이므로 GitHub 접근 권한이 필요합니다.

```sh
git clone https://github.com/ohhyun-creator/emergency-medical-routing.git
cd emergency-medical-routing
cp .env.example .env
# Windows PowerShell: Copy-Item .env.example .env
```

`.env`의 `POSTGRES_PASSWORD`를 영문 대소문자와 숫자로만 구성된 32자 이상의 임의 값으로 바꿉니다. URL 구분자 오류를 피하려는 규칙입니다. 나머지는 기본값으로 둡니다.

```sh
docker compose up --build -d --wait
```

브라우저에서 **http://localhost:3000** 에 접속합니다. 상단에 **시연용 합성 데이터** 안내가 보여야 합니다. 지역은 **서울특별시 → 종로구**, 병·의원 진료과는 **내과 또는 이비인후과**를 선택합니다. 약국·AED 탭도 확인할 수 있습니다.

시연 기관은 실제 기관이 아닙니다. 전화·외부 이동·실제 경로·내비 연결을 제공하지 않으며, GPS 대신 지역 검색으로 확인합니다. 실제 병상처럼 보이는 가짜 최신값을 만들지 않습니다. 타 지역이나 없는 조건은 빈 결과가 정상입니다. 지도 배경은 외부 지도 서비스와 인터넷에 의존할 수 있습니다.

DB 테이블은 서버 시작 시 자동 생성되고, 시연용 병원·약국·AED 데이터가 정상 API/저장 경로를 거쳐 들어갑니다. 재실행해도 중복 기관이 쌓이지 않습니다.

```sh
curl http://localhost:3000/api/health
curl 'http://localhost:3000/api/hospitals?region=all'
docker compose exec db psql -U goldentime -d goldentime -c "SELECT mode,kind,name FROM institutions;"
```

`storage.source`는 최초 수집 시 `synthetic`, 유효한 저장 결과를 다시 읽으면 `postgres`입니다. 데이터는 이름이 붙은 Docker 볼륨에 보존됩니다.

```sh
docker compose down
# 다시 실행: docker compose up -d --wait
```

**`docker compose down -v`는 DB 볼륨까지 삭제합니다. 초기화할 때만 사용하세요.**

## 2. 실제 공공데이터로 실행하기

`.env`에서 `DATA_MODE=live`로 바꾸고 필요한 키를 입력한 뒤 `docker compose up -d --force-recreate --wait`를 실행합니다. 키가 없거나 잘못되면 오류를 표시하며 시연 데이터로 자동 대체하지 않습니다.

| 환경변수 | 용도 |
|---|---|
| `NEMC_SERVICE_KEY` | 공공데이터포털 국립중앙의료원 응급의료기관·병의원·약국·AED API. 사용하는 서비스별 활용 승인이 필요하며 디코딩 인증키를 입력 |
| `KAKAO_REST_API_KEY` | 카카오모빌리티 자동차 경로. 해당 API 이용 조건·권한 확인 필요 |
| `KAKAO_JAVASCRIPT_KEY` | 카카오내비 SDK. 실제 접속 도메인을 Kakao Developers에 등록 |
| `OPENAI_API_KEY` | 선택적인 AI 사용 설명. 미설정이어도 정해진 증상 안내·검색 화면 연결은 동작 |
| `PUBLIC_ORIGIN` | 실제 브라우저 접속 주소의 origin. 로컬 `http://localhost:3000`, 공개 배포 `https://도메인` |
| `RETENTION_DAYS` | 수집 결과·원본 이력 보존 일수, 기본 7일(1~365). 기관 기본정보는 유지 |

API 제공자의 이용 승인·할당량·비용은 별도입니다. `.env`나 실제 키를 GitHub, Docker 이미지, 클라이언트 코드에 넣지 마세요. DB는 내부 네트워크에만 열립니다.

## 3. 기능 및 구조

- 응급실: 기관 정보와 병상 보고값, 기준/가용 수치와 미확인 구분
- 병·의원: 지역·진료과·기관명 검색, 연락처·지도
- 약국·AED: 위치, 제공된 운영시간·설치 정보
- 이송 보조: 자원 조건, 후보 비교, 전화 수용 확인 기록, 경로·내비 연계
- 챗봇: 제한된 증상 표현에 대한 진료과 안내와 검색 화면 연결. 자동 위치 조회나 챗봇 내 기관 조회 없음
- PostgreSQL: 기관 마스터, 수집 결과/원본 이력, 유효기간이 있는 조회 스냅샷. 최초 조회는 원본 API에 의존하고 이후 동일 조회는 SQL 저장값 사용

```text
app/, lib/          기존 React 화면 및 데이터 정제·경로·챗봇 로직
portable/web/       독립 웹 진입점, 시연/실데이터 표시
portable/server/    Node HTTP 서버, PostgreSQL 저장·조회, 원본 수집 기록
portable/tests/     실제 PostgreSQL 및 HTTP 통합 테스트
tests/              기존 기능 자동 테스트
mobile/             Android 시험 앱 소스 및 보존된 iOS 프로젝트
worker/             기존 Sites/Cloudflare 실행 진입점
Dockerfile          웹 빌드 + 비루트 Node 실행 이미지
compose.yaml        로컬 웹·DB 실행
compose.production.yaml, Caddyfile  HTTPS 공개 배포 구성
docs/               설계, 검증, 최종 보고서, 기여 확인 자료
```

## 4. 개발·테스트

Node.js 24, 테스트용 PostgreSQL 17을 준비합니다. DB 통합 테스트는 지정 DB 테이블을 비우므로 **운영 DB를 절대 지정하지 마세요.**

```sh
npm ci
npm ci --prefix portable
npm test
npx tsc --noEmit
npm run build:portable
# 별도 테스트 DB의 URL을 지정하고 실행
# Linux/macOS: export TEST_DATABASE_URL=postgresql://사용자:비밀번호@localhost:5432/테스트DB
# PowerShell: $env:TEST_DATABASE_URL='postgresql://사용자:비밀번호@localhost:5432/테스트DB'
npm run test:portable
```

Docker 없이 실행하려면 `DATABASE_URL`, `DATA_MODE`, `PUBLIC_ORIGIN` 환경변수를 지정한 후 `npm run start:portable`을 실행합니다. `.env` 자동 로딩이 필요하면 Node 24에서 `node --env-file=.env portable/server/index.mjs`를 사용하며, 이 경우 `.env`에 로컬 DB의 `DATABASE_URL`도 추가합니다. Compose 내부 호스트 `db`는 호스트 PC에서 사용할 수 없습니다.

GitHub Actions가 기존 테스트, PostgreSQL 테스트, 타입 검사, 웹 빌드 및 Compose 시작을 수행합니다. 구성 파일 존재와 실행 성공은 다릅니다. 실제 실행 결과는 PR의 Checks와 [검증 기록](docs/verification.md)을 확인하세요.

## 5. 제출 및 배포 문서

- [Docker·HTTPS 배포와 백업/복구](docs/deployment.md)
- [아키텍처와 기술 선택](docs/architecture.md)
- [SQL 구조·수집·정제·보존 정책](docs/data-pipeline.md)
- [최종 기술보고서](docs/final-report.md)
- [기여·AI 활용 확인표](docs/contributions.md)
- [캡스톤 가이드 체크리스트](docs/capstone-checklist.md)
- [검증 결과와 남은 확인](docs/verification.md)
- [Android 설치·빌드](mobile/README.md)
- [기존 Sites 실행 참고](docs/sites-runtime-reference.md)

의료기관 수용 확정, 실제 구급차 도착시간, 임상적 안전성, iOS 실행은 완료했다고 주장하지 않습니다. 개인 기여와 발표자 정보는 팀원이 실제 작업에 맞게 확인해야 합니다.
