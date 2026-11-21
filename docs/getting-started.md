# 복사해서 실행하기

[프로젝트 소개로 돌아가기](../README.md)

**목표: 내 컴퓨터에서 웹 화면과 PostgreSQL DB를 함께 실행하고, 시연 결과를 확인합니다.**

첫 실행에는 API 키, `.env` 편집, Node.js·PostgreSQL 별도 설치가 필요 없습니다. 전용 `compose.demo.yaml`이 합성 데이터 모드로 웹·DB를 준비합니다. Docker 설치와 저장소 다운로드까지는 먼저 완료해야 합니다.

## 1. 처음 실행하기 — API 키 없이 시연

### 1-1. 딱 두 가지 준비

1. **Docker를 설치하고 실행합니다.** Windows/macOS는 [Docker Desktop 설치 안내](https://docs.docker.com/desktop/)를 따릅니다. Windows에서 WSL 2 설정이나 재부팅을 요청하면 완료합니다. Linux는 Docker Engine과 Compose v2를 설치해도 됩니다.
2. **소스 폴더를 받습니다.** GitHub에 로그인하고 [저장소](https://github.com/ohhyun-creator/emergency-medical-routing)의 초록색 **Code → Download ZIP**을 눌러 압축을 풉니다. `compose.demo.yaml`이 들어 있는 폴더가 프로젝트 폴더입니다.

현재 저장소는 **비공개**입니다. 404 또는 접근 불가가 표시되면 저장소 소유자에게 GitHub 계정 초대를 요청하고 초대를 수락해야 합니다. 저장소 소유자의 로그인 정보나 API 키를 공유할 필요는 없습니다.

이미 Git을 사용하는 사람은 ZIP 대신 아래 명령으로 받을 수 있습니다. GitHub 인증이 필요하며 기존에 받은 폴더가 있다면 다시 클론하지 않아도 됩니다.

```sh
git clone https://github.com/ohhyun-creator/emergency-medical-routing.git
cd emergency-medical-routing
```

### 1-2. 프로젝트 폴더에서 터미널 열기

- **Windows:** 압축을 푼 폴더를 파일 탐색기에서 열고, 주소 표시줄에 `powershell`을 입력한 뒤 Enter를 누릅니다. cmd나 WSL 대신 PowerShell 기준으로 설명합니다.
- **macOS/Linux:** 터미널에서 `cd `를 입력하고 프로젝트 폴더를 끌어 놓거나 실제 경로를 입력한 뒤 Enter를 누릅니다. VS Code로 폴더를 열고 **터미널 → 새 터미널**을 선택해도 됩니다.

확인 명령을 복사해서 실행합니다. 문서의 코드 블록 오른쪽 복사 버튼을 사용하고, 설명 문장은 붙여 넣지 않습니다.

Windows PowerShell:

```powershell
Test-Path .\compose.demo.yaml
docker info
docker compose version
```

macOS/Linux:

```sh
ls compose.demo.yaml
docker info
docker compose version
```

Windows의 첫 결과가 `True`이거나 macOS/Linux에서 파일명이 표시되고, `docker info`의 Server 정보와 Compose 버전이 나와야 합니다. 오류가 있으면 아래 오류 해결을 먼저 확인합니다.

### 1-3. 이 명령 한 줄로 실행

**Windows PowerShell·macOS·Linux 모두 같은 명령입니다.**

```sh
docker compose -f compose.demo.yaml up --build -d --wait
```

최초 실행에는 인터넷을 통해 이미지·패키지를 내려받고 빌드하므로 수 분 이상 걸릴 수 있습니다. 명령이 성공하고 입력할 수 있는 상태로 돌아올 때까지 기다립니다. 다운로드 시간과 실행 성공은 PC·네트워크 환경에 따라 달라집니다.

이 명령이 하는 일:

1. 웹과 서버를 빌드합니다.
2. PostgreSQL DB를 만들고 테이블·합성 시연 데이터를 준비합니다.
3. 웹과 DB의 상태를 확인한 뒤 실행 상태로 둡니다.

시연 설정의 비밀번호는 공개된 로컬 시연용 값입니다. DB 포트는 PC 외부에 열지 않고 웹도 이 컴퓨터에서만 접속하도록 설정했습니다. 실제 데이터·공개 서버에는 2절의 별도 설정을 사용합니다. 기존 `.env`의 API 키나 실데이터 모드는 시연 서비스에 전달하지 않습니다.

### 1-4. 브라우저에서 열기

주소 표시줄에 **http://localhost:3000** 을 입력합니다.

Windows에서는 아래 명령으로 브라우저를 열 수도 있습니다.

```powershell
Start-Process "http://localhost:3000"
```

| 화면에서 할 일 | 정상 결과 |
|---|---|
| 첫 화면 열기 | 시연용 합성 데이터 안내가 표시됨 |
| 응급실 또는 병·의원에서 서울특별시 → 종로구 선택 | 이름에 `[시연]`이 붙은 기관 표시 |
| 병·의원에서 내과 선택 | 합성 기관 2개 조회 가능 |
| 약국·AED 탭에서 서울특별시 → 종로구 선택 | 각각 합성 시설 1개 조회 가능 |

합성 데이터는 실제 기관·병상 정보가 아닙니다. 다른 지역의 빈 결과와 병상 수의 미확인 표시는 정상입니다. GPS·실제 전화·내비 연결은 시연에서 제공하지 않습니다. 실제 데이터와 내비는 2절에서 별도로 연결합니다.

### 1-5. 정상 실행을 명령으로 확인

모든 운영체제 공통:

```sh
docker compose -f compose.demo.yaml ps
```

`app`과 `db`가 실행 중이고 상태에 `healthy`가 표시되어야 합니다.

Windows PowerShell:

```powershell
Invoke-RestMethod "http://localhost:3000/api/health" | Format-List
```

macOS/Linux:

```sh
curl --fail http://localhost:3000/api/health
```

정상 응답은 `ok: true`, `mode: demo`, `database: connected`입니다. PowerShell에서는 `True`로 표시될 수 있습니다. 이 확인은 앱·DB 연결 검사이며 외부 공공데이터 API 승인까지 검사하지는 않습니다.

DB에 기관이 저장됐는지도 확인하려면 아래 명령을 실행합니다.

```sh
docker compose -f compose.demo.yaml exec db psql -U goldentime -d goldentime -c "SELECT kind, count(*) FROM institutions GROUP BY kind ORDER BY kind;"
```

새 시연 DB의 기대 결과는 `aed: 1`, `hospital: 2`, `pharmacy: 1`입니다. 기관정보는 Docker 볼륨에 저장됩니다.

### 1-6. 종료·재실행·업데이트

아래 명령도 프로젝트 폴더에서 실행합니다.

종료 — DB 데이터 유지:

```sh
docker compose -f compose.demo.yaml down
```

다음에 다시 실행:

```sh
docker compose -f compose.demo.yaml up -d --wait
```

새 코드를 받은 뒤 다시 빌드:

```sh
docker compose -f compose.demo.yaml up --build -d --wait
```

**`down -v`는 DB 볼륨까지 지우므로 일반 종료에 사용하지 않습니다.** 시연 명령에서는 항상 `-f compose.demo.yaml`을 포함합니다. 실제 데이터 버전은 별도 `compose.yaml`과 DB를 사용합니다.

### 1-7. 막히면 여기서 확인

| 화면·오류 | 해야 할 일 |
|---|---|
| GitHub 404 / Repository not found | 저장소 접근 초대 수락과 로그인 계정을 확인 |
| 첫 단계가 `False` / 파일이 없다고 나옴 | `compose.demo.yaml`이 실제로 있는 폴더에서 터미널을 다시 열기 |
| `docker` 명령을 찾지 못함 | Docker 설치 후 터미널을 새로 열기 |
| Docker daemon / named pipe 연결 오류 | Docker Desktop 실행 완료를 기다린 후 `docker info` 확인. Windows는 Linux 컨테이너 모드 사용 |
| Linux에서 Docker socket permission denied | Docker 공식 설치 안내의 사용자 권한 설정을 완료한 뒤 다시 로그인 |
| `--wait`를 모르는 옵션이라고 함 | Docker Desktop 또는 Compose v2를 최신 지원 버전으로 업데이트 |
| 이미지 다운로드·npm·인증서 오류 | 인터넷 연결·회사/학교 프록시 확인. [프록시 환경 안내](deployment.md#프록시가-있는-개발-환경) 참고 |
| `POSTGRES_PASSWORD` 설정 오류 | 시연 명령에서 `-f compose.demo.yaml`을 빠뜨리지 않았는지 확인 |
| `port is already allocated` / `address already in use` | 아래 3001 포트 실행 방법 사용 |
| 컨테이너가 unhealthy / 사이트가 안 열림 | 아래 로그 확인 명령을 실행하고 마지막 오류 확인 |
| 휴대폰에서 localhost가 안 열림 | localhost는 현재 기기 자신을 가리킴. 이 절차는 PC 시연용이며 외부 공유는 [공개 배포](deployment.md) 필요 |

**3000 포트가 사용 중일 때** — 설정 파일을 편집하지 않고 3001로 실행할 수 있습니다.

Windows PowerShell:

```powershell
$env:DEMO_PORT = "3001"
docker compose -f compose.demo.yaml up --build -d --wait
Start-Process "http://localhost:3001"
```

macOS/Linux:

```sh
export DEMO_PORT=3001
docker compose -f compose.demo.yaml up --build -d --wait
```

브라우저와 health 검사 주소도 `http://localhost:3001`로 바꿉니다. 새 터미널에서는 포트 설정을 다시 입력해야 합니다. 기본 3000으로 돌아가려면 Windows에서 `Remove-Item Env:DEMO_PORT -ErrorAction SilentlyContinue`, macOS/Linux에서 `unset DEMO_PORT` 후 실행 명령을 다시 실행합니다.

로그 확인 — 모든 운영체제 공통:

```sh
docker compose -f compose.demo.yaml logs --tail=100 app db
```

도움을 요청할 때는 **운영체제, 실행한 명령, 마지막 오류**를 보내세요. 로그에 비밀번호·API 키가 있다면 가리고 공유합니다. 오류 해결을 위해 데이터를 삭제하는 명령부터 실행하지 않습니다.

## 2. 실제 공공데이터로 실행하기

이 단계는 선택입니다. 실제 기관 조회에는 공공데이터포털의 서비스별 활용 승인과 본인의 API 키가 필요하므로 다른 사람의 비밀값을 복사해서 실행할 수는 없습니다.

먼저 시연 서버를 종료합니다. 시연용 DB는 보존되며 실제 데이터용 DB와 분리됩니다.

```sh
docker compose -f compose.demo.yaml down
```

Windows PowerShell에서 설정 파일을 준비합니다. 기존 `.env`는 덮어쓰지 않습니다.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

macOS/Linux에서는 다음 명령을 실행하고 `.env`를 텍스트 편집기로 엽니다.

```sh
if [ ! -f .env ]; then cp .env.example .env; fi
```

다음 값을 설정하고 저장합니다.

- `POSTGRES_PASSWORD`: 본인만의 영문·숫자 조합 32자 이상. 아래의 시연용 고정 비밀번호를 재사용하지 않습니다.
- `DATA_MODE=live`
- `NEMC_SERVICE_KEY`: 본인에게 발급된 **디코딩 인증키**. 응급의료기관·병의원·약국·AED 중 사용할 API별 승인을 확인합니다.
- 로컬 접속은 `APP_PORT=3000`, `PUBLIC_ORIGIN=http://localhost:3000` 유지.

```sh
docker compose up --build -d --wait
```

브라우저에서 http://localhost:3000 을 열고 공공데이터 모드 표시와 지역 검색을 확인합니다. 이 단계는 `compose.yaml`을 사용하며 **`compose.demo.yaml`의 모드는 바뀌지 않습니다.** 키가 없거나 잘못되면 오류를 표시하며 시연 데이터로 자동 대체하지 않습니다. 설정 변경 후에는 `docker compose up -d --force-recreate --wait`로 반영합니다.

| 환경변수 | 용도 |
|---|---|
| `NEMC_SERVICE_KEY` | 공공데이터포털 국립중앙의료원 응급의료기관·병의원·약국·AED API. 사용하는 서비스별 활용 승인이 필요하며 디코딩 인증키를 입력 |
| `KAKAO_REST_API_KEY` | 카카오모빌리티 자동차 경로. 해당 API 이용 조건·권한 확인 필요 |
| `KAKAO_JAVASCRIPT_KEY` | 카카오내비 SDK. 실제 접속 도메인을 Kakao Developers에 등록 |
| `OPENAI_API_KEY` | 선택적인 AI 사용 설명. 미설정이어도 정해진 증상 안내·검색 화면 연결은 동작 |
| `PUBLIC_ORIGIN` | 실제 브라우저 접속 주소의 origin. 로컬 `http://localhost:3000`, 공개 배포 `https://도메인` |
| `RETENTION_DAYS` | 수집 결과·원본 이력 보존 일수, 기본 7일(1~365). 기관 기본정보는 유지 |

API 제공자의 이용 승인·할당량·비용은 별도입니다. `.env`나 실제 키를 GitHub, Docker 이미지, 클라이언트 코드에 넣지 마세요. DB는 내부 네트워크에만 열립니다.


## 3. 개발·테스트 — 기능을 수정할 때만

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

GitHub Actions가 기존 테스트, PostgreSQL 테스트, 타입 검사, 웹 빌드 및 Compose 시작을 수행합니다. 구성 파일 존재와 실행 성공은 다릅니다. 실제 실행 결과는 PR의 Checks와 [검증 기록](verification.md)을 확인하세요.

