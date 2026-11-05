"""Deterministic synthetic recommendation scenarios. No real hospitals or APIs."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from hospital_recommendation import PatientRequirements, recommend_nearby
from kakao_eta import KakaoEtaClient
from nearby_medical_data import LocalMedicalDataClient
from regional_medical_api import MedicalApiError

REFERENCE_TIME = datetime(2026, 11, 5, 3, tzinfo=timezone.utc)
SCENARIOS = ("baseline", "icu_not_required", "surgery_resources", "severe_item", "conditional_message",
             "no_qualified", "medical_api_failure", "eta_api_failure", "traffic_delay")


def simulation_fixture():
    definitions = [
        ("SIM_A", "가상 알파병원", 600, {}), ("SIM_B", "가상 베타병원", 420, {}),
        ("SIM_C", "가상 감마병원", 720, {}), ("SIM_D", "가상 델타병원", 840, {"hvoc": "0"}),
        ("SIM_E", "가상 엡실론병원", 540, {}), ("SIM_F", "가상 제타병원", 360, {}),
        ("SIM_ROUTE_FAIL", "가상 경로실패병원", 300, {}),
        ("SIM_ZERO_ER", "가상 응급실0병원", 180, {"hvec": "0"}),
        ("SIM_ZERO_ICU", "가상 ICU0병원", 240, {"hvicc": "0"}),
        ("SIM_ZERO_WARD", "가상 입원실0병원", 200, {"hvgc": "0"}),
        ("SIM_MISSING_ICU", "가상 ICU누락병원", 210, {"hvicc": None}),
        ("SIM_STALE", "가상 갱신지연병원", 220, {"hvidate": "20261102120000"}),
        ("SIM_NO_UPDATE", "가상 갱신시각없음병원", 230, {"hvidate": None}),
        ("SIM_MISSING_WARD", "가상 입원실누락병원", 250, {"hvgc": None}),
        ("SIM_NEGATIVE_ICU", "가상 ICU음수병원", 260, {"hvicc": "-1"}),
    ]
    bases, resources, severe, durations = [], [], [], {}
    for index, (hpid, name, duration, overrides) in enumerate(definitions):
        bases.append({"hpid": hpid, "dutyName": name, "dutyAddr": "경기도 성남시 분당구 가상로 1",
                      "dutyTel3": "SIMULATED", "wgs84Lat": str(37.4 + index * .001), "wgs84Lon": "127.1"})
        resources.append({"hpid": hpid, "hvec": "3", "hvicc": "2", "hvoc": "1", "hvgc": "8", "hvs38": "100",
                          "hvidate": "20261105115959", "_fetched_at_utc": REFERENCE_TIME.isoformat(), **overrides})
        severe.append({"hpid": hpid, "MKioskTy1": "N" if hpid == "SIM_B" else "정보미제공" if hpid == "SIM_E" else "Y",
                       "MKioskTy10": "Y", "MKioskTy10Msg": "10kg 이상 (가상 조건)",
                       "_simulated_source_updated_at": REFERENCE_TIME.isoformat(), "_fetched_at_utc": REFERENCE_TIME.isoformat()})
        durations[hpid] = duration
    return {"hospitals": bases, "resources": resources, "severe": severe, "durations": durations,
            "patient": {"latitude": 37.4, "longitude": 127.1, "needs_icu": True, "needs_general_inpatient": True},
            "failed_routes": {"SIM_ROUTE_FAIL"}}


class SyntheticMedicalClient(LocalMedicalDataClient):
    mode = "synthetic"


def run_scenario(name="baseline"):
    if name not in SCENARIOS:
        raise ValueError("Unknown simulation scenario")
    fixture = simulation_fixture()
    if name == "icu_not_required":
        fixture["patient"]["needs_icu"] = False
    elif name == "surgery_resources":
        fixture["patient"]["needs_surgery_resources"] = True
    elif name in ("severe_item", "conditional_message"):
        fixture["patient"]["selected_procedures"] = ["MKioskTy1" if name == "severe_item" else "MKioskTy10"]
    elif name == "no_qualified":
        for row in fixture["resources"]:
            row["hvec"] = "0"
    elif name == "eta_api_failure":
        fixture["failed_routes"] = set(fixture["durations"])
    elif name == "traffic_delay":
        fixture["durations"]["SIM_F"] = 1800
    client = SyntheticMedicalClient(fixture["hospitals"], fixture["resources"], fixture["severe"])
    if name == "medical_api_failure":
        def fail_resources(region):
            raise MedicalApiError("transport_error")
        client.fetch_resources = fail_resources
    lookup = {(float(row["wgs84Lon"]), float(row["wgs84Lat"])): row["hpid"] for row in fixture["hospitals"]}
    def transport(url, params, timeout):
        coordinates = tuple(float(n) for n in params["destination"].split(","))
        hpid = lookup[coordinates]
        if hpid in fixture["failed_routes"]:
            raise OSError("simulated route failure")
        index = next(i for i, row in enumerate(fixture["hospitals"]) if row["hpid"] == hpid)
        return {"routes": [{"result_code": 0, "summary": {"duration": fixture["durations"][hpid], "distance": 2000 + index * 500}}]}
    eta = KakaoEtaClient(transport, clock=lambda: REFERENCE_TIME)
    eta.mode = "mock_kakao_response"
    result = recommend_nearby(PatientRequirements.from_dict(fixture["patient"]), fixture["hospitals"],
                medical_client=client, eta_client=eta, candidate_limit=20, recommendation_limit=5,
                now=REFERENCE_TIME, simulation=True)
    result["simulation_scenario"] = name
    return result


def run_simulation():
    baseline, summaries = None, []
    for name in SCENARIOS:
        result = run_scenario(name)
        if name == "baseline":
            baseline = result
        summaries.append({"scenario": name, "counts": result["counts"],
                          "top_hospital_ids": [h["hospital_id"] for h in result["recommendations"]]})
    return {"is_simulation": True, "data_description": "가상 병원·가상 환자·모의 교통 응답입니다. 실제 의료정보가 아닙니다.",
            "reference_time_utc": REFERENCE_TIME.isoformat(), "baseline": baseline, "scenario_summaries": summaries}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New .json file; never overwrite")
    args = parser.parse_args(argv)
    try:
        if args.output.exists():
            raise FileExistsError("Output already exists")
        if args.output.suffix.lower() != ".json":
            raise ValueError("Output must be .json")
        result = run_simulation()
        encoded = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(encoded + "\n")
    except (OSError, ValueError) as error:
        print(f"Simulation failed: {type(error).__name__}", file=sys.stderr)
        return 1
    print("Synthetic simulation complete: 9 scenarios; no live API calls.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
