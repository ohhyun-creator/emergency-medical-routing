# Docker 실행·공개 배포·복구

## 로컬 재현
처음 확인할 때는 [설치·실행 가이드](getting-started.md)의 `docker compose -f compose.demo.yaml up --build -d --wait`를 사용한다. 이 설정은 합성 데이터와 로컬 접속만을 위한 것이다. 아래 VM 공개 배포에는 시연용 고정 비밀번호를 사용하지 않고 `compose.yaml`과 본인의 `.env`를 사용한다. DB 5432 포트는 호스트에 공개하지 않는다. 웹도 기본적으로 127.0.0.1에만 바인딩된다. 포트를 바꾸면 `APP_PORT`와 `PUBLIC_ORIGIN`을 함께 바꾼다. 다른 컴퓨터/휴대폰에서 GPS를 사용하려면 HTTPS가 필요하다.

초기 비밀번호는 URL 안전한 영문/숫자 32자 이상으로 설정한다. 기존 볼륨을 둔 채 `.env`의 DB 비밀번호만 바꾸면 PostgreSQL 내부 비밀번호가 바뀌지 않아 연결이 실패한다. DB 사용자 비밀번호 변경과 환경설정을 함께 처리하거나 별도 테스트 볼륨에서 다시 시작한다.

## 무료 주소로 공개하기 — Render + Neon

이 저장소의 `render.yaml`은 **배포 준비 파일**이다. 파일이 있다는 것만으로 새 주소에서 서비스가 실행 중이라는 뜻은 아니다. Render·Neon 계정 연결과 실제 배포 확인이 필요하다.

- Render: 기존 Dockerfile로 웹·Node 서버를 실행하고 `https://이름.onrender.com` 주소를 제공한다. 이름 사용 가능 여부에 따라 실제 주소가 달라질 수 있다.
- Neon: 기존 PostgreSQL 테이블을 유지하면서 원격 DB를 제공한다. 코드를 다른 DB 제품으로 다시 작성하지 않는다.
- 로컬 Compose와 원격 배포는 별개다. Render에 DB 컨테이너나 로컬 DB 볼륨을 함께 올리는 방식이 아니다.

### 계정 준비와 배포 순서

1. Render와 Neon에 본인 계정으로 로그인하고 **Free** 플랜을 확인한다. 비공개 GitHub 저장소에 Render가 접근할 수 있도록 해당 저장소를 연결한다.
2. Neon에 이 프로젝트 전용 PostgreSQL DB를 만든다. 검증된 버전에 맞춰 PostgreSQL 17을 선택하고, 가능한 경우 Render와 가까운 리전을 고른다. 기존 DB가 있다면 삭제·덮어쓰지 않는다.
3. Neon의 Connect에서 발급한 연결 문자열을 Render의 `DATABASE_URL` 환경변수에 저장한다. TLS 설정(`sslmode=require` 등)을 유지하고 연결 문자열을 소스·보고서·채팅에 공개하지 않는다.
4. Render에서 저장소의 `render.yaml`로 Blueprint를 생성한다. 설정은 Docker, Free, Singapore, `main`, health 경로 `/api/health`, CI 검사 통과 후 자동 배포다. 초기 `DATA_MODE`에는 `demo`를 입력한다. 유료 DB나 디스크는 이 파일에서 만들지 않는다.
5. 배포가 완료되면 Render가 실제로 발급한 HTTPS 주소를 연다. 서버가 `RENDER_EXTERNAL_URL`을 자동으로 읽으므로 주소를 코드에 하드코딩할 필요가 없다. 별도 도메인을 사용할 때만 `PUBLIC_ORIGIN=https://실제도메인`을 설정한다.
6. `/api/health`의 `ok=true`, `database=connected`, `mode=demo`와 합성 기관 조회를 확인한다. 실제 데이터 전환 전에 외부 인터넷에서도 접속되는지 검사한다.
7. 기존 서비스에서 사용하던 공공데이터·카카오 키의 사용 조건을 확인하여 Render의 비밀 환경변수로 설정한다. 해당 서비스별 권한이 필요하며 공개 저장소에 키를 넣지 않는다. `DATA_MODE=live`로 바꾸고 재배포한다. Blueprint로 관리한다면 DATA_MODE는 `sync: false`이므로 이후 값은 서비스 환경변수에서 관리한다.
8. Kakao Developers의 JavaScript SDK 도메인에 새 HTTPS 주소를 추가한다. 기존 주소는 이전이 끝날 때까지 유지한다. 실제 병원·약국·AED 조회, 경로, 내비 연결을 확인한 뒤 새 주소를 대표 주소로 안내한다.

Render의 첫 실행에서 서버가 SQL 테이블을 생성한다. 로컬 DB의 과거 이력을 자동으로 복사하지는 않는다. 과거 수집 이력이 필요한 경우에만 별도 백업·복원 절차를 계획한다. 새 공공데이터는 live 모드 조회 시 수집·저장된다.

### 무료 요금제의 범위

- Render 무료 웹 서비스는 접속이 15분 없으면 잠들며, 다음 접속 시 다시 시작하는 데 약 1분이 걸릴 수 있다. 월 실행 시간·트래픽·빌드 사용량에도 제한이 있다.
- Neon 무료 DB에는 저장 공간·월 컴퓨팅·네트워크 한도가 있다. 계정의 현재 Free 플랜과 사용량을 확인한다.
- 서비스 요금제와 별도로 공공데이터·카카오 등 외부 API의 승인·할당량·비용 조건이 적용된다. 선택적 유료 AI 기능의 키는 무료 시연에 필요하지 않다.
- 무료 한도 초과 시 서비스가 제한될 수 있다. 자동으로 유료 리소스를 만들거나 업그레이드하지 않는다. 이 구성은 상시 응답이 필요한 실제 구급 현장 운영을 보장하지 않는다.

공식 기준: [Render Free](https://render.com/docs/free), [Neon Pricing](https://neon.com/pricing), [Render Blueprint](https://render.com/docs/blueprint-spec).

### 웹 주소 변경과 Android 앱

웹 배포가 성공해도 설치된 APK의 API 주소는 자동으로 바뀌지 않는다. `mobile/src/api.mjs`에 새 서버 주소를 반영하고 앱을 재빌드·설치한 뒤 지도·내비·위치 권한 흐름을 다시 확인해야 한다. 새 URL이 아직 확정되지 않은 단계에서 기존 주소를 일괄 교체하지 않는다.

## 클라우드 VM 공개 배포
대상: Docker Engine/Compose v2가 설치된 Linux VM. 제공업체를 특정하지 않는다. **이 문서는 배포 절차이며 새 VM/도메인에 실제 배포했다는 증거가 아니다.** 서버·도메인·API 비용은 각 제공자의 조건에 따른다.

1. VM에 저장소 브랜치를 클론한다. 비공개 저장소 접근에는 읽기 권한만 있는 자격증명을 사용하고 이미지에 넣지 않는다.
2. `.env`를 작성한다. 강한 DB 비밀번호, `SITE_DOMAIN=서비스도메인`, `PUBLIC_ORIGIN=https://서비스도메인`을 설정한다.
3. 도메인의 DNS A/AAAA를 VM으로 연결한다. 방화벽은 필요한 SSH와 80/443만 열고 DB 5432는 열지 않는다.
4. 먼저 `DATA_MODE=demo`로 시작하여 외부 접속과 시연 표시를 확인한다.

```sh
docker compose -f compose.yaml -f compose.production.yaml up -d --build --wait
```

Caddy가 인증서를 발급하고 HTTPS를 제공한다. DNS/80/443 접근이 올바르지 않으면 발급되지 않는다. `curl --fail https://서비스도메인/api/health`와 웹 화면으로 확인한다. health는 앱/DB만 확인하며 외부 의료 API 권한까지 확인하지 않는다.

실데이터를 사용하려면 키를 설정하고 `DATA_MODE=live`로 재생성한 후 지역별 조회를 검증한다. 카카오 JavaScript SDK 등록 도메인에 새 HTTPS origin을 추가한다. 기존 Sites 도메인을 제거하지 않는다. 공개 데모의 AI 키는 기본 비워 두는 것이 좋으며 사용 시 사용량 한도·접근 정책을 운영자가 설정한다. 독립 Node 서버는 클라이언트가 보낸 IP 헤더를 버리고 소켓 IP를 사용한다. Caddy 뒤의 사용자는 프록시 IP의 제한을 공유하므로 일부 사용자의 요청이 다른 사용자에게 영향을 줄 수 있다. 이 보수적인 프로세스 내 rate limit은 인증이나 분산 비용 방어가 아니다.

앱 이미지의 CPU/RAM 제한, 외부 요청량, 수집 지연, DB 공간, 백업, 로그를 운영자가 관리해야 한다. 실구급 현장용 고가용성·의료기관 연계 시스템은 이번 산출물 범위가 아니다.

## 백업/복구
운영 DB의 백업은 기관정보와 수집 기록을 포함한다. 공개 저장소에 올리지 않는다. `-Fc` 백업 파일을 컨테이너 내에서 생성해 복사하면 PowerShell의 이진 리다이렉트 차이를 피할 수 있다.

```sh
docker compose exec db pg_dump -U goldentime -d goldentime -Fc -f /tmp/goldentime.dump
docker compose cp db:/tmp/goldentime.dump ./goldentime.dump
```

복구는 **비어 있는 새 테스트 DB에서 먼저 검증**한다. 기존 데이터를 비우는 옵션을 자동 실행하지 않는다.

```sh
docker compose cp ./goldentime.dump db:/tmp/goldentime.dump
# 최초 1회, 복원용 새 DB를 생성한다. 이미 있는 DB라면 삭제하지 말고 다른 이름을 사용한다.
docker compose exec db createdb -U goldentime goldentime_restore
docker compose exec db pg_restore -U goldentime -d goldentime_restore --no-owner /tmp/goldentime.dump
```

## 업데이트와 롤백
업데이트 전 DB를 백업하고 검증된 커밋 SHA를 기록한다. 새 브랜치/이미지를 테스트한 뒤 `docker compose up -d --build --wait`한다. 현재 SQL 스키마 초기화는 재실행 가능하지만 향후 스키마 변경은 버전별 마이그레이션과 복구 검증이 필요하다. 임의 다운그레이드가 DB 호환성을 보장하지 않는다.

기존 Sites 웹사이트와 APK는 이 독립 배포와 분리되어 있어 이번 Docker 실행으로 바뀌지 않는다.

## 프록시가 있는 개발 환경
일반 PC에서는 별도 설정이 필요 없다. 조직 프록시가 TLS를 검사하면 TLS 검증을 끄지 말고 승인된 CA를 BuildKit secret으로 전달한다. Dockerfile은 선택적인 `npm_ca` secret을 지원하며 이미지에 보관하지 않는다.

```sh
docker build --build-arg HTTPS_PROXY --build-arg HTTP_PROXY --build-arg NO_PROXY --secret id=npm_ca,src=/path/to/approved-ca.crt -t goldentime119-app .
```

이 경우 Compose의 프로젝트 이름에 맞는 app 이미지 태그를 사용하거나 image 설정을 추가한 후 `up --no-build`로 실행한다. 워크스페이스 전용 프록시 주소/인증서는 소스에 포함하지 않는다.
