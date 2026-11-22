# Docker 실행·공개 배포·복구

## 공개 웹 시연과 CI/CD

[공개 시연 주소](https://goldentime119-emergency.netlify.app/)의 화면과 API 요청은 Netlify를 통해 기존 Sites 서버로 전달된다. 아래 흐름은 공개 웹 배포와 독립 Docker 검사를 함께 보여준다.

```mermaid
flowchart LR
    PR["GitHub Pull Request"] --> TEST["GitHub Actions · 테스트·웹 빌드·Docker 검사"]
    PR --> PREVIEW["Netlify 배포 미리보기"]
    PR --> MERGE["검사 결과를 보고 main에 병합"]
    MERGE --> PROD["Netlify 공개 웹 자동 배포"]
    MERGE --> TEST
```

검사 결과는 [GitHub Actions 실행 기록](https://github.com/ohhyun-creator/emergency-medical-routing/actions/runs/45008193363)에서 확인할 수 있다. Docker·PostgreSQL 실행본 자체의 클라우드 배포는 아래 VM 절차를 따르는 별도 작업이다.

## 로컬 재현
처음 확인할 때는 [설치·실행 가이드](getting-started.md)의 `docker compose -f compose.demo.yaml up --build -d --wait`를 사용한다. 이 설정은 합성 데이터와 로컬 접속만을 위한 것이다. 아래 VM 공개 배포에는 시연용 고정 비밀번호를 사용하지 않고 `compose.yaml`과 본인의 `.env`를 사용한다. DB 5432 포트는 호스트에 공개하지 않는다. 웹도 기본적으로 127.0.0.1에만 바인딩된다. 포트를 바꾸면 `APP_PORT`와 `PUBLIC_ORIGIN`을 함께 바꾼다. 다른 컴퓨터/휴대폰에서 GPS를 사용하려면 HTTPS가 필요하다.

초기 비밀번호는 URL 안전한 영문/숫자 32자 이상으로 설정한다. 기존 볼륨을 둔 채 `.env`의 DB 비밀번호만 바꾸면 PostgreSQL 내부 비밀번호가 바뀌지 않아 연결이 실패한다. DB 사용자 비밀번호 변경과 환경설정을 함께 처리하거나 별도 테스트 볼륨에서 다시 시작한다.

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
