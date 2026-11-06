"""Local Streamlit simulation. Uses only synthetic providers and the existing engine."""

from datetime import datetime, timedelta, timezone

import streamlit as st

from medical_field_definitions import COUNT_FIELDS, SEVERE_FIELDS
from simulation_recommendations import REFERENCE_TIME
from simulation_ui_data import run_ui_simulation


KST = timezone(timedelta(hours=9))
COUNT_LABELS = {key: label for key, label, _ in COUNT_FIELDS.values()}
CORE_RESOURCES = ("emergency_beds", "icu_beds", "operating_rooms", "general_inpatient_beds")
STATE_LABELS = {
    "valid": "양수 보고", "zero": "0 보고", "missing": "누락", "negative": "음수 보고",
    "invalid_format": "형식 오류", "unknown": "미확인", "fresh": "설정 기준 이내",
    "stale": "유효기간 초과", "available_reported": "Y · 가능 정보 보고",
    "unavailable_reported": "N · 불가 정보 보고", "confirmed": "데이터상 조건 확인",
    "not_met": "조건 미충족", "reported": "보고값", "source_time_checked": "원천 시각 확인",
}


def show_value(value):
    return "미제공" if value is None or value == "" else str(value)


def show_time(value):
    if not value:
        return "미확인 · 수집 시각으로 대체하지 않음"
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    except (ValueError, TypeError):
        return "시각 형식 미확인"


def resource_rows(hospital):
    block = hospital["medical_resources"]
    rows = []
    for key, item in block["items"].items():
        if key not in CORE_RESOURCES and not item.get("present"):
            continue
        rows.append({"자원": COUNT_LABELS.get(key, key), "원본 필드": item["source_field"],
                     "원본 보고값": show_value(item.get("raw")),
                     "유효 수량": "미확인" if item.get("effective_value") is None else str(item["effective_value"]),
                     "값 상태": STATE_LABELS.get(item["status"], item["status"])})
    baseline = block.get("baseline_capacity", {}).get("hvs38", {})
    rows.append({"자원": "일반 입원실 기준 수량 · 가용 수량 아님", "원본 필드": "hvs38",
                 "원본 보고값": show_value(baseline.get("raw")), "유효 수량": "추천 수량으로 사용하지 않음", "값 상태": "기준 수량"})
    return rows


def render_hospital(hospital, selected):
    label = hospital.get("name") or hospital["hospital_id"]
    with st.expander(f"{label} · {hospital['classification_label']}"):
        st.caption(f"가상 병원 ID: {hospital['hospital_id']} · 실제 환자 수용 및 수술 시행 여부는 미판정")
        for reason in hospital["reasons"]:
            text = " / ".join(detail["message"] for detail in reason["details"])
            st.write(f"• {reason['message']} {text}")
        if hospital.get("route_status") == "failed":
            st.error("가상 ETA 조회 실패: 모의 경로 응답을 받지 못했습니다. 다른 후보의 검색은 계속했습니다.")
        st.markdown("**가상 병상·수술실 보고값**")
        st.dataframe(resource_rows(hospital), hide_index=True, width="stretch")
        st.caption("응급실과 일반 입원실은 별개입니다. 수술실 양수는 특정 수술 가능이나 환자 수용을 뜻하지 않습니다.")
        st.markdown("**가상 중증질환·진료·시술 28개 항목**")
        st.dataframe([
            {"선택": "선택함" if code in selected else "", "항목": f"{code} · {item['label']}",
             "원본 보고값": show_value(item.get("raw")),
             "보고 상태 · 수용 미판정": STATE_LABELS.get(item.get("effective_state", "unknown"), "미확인"),
             "조건 메시지": show_value(item.get("message_raw")),
             "상세 조건": "수동 확인 필요" if item.get("requires_manual_review") else "별도 메시지 없음"}
            for code, item in hospital["severe_conditions"]["items"].items()
        ], hide_index=True, width="stretch")
        st.markdown("**가상 원천 갱신 시각과 API 수집 시각**")
        times = []
        for key, title in (("medical_resources", "의료자원"), ("severe_conditions", "중증질환 · 가상 원천 시각 부여")):
            timestamp = hospital[key]["timestamps"]
            times.append({"구분": title, "원천 갱신 시각": show_time(timestamp.get("source_updated_at")),
                          "API 수집 시각": show_time(timestamp.get("fetched_at")),
                          "원천 최신성": STATE_LABELS.get(timestamp["source_freshness"], "미확인")})
        st.dataframe(times, hide_index=True, width="stretch")
        st.caption("위 시각도 가상입니다. 중증질환의 가상 원천 시각은 시뮬레이션 분기 검증용이며 실제 API의 갱신 근거가 아닙니다.")
        if hospital.get("eta"):
            st.caption(f"가상 ETA 생성 시각: {show_time(hospital['eta'].get('fetched_at_utc'))}")


def render_comparison(baseline, current):
    st.subheader("교통 지연 전후 순위 비교")
    before = {h["hospital_id"]: h for h in baseline["recommendations"]}
    after = {h["hospital_id"]: h for h in current["recommendations"]}
    before_routes = {h["hospital_id"]: h for h in baseline["recommendations"] + baseline["qualified_not_selected"]}
    after_routes = {h["hospital_id"]: h for h in current["recommendations"] + current["qualified_not_selected"]}
    ids = list(before) + [key for key in after if key not in before]
    rows = []
    for key in ids:
        old, new = before.get(key), after.get(key)
        hospital = new or old
        rows.append({"가상 병원": hospital["name"], "지연 전 순위": str(old["rank"]) if old else "TOP 5 밖",
                     "지연 후 순위": str(new["rank"]) if new else "TOP 5 밖",
                     "지연 전 가상 ETA": f"{before_routes[key]['eta']['duration_min']}분" if key in before_routes else "—",
                     "지연 후 가상 ETA": f"{after_routes[key]['eta']['duration_min']}분" if key in after_routes else "—"})
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch")
    else:
        st.info("비교할 데이터상 조건 확인 병원이 없습니다.")


def render_result(simulation):
    result = simulation["current"]
    patient = result["patient"]
    st.caption(f"실행한 출발 위치: {patient['latitude']:.6f}, {patient['longitude']:.6f} · 가상 평가 시각: {show_time(result['generated_at_utc'])}")
    chosen = [name for key, name in (("needs_icu", "ICU"), ("needs_surgery_resources", "수술실 자원"), ("needs_general_inpatient", "일반 입원실")) if patient[key]]
    st.caption("실행 조건: 응급실 일반병상 + " + (", ".join(chosen) if chosen else "추가 자원 없음") + f" · 선택 시술 {len(patient['selected_procedures'])}개")
    metrics = st.columns(4)
    for column, title, count in zip(metrics, ("검색한 가상 후보", "추천 TOP 5", "정보 미확인", "ETA 실패"),
                                    (result["search"]["candidate_count"], len(result["recommendations"]), len(result["unknown_information"]), len(result["eta_failures"]))):
        column.metric(title, f"{count}곳")
    st.subheader("가상 병원 TOP 5")
    if result["recommendations"]:
        st.dataframe([
            {"순위": h["rank"], "가상 병원": h["name"], "가상 ETA(분)": h["eta"]["duration_min"],
             "가상 도로거리(km)": h["eta"]["distance_km"], "직선거리(km)": round(h["straight_distance_km"], 2),
             "추천 근거": " / ".join(h["recommendation_reasons"])} for h in result["recommendations"]
        ], hide_index=True, width="stretch")
    else:
        st.info("추천 결과가 없습니다. 선택 조건과 아래 미확인·제외 사유를 확인하세요.")
        if result["search"]["candidate_count"] == 0:
            st.caption("가상 병원은 예시 위치 37.4, 127.1 주변에 있습니다. 기본 위치로 다시 실행해보세요.")
    if simulation["traffic_delay"]:
        render_comparison(simulation["baseline"], result)
    groups = (("추천 병원 상세", "recommendations"), ("조건 미충족", "unmet_conditions"),
              ("정보 미확인", "unknown_information"), ("ETA 실패", "eta_failures"))
    tabs = st.tabs([f"{title} ({len(result[key])})" for title, key in groups])
    for tab, (title, key) in zip(tabs, groups):
        with tab:
            if not result[key]:
                st.caption(f"{title}에 해당하는 가상 병원이 없습니다.")
            for hospital in result[key]:
                render_hospital(hospital, patient["selected_procedures"])


def main():
    st.set_page_config(page_title="GoldenTime119 · 로컬 시뮬레이션", page_icon="🚑", layout="wide")
    st.title("GoldenTime119")
    st.caption("실시간 병동 병상 현황 모니터링 앱 개발 · 추천 엔진 로컬 시뮬레이션")
    st.warning("시뮬레이션 전용: 모든 병원·병상·중증질환 보고값·ETA는 가상입니다. 실제 의료정보나 이송 판단에 사용하지 마세요.")
    st.caption("실제 의료·카카오 API와 인증키를 사용하지 않습니다. 출발 위치는 직선거리 후보 검색에 반영하며 ETA·도로거리는 고정된 가상 시나리오 값입니다.")
    with st.sidebar:
        st.header("가상 환자 조건")
        with st.form("simulation-inputs"):
            latitude = st.number_input("출발 위도", min_value=-90.0, max_value=90.0, value=37.4, format="%.6f", key="latitude")
            longitude = st.number_input("출발 경도", min_value=-180.0, max_value=180.0, value=127.1, format="%.6f", key="longitude")
            st.caption("가상 병원 예시 위치: 위도 37.4 / 경도 127.1")
            icu = st.checkbox("ICU 필요", value=True, key="needs_icu")
            surgery = st.checkbox("수술실 자원 필요", value=False, key="needs_surgery_resources")
            inpatient = st.checkbox("일반 입원실 필요", value=True, key="needs_general_inpatient")
            st.caption("응급실 일반병상 조건은 기본으로 검사합니다. 수술실 자원 선택은 특정 수술 가능 여부를 판정하지 않습니다.")
            procedures = st.multiselect("중증질환·진료·시술 항목 (선택)", list(SEVERE_FIELDS),
                format_func=lambda code: f"{code} · {SEVERE_FIELDS[code][0]}", key="selected_procedures")
            traffic = st.checkbox("가상 교통 지연 적용", key="traffic_delay")
            st.caption("제타병원의 가상 ETA를 6분 → 30분으로 변경합니다. 선택 조건에 따라 순위 변화가 없을 수 있습니다.")
            submitted = st.form_submit_button("추천 실행", type="primary")
        st.caption(f"고정 재현 시각: {show_time(REFERENCE_TIME.isoformat())}")
        st.caption("입력한 위치·조건은 이 로컬 세션에서 사용하며 별도 파일로 저장하지 않습니다.")
    if submitted:
        try:
            st.session_state["simulation_result"] = run_ui_simulation(latitude, longitude, needs_icu=icu,
                needs_surgery_resources=surgery, needs_general_inpatient=inpatient,
                selected_procedures=procedures, traffic_delay=traffic)
        except ValueError as error:
            st.session_state.pop("simulation_result", None)
            st.error(f"입력값을 확인하세요: {error}")
    if "simulation_result" in st.session_state:
        render_result(st.session_state["simulation_result"])
    else:
        st.info("왼쪽 조건을 선택하고 ‘추천 실행’을 누르세요. 기본 조건에서는 가상 병원 5곳을 비교할 수 있습니다.")


if __name__ == "__main__":
    main()
