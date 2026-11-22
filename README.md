<div align="center">

# GoldenTime119

### 필요한 의료정보를 찾고, 병원 선택과 이동을 돕는 서비스

응급실 · 병·의원 · 약국 · AED · 구급차 이송 보조

![React](https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-24-339933?logo=nodedotjs&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

[웹 시제품 열기](https://goldentime119-emergency.netlify.app/) · [설치·실행 안내](docs/getting-started.md) · [최종 보고서](docs/final-report.md)

한림대학교 SW캡스톤디자인

</div>

---

## 프로젝트 소개

의료기관의 위치·진료과·병상 정보를 확인하고, 목적지 이동에 필요한 정보를 연결하는 웹·Android 시제품입니다. 일반 사용자의 의료기관 찾기와 구급대원의 병원 후보 비교를 각각 지원합니다.

| 사용자 | 겪는 문제 | 제공하는 기능 |
|---|---|---|
| 일반 사용자 | 어느 진료과에서 검색을 시작해야 할지 모르고 의료기관 정보를 따로 찾아야 함 | 제한된 증상 표현에 대한 진료과 안내, 지역별 병·의원·약국·AED 조회 |
| 구급대원 | 병원 자원·경로 정보를 비교하고 실제 수용 여부를 별도로 확인해야 함 | 필요 자원 선택, 후보 비교, 연락·수용 확인 기록, 내비 연결 |

**병상 보고값은 실제 환자 수용 확정이 아닙니다. 챗봇은 진단·응급도 판정 도구가 아니며, 실제 이송시간 단축이나 임상적 안전성을 검증한 서비스는 아닙니다.**

## 주요 기능

| 기능 | 설명 | 핵심 코드 |
|---|---|---|
| 응급실 병상 조회 | 지역별 응급의료기관과 병상 보고값 조회, 미확인·이전 정보 구분 | [dashboard.tsx](app/dashboard.tsx) |
| 병·의원 찾기 | 지역·진료과·기관명 검색, 연락처·상세정보 확인 | [clinic-dashboard.tsx](app/clinic-dashboard.tsx) |
| 약국·AED 찾기 | 위치와 제공된 운영시간·설치 정보 조회 | [facility-dashboard.tsx](app/facility-dashboard.tsx) |
| 구급차 이송 보조 | 필요 자원과 병원 후보 비교, 연락 기록, 카카오내비 연계 | [transport-dashboard.tsx](app/transport-dashboard.tsx) |
| 증상 안내 챗봇 | 등록된 표현에 대해 진료과를 안내하고 해당 검색 화면으로 이동 | [site-assistant.tsx](app/site-assistant.tsx) |
| SQL 데이터 관리 | 기관정보와 수집 이력 저장, 유효한 조회 결과 재사용 | [store.mjs](portable/server/store.mjs) |

## 사용 흐름

**일반 사용자**: 증상 안내 또는 지역 선택 → 진료과·의료기관 검색 → 상세정보 확인 → 연락·지도 확인

**구급대원**: 출발지·필요 자원 설정 → 병원 후보 비교 → 병원에 연락하여 수용 여부 확인 → 목적지 선택·카카오내비 연결

연락 결과는 화면의 임시 기록이며, 병원 시스템에서 자동으로 수용 승인을 받는 기능은 아닙니다.

## 실행해 보기

| 목적 | 시작 위치 |
|---|---|
| 공개 웹 시제품 체험 | [사이트 접속](https://goldentime119-emergency.netlify.app/) |
| Android 시험 앱 설치 | [APK 다운로드](https://goldentime119-emergency.netlify.app/downloads/GoldenTime119-android-trial-0.1.3.apk) · [설치·빌드 안내](mobile/README.md) |
| 제출 코드를 내 PC에서 실행 | [API 키 없이 Docker 시연 시작](docs/getting-started.md) |
| 실제 공공데이터 연결 | [환경변수·API 키 설정](docs/getting-started.md#2-실제-공공데이터로-실행하기) |
| 별도 서버에 공개 배포 | [Docker·HTTPS 배포 안내](docs/deployment.md) |

**현재 공개 사이트·APK와 이 저장소의 독립 Docker 버전은 실행 환경이 다릅니다.** PostgreSQL은 독립 Docker 버전에서 사용합니다. Docker를 실행해도 기존 사이트나 APK의 서버가 자동 변경되지 않습니다. 새 Docker 서버의 공개 배포는 아직 완료하지 않았으며, iOS 배포는 이번 제출 범위에서 제외했습니다.

### 복사해서 바로 시연하기

**Docker를 설치·실행하고, 저장소 ZIP을 내려받아 압축을 푼 뒤** `compose.demo.yaml`이 있는 폴더에서 터미널을 엽니다. Windows PowerShell·macOS·Linux 모두 아래 명령 하나를 실행합니다.

```sh
docker compose -f compose.demo.yaml up --build -d --wait
```

완료되면 **http://localhost:3000** 에 접속합니다. **서울특별시 → 종로구**를 선택하면 합성 시연 기관을 확인할 수 있습니다. API 키나 `.env` 편집, Node.js·PostgreSQL 별도 설치는 필요 없습니다.

**[처음 설치하는 사람을 위한 전체 안내 →](docs/getting-started.md)**

Docker 설치·소스 다운로드·터미널 열기부터 정상 결과, 종료·재실행, 포트 충돌 해결까지 운영체제별로 설명했습니다.

현재 저장소는 비공개이므로 소스를 받으려면 GitHub 접근 권한이 필요합니다. 시연 모드의 기관은 가상이며 GPS·실제 전화·내비는 제공하지 않습니다. 실제 데이터 연결은 [API 설정 안내](docs/getting-started.md#2-실제-공공데이터로-실행하기)를 따릅니다.

## 기술 스택

| 구분 | 기술 | 역할 |
|---|---|---|
| 웹 화면 | React 19, TypeScript, Vite | 화면 구성·상태 관리·독립 웹 빌드 |
| 독립 서버 | Node.js 24 | 웹 파일과 API 제공 |
| 데이터베이스 | PostgreSQL 17 | 기관정보·수집 이력·조회 스냅샷 저장 |
| 데이터·경로 | 국립중앙의료원 공공데이터, 카카오 API·SDK | 의료기관 정보 조회, 자동차 경로·내비 연결 |
| Android | Capacitor | 웹 화면을 활용한 시험 앱 |
| 실행·검증 | Docker Compose, GitHub Actions | 환경 재현, 자동 테스트·빌드 |

## 시스템 구조

공개 웹은 Netlify 주소에서 접속합니다. Android APK는 기존 웹 서버의 API를 사용합니다. 독립 시연은 Docker로 웹과 PostgreSQL을 실행합니다.

```mermaid
flowchart LR
    subgraph Public["공개 시연"]
        WEB["웹 브라우저"] --> NET["Netlify 공개 주소"]
        NET --> SITE["기존 웹 서버 · Cloudflare Workers"]
        APK["Android APK"] --> SITE
        SITE --> API["국립중앙의료원 공공데이터 API"]
    end
    subgraph Local["독립 실행과 재현"]
        PC["사용자 PC · GitHub Actions"] --> DOCKER["Docker Compose"]
        DOCKER --> APP["웹 화면 · Node.js API"]
        APP <--> DB[("PostgreSQL")]
    end
```

더 자세한 [아키텍처와 기술 선택](docs/architecture.md), [데이터 수집·정제·SQL 파이프라인](docs/data-pipeline.md#데이터-파이프라인), [CI/CD 파이프라인](docs/deployment.md#공개-웹-시연과-cicd)을 확인할 수 있습니다.

## 코드 구조

처음에는 **화면 → 데이터 처리 → 서버·DB** 순서로 읽으면 됩니다.

```text
emergency-medical-routing/
├── app/                    웹 화면 — 메인·병원·약국·AED·이송·챗봇
├── lib/                    데이터 정제·검색·경로·챗봇 처리
├── portable/
│   ├── web/                독립 웹 실행 진입점
│   ├── server/             Node 서버·SQL 저장·조회
│   └── tests/              서버·DB 통합 테스트
├── mobile/                 Android 앱과 보존된 iOS 프로젝트
├── tests/                  기존 기능 자동 테스트
├── docs/                   설치·배포·설계·검증·보고서
├── worker/                 기존 사이트 호스팅 진입점
├── Dockerfile              앱 실행 이미지 생성
├── compose.demo.yaml       API 키 없이 한 명령으로 시연
├── compose.yaml            실제 데이터용 웹·DB 실행
└── .env.example            설정 예시 — 실제 비밀값 없음
```

전체 파일 목록의 요약입니다. 그 밖의 빌드 설정·공용 컴포넌트·리소스는 해당 기능을 수정할 때 확인하면 됩니다. DB 테이블부터 보고 싶다면 [schema.sql](portable/server/schema.sql), 서버 시작 과정은 [index.mjs](portable/server/index.mjs)를 여세요.

## 문서와 검증

| 문서 | 확인할 내용 |
|---|---|
| [설치·실행 가이드](docs/getting-started.md) | 준비물, Windows/macOS 명령, 설정, 실행 확인, 오류 해결, 테스트 |
| [공개 배포·백업·복구](docs/deployment.md) | 서버 배포, HTTPS, DB 백업과 복원 |
| [설계와 기술 선택](docs/architecture.md) | 구성 요소와 선택 근거 |
| [데이터 처리](docs/data-pipeline.md) | SQL 구조, 수집·정제·보존 정책 |
| [검증 결과](docs/verification.md) | 실행한 검사와 아직 확인하지 않은 범위 |
| [최종 기술보고서](docs/final-report.md) | 문제 정의, 구현 내용, 결과·한계, 개인 담당 작성란 |

GitHub Actions에서 테스트·타입 검사·웹 빌드·Docker 실행을 검사합니다. 공개 웹은 `main` 변경을 Netlify에서 자동 배포합니다. Docker·PostgreSQL 독립 실행본은 로컬과 CI에서 검증했습니다. [최근 확인한 Actions 검사 결과](https://github.com/ohhyun-creator/emergency-medical-routing/actions/runs/45008193363)를 볼 수 있습니다.

공공데이터의 누락·갱신 지연과 API 권한·할당량에 따라 조회 결과가 달라질 수 있습니다. 실제 비밀번호·API 키는 `.env` 또는 배포 서비스의 환경변수로 관리합니다.
