"""Synthetic providers for the local UI. Medical decisions stay in the engine."""

import copy

import hospital_recommendation
from kakao_eta import KakaoEtaClient
from medical_field_definitions import SEVERE_FIELDS, SEVERE_MESSAGE_FIELDS
from simulation_recommendations import REFERENCE_TIME, SyntheticMedicalClient, simulation_fixture


def run_ui_simulation(latitude, longitude, *, needs_icu=False, needs_surgery_resources=False,
                      needs_general_inpatient=False, selected_procedures=(), traffic_delay=False):
    """Use fictional observations and fixed scenario ETA, never real HTTP or keys.

    Position changes spatial candidate selection. ETA/distances are fixed mock
    scenario values, not calculated road routes from the input coordinates.
    """
    if type(traffic_delay) is not bool:
        raise ValueError("교통 지연 선택은 참/거짓이어야 합니다.")
    patient = hospital_recommendation.PatientRequirements(
        latitude, longitude, needs_icu=needs_icu, needs_surgery_resources=needs_surgery_resources,
        needs_general_inpatient=needs_general_inpatient, selected_procedures=selected_procedures)
    fixture = copy.deepcopy(simulation_fixture())
    # Fill ALL 28 items with explicitly fictional observations for UI exploration.
    # These assignments encode no disease-resource relationship or clinical rule.
    for hospital_index, row in enumerate(fixture["severe"]):
        for item_index, code in enumerate(SEVERE_FIELDS):
            row.setdefault(code, ("Y", "Y", "N", "정보미제공")[(hospital_index + item_index) % 4])
            if code + "Msg" in SEVERE_MESSAGE_FIELDS:
                row.setdefault(code + "Msg", "가상 조건: 상세 확인 필요")

    def run(delayed):
        provider = SyntheticMedicalClient(fixture["hospitals"], fixture["resources"], fixture["severe"])
        coordinates = {(float(row["wgs84Lon"]), float(row["wgs84Lat"])): (index, row["hpid"])
                       for index, row in enumerate(fixture["hospitals"])}

        def mock_transport(url, params, timeout):
            # No requests/urlopen/socket call: the Kakao-shaped response is local.
            index, hpid = coordinates[tuple(float(value) for value in params["destination"].split(","))]
            if hpid in fixture["failed_routes"]:
                raise OSError("가상 경로 조회 실패")
            duration = 1800 if delayed and hpid == "SIM_F" else fixture["durations"][hpid]
            return {"routes": [{"result_code": 0, "summary": {"duration": duration, "distance": 2000 + index * 500}}]}

        eta = KakaoEtaClient(mock_transport, clock=lambda: REFERENCE_TIME)
        eta.mode = "mock_kakao_response"
        return hospital_recommendation.recommend_nearby(
            patient, fixture["hospitals"], medical_client=provider, eta_client=eta,
            candidate_limit=20, recommendation_limit=5, now=REFERENCE_TIME, simulation=True)

    baseline = run(False)
    current = run(True) if traffic_delay else baseline
    return {"is_simulation": True, "traffic_delay": traffic_delay, "baseline": baseline, "current": current}
