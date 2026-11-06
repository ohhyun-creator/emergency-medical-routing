# GoldenTime119 로컬 시뮬레이션

공식 과제명: 실시간 병동 병상 현황 모니터링 앱 개발

## Windows PowerShell에서 실행

프로젝트 폴더를 연 VS Code 터미널에서 실행한다. 검증 환경은 Python 3.12.14와 Streamlit 1.67.0이다.

가상환경이 없다면 Python 3.12 설치 환경에서 한 번 생성하고 패키지를 설치한다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-streamlit.txt
```

```powershell
.\.venv\Scripts\python.exe -m streamlit run .\streamlit_app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

접속 주소는 `http://127.0.0.1:8501`이다. 이미 실행 중이면 중복 실행하지 않고 접속한다. 직접 실행한 서버는 터미널에서 Ctrl+C로 종료한다. 패키지 설치에는 패키지 저장소 연결이 필요하지만 시뮬레이션에는 실제 의료·카카오 API나 인증키가 필요하지 않다.

## 확인할 기능

기본 출발 위치는 37.4, 127.1이며 가상 병원도 이 주변에 배치되어 있다. 위치는 직선거리 후보 검색에 반영된다. ETA와 도로거리는 실제 경로 계산 결과가 아닌 고정된 가상 시나리오 값이다.

위치·ICU·수술실 자원·일반 입원실·중증질환 28개 항목을 선택하고 추천 실행을 누른다. 응급실 일반병상 조건은 기본 적용한다. 조건을 바꾸면 다시 실행해야 한다.

기본 조건에서 가상 제타병원이 1위다. 교통 지연을 적용하면 해당 병원의 ETA가 6분에서 30분으로 바뀌어 베타병원이 1위가 된다. 선택한 조건에 따라 순위 변화가 없거나 추천이 없을 수 있다.

추천 병원, 조건 미충족, 정보 미확인, ETA 실패를 별도 영역에서 확인한다. 상세 화면은 원본 보고값과 유효 수량, 일반 입원실과 기준 수량, 중증질환 보고값과 조건 메시지를 구분한다. 원천 갱신·API 수집·평가 시각은 구분해 표시한다.

모든 병원·병상·시술 보고값·ETA·시각은 가상이다. 고정 재현 시각은 2026-11-05 12:00 KST이며 현재 실제 의료정보의 최신성을 뜻하지 않는다. 가상 중증질환 원천 시각은 분기 검증용이다. 양수나 Y로 실제 환자 수용·수술 가능을 확정하지 않는다.

## 구성과 테스트

`streamlit_app.py`는 입력·표시를 담당하고 `simulation_ui_data.py`는 가상 제공자를 구성한다. 의료조건 판정·검색·순위는 기존 `hospital_recommendation.recommend_nearby`를 호출한다. 기존 추천 엔진이나 병원 JSON을 복제·수정하지 않는다. 위치·조건은 로컬 세션 메모리에 두며 별도 결과 파일을 저장하지 않는다.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Streamlit이 없는 Python에서는 화면 테스트 5개가 생략되므로 위 가상환경을 사용한다. 화면 테스트는 Streamlit AppTest로 버튼·입력·순위·빈 결과·제외 영역을 검사하고 실제 HTTP 제공자를 차단한다. Windows 테스트 도구의 내부 루프백 통신은 허용한다. 브라우저 육안 검사는 자동화 도구의 URL 확인 제한으로 완료하지 못했으며, AppTest와 로컬 HTTP 응답으로 실행을 검증했다.

`.venv`, 환경파일, 캐시, 실행 결과와 API 키는 커밋 대상이 아니다.
