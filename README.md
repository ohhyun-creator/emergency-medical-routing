# GoldenTime119

공공데이터를 이용해 응급실 병상·병의원·약국·AED 정보를 조회하고, 구급대원의 병원 후보 비교와 수용 확인 기록을 보조하는 캡스톤 시제품입니다. **병상 보고값은 실제 환자 수용 확정이 아니며, 챗봇은 진단·응급도 판정 도구가 아닙니다.**

- 기존 웹 시제품: https://goldentime119-emergency-woh.topbull1.chatgpt.site/
- Android 시험 APK: https://goldentime119-emergency-woh.topbull1.chatgpt.site/downloads/GoldenTime119-android-trial-0.1.3.apk
- 이 저장소의 Docker 버전은 별도 실행 환경입니다. 위 웹사이트와 설치된 APK의 서버를 자동으로 바꾸지 않습니다.
- iOS 빌드·배포는 이번 제출 범위에서 제외했습니다. 기존 생성 프로젝트는 이력 보존용입니다.

## 핵심 코드 바로가기

처음 보는 경우 메인 화면부터 읽고, 궁금한 기능의 파일로 이동하세요. 실행만 하려면 아래의 **1. 처음 실행하기**부터 따라 하면 됩니다.

| 확인할 내용 | 파일 |
|---|---|
| 메인 메뉴·응급실 화면 | [app/dashboard.tsx](app/dashboard.tsx) |
| 병·의원 검색 | [app/clinic-dashboard.tsx](app/clinic-dashboard.tsx) |
| 약국·AED 검색 | [app/facility-dashboard.tsx](app/facility-dashboard.tsx) |
| 구급차 이송 보조 | [app/transport-dashboard.tsx](app/transport-dashboard.tsx) |
| 챗봇 화면 | [app/site-assistant.tsx](app/site-assistant.tsx) |
| 서버 시작·요청 처리 | [portable/server/index.mjs](portable/server/index.mjs) |
| SQL 테이블 구조 | [portable/server/schema.sql](portable/server/schema.sql) |

`mobile/`의 플랫폼 생성 파일과 테스트·설정 파일은 해당 부분을 수정하거나 검증할 때 확인하면 됩니다.

## 1. 처음 실행하기 — API 키 없이 시연

이 절차는 **내 컴퓨터에서 실행하는 방법**입니다. 다른 사람에게 접속 주소를 제공하는 공개 배포는 [배포 안내](docs/deployment.md)를 따릅니다. 시연 모드에는 합성 기관만 들어 있으며 실제 의료기관 검색은 2절의 설정이 필요합니다.

### 1-1. 준비물 확인

- [Git](https://git-scm.com/downloads): GitHub에서 소스를 내려받는 도구입니다.
- [Docker Desktop](https://docs.docker.com/desktop/): Windows/macOS에서는 설치 후 앱을 실행해 둡니다. Windows에서 WSL 2 설치·업데이트를 요청하면 Docker 안내에 따라 완료합니다. Linux에서는 Docker Engine과 Compose 플러그인을 설치해도 됩니다.
- 인터넷 연결: 최초 실행 시 실행 이미지와 패키지를 내려받습니다.
- GitHub 저장소 접근 권한: 현재 저장소는 비공개입니다. 제3자에게 재현을 요청할 때는 저장소 소유자가 해당 사용자를 초대해야 합니다.

Windows는 **PowerShell**, macOS/Linux는 **터미널**에서 다음을 한 줄씩 실행합니다.

```sh
git --version
docker --version
docker compose version
```

각 명령에 버전이 표시되면 준비된 것입니다. Docker 방식에서는 Node.js와 PostgreSQL을 PC에 따로 설치하지 않습니다.

### 1-2. 소스 내려받기

```sh
git clone https://github.com/ohhyun-creator/emergency-medical-routing.git
cd emergency-medical-routing
```

이후 명령은 모두 이 폴더에서 실행합니다. `main`이 제출용 최신 소스입니다. `Repository not found`가 나오면 주소와 로그인 계정의 저장소 접근 권한을 확인합니다. GitHub에서 Download ZIP으로 받았다면 압축을 풀고 `compose.yaml`이 있는 폴더를 터미널에서 엽니다.

### 1-3. 설정 파일 만들기

Windows PowerShell:

```powershell
Copy-Item .env.example .env
notepad .env
```

macOS/Linux:

```sh
cp .env.example .env
```

macOS/Linux에서는 생성한 `.env`를 텍스트 편집기로 엽니다. 숨김 파일이므로 파일 목록에 보이지 않을 수 있습니다.

`.env`에서 **`POSTGRES_PASSWORD=` 뒤의 예시 값을 자신만의 영문 대소문자·숫자 조합 32자 이상으로 교체**하고 저장합니다. URL 구분자 오류를 피하기 위해 특수문자는 사용하지 않습니다. 파일명이 `.env.txt`가 되지 않도록 확인합니다.

첫 실행에는 다음 기본값을 유지하고 API 키 칸은 비워 둡니다.

```dotenv
DATA_MODE=demo
APP_PORT=3000
PUBLIC_ORIGIN=http://localhost:3000
```

`.env`는 개인 설정 파일입니다. 실제 비밀번호·키가 들어 있는 파일을 GitHub에 올리지 않습니다.

### 1-4. 실행하고 접속하기

```sh
docker compose up --build -d --wait
docker compose ps
```

첫 빌드는 다운로드가 필요해 시간이 걸릴 수 있습니다. `app`과 `db`가 모두 실행되고 상태에 `healthy`가 표시되는지 확인합니다. 브라우저에서 **http://localhost:3000** 을 엽니다.

| 확인할 항목 | 정상 결과 |
|---|---|
| 첫 화면 | 시연용 합성 데이터 안내가 표시됨 |
| 지역 검색 | 서울특별시 → 종로구 선택 시 시연 기관 조회 가능 |
| 병·의원 진료과 | 내과 또는 이비인후과로 시연 결과 확인 가능 |
| 약국·AED | 해당 탭에서 시연 정보 확인 가능 |
| http://localhost:3000/api/health | HTTP 200으로 앱·DB 상태 응답 |

시연 기관은 실제 기관이 아닙니다. 전화·실제 경로·내비 연결은 제공하지 않으며 GPS 대신 지역 검색으로 확인합니다. 타 지역이나 없는 조건의 빈 결과는 정상입니다. 지도 배경은 외부 지도 서비스와 인터넷에 의존할 수 있습니다. health 성공은 외부 공공데이터 API 승인까지 확인한 결과는 아닙니다.

### 1-5. DB 저장 확인하기 — 선택

DB와 테이블은 자동으로 준비됩니다. 다음 명령으로 저장된 시연 기관을 확인할 수 있습니다.

```sh
docker compose exec db psql -U goldentime -d goldentime -c "SELECT mode,kind,name FROM institutions;"
```

병원·약국·AED 시연 기관이 표시됩니다. `/api/hospitals?region=all` 응답의 `storage.source`는 합성 데이터 수집 시 `synthetic`, 유효한 SQL 저장 결과를 다시 읽으면 `postgres`입니다. 시작 시 미리 저장되므로 첫 브라우저 요청부터 `postgres`가 나올 수도 있습니다.

### 1-6. 종료하고 다시 실행하기

종료:

```sh
docker compose down
```

다시 실행:

```sh
docker compose up -d --wait
```

DB 데이터는 Docker 볼륨에 남습니다. **`docker compose down -v`는 DB 데이터까지 삭제하므로 일반 종료에 사용하지 않습니다.**

### 1-7. 실행이 안 될 때

| 증상 | 확인·해결 방법 |
|---|---|
| `git` / `docker` 명령을 찾지 못함 | 해당 도구 설치 후 터미널을 새로 열기 |
| Docker daemon 연결 실패 | Docker Desktop이 실행 중인지 확인 |
| `.env` 또는 비밀번호 설정 오류 | 현재 폴더에 `compose.yaml`과 `.env`가 있는지, 파일명이 `.env.txt`는 아닌지 확인 |
| 3000 포트 사용 중 | `.env`의 `APP_PORT=3001`, `PUBLIC_ORIGIN=http://localhost:3001`을 함께 설정하고 실행 명령을 다시 실행. 브라우저 주소도 3001로 변경 |
| 컨테이너가 unhealthy 또는 종료됨 | `docker compose logs --tail=100 app db`로 오류 확인. 로그 공유 전 키·개인정보 제거 |
| DB 비밀번호 변경 후 연결 실패 | 기존 DB 비밀번호는 `.env` 수정만으로 바뀌지 않음. 우선 원래 설정으로 복원하고 [배포 안내](docs/deployment.md)의 비밀번호 설명 확인 |
| 다른 PC·휴대폰에서 localhost 접속 실패 | localhost는 접속 중인 기기 자신을 의미함. 외부 접속은 별도 [공개 배포](docs/deployment.md) 필요 |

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
docs/               실행·배포 안내, 설계, 검증, 최종 보고서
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
- [검증 결과와 남은 확인](docs/verification.md)
- [Android 설치·빌드](mobile/README.md)
- [기존 Sites 실행 참고](docs/sites-runtime-reference.md)

의료기관 수용 확정, 실제 구급차 도착시간, 임상적 안전성, iOS 실행은 완료했다고 주장하지 않습니다. 개인 기여와 발표자 정보는 팀원이 실제 작업에 맞게 확인해야 합니다.
