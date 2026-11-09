"""Medical observation checks and ETA ranking, without diagnosis or acceptance.

No API client or credentials are created here. Callers inject medical and route
providers; the offline simulation injects synthetic records and Kakao JSON.
"""

import copy
from dataclasses import dataclass, fields
from datetime import datetime, timezone

from kakao_eta import EtaError, build_route_parameters, parse_eta_response
from medical_data import FreshnessPolicy, normalize_count, normalize_dataset, normalize_severe_value, normalize_timestamps
from medical_field_definitions import COUNT_FIELDS, SEVERE_FIELDS, SEVERE_MESSAGE_FIELDS
from nearby_medical_data import build_nearby_medical_data, evaluation_clock

CLASSIFICATION_LABELS = {"data_conditions_confirmed": "데이터상 조건 확인", "conditions_not_met": "조건 미충족", "information_unknown": "정보 미확인"}
RESOURCE_FIELDS = {key: (source, label) for source, (key, label, page) in COUNT_FIELDS.items()}


@dataclass(frozen=True)
class PatientRequirements:
    latitude: float
    longitude: float
    needs_icu: bool = False
    needs_surgery_resources: bool = False
    needs_general_inpatient: bool = False
    selected_procedures: tuple = ()
    needs_emergency_bed: bool = True

    def __post_init__(self):
        point = {"latitude": self.latitude, "longitude": self.longitude}
        build_route_parameters(point, point)
        for key in ("needs_icu", "needs_surgery_resources", "needs_general_inpatient", "needs_emergency_bed"):
            if type(getattr(self, key)) is not bool:
                raise ValueError("Resource requirements must be booleans")
        if not isinstance(self.selected_procedures, (tuple, list)):
            raise ValueError("selected_procedures must be a list of official codes")
        canonical = {key.lower(): key for key in SEVERE_FIELDS}
        selected = []
        for key in self.selected_procedures:
            if not isinstance(key, str) or key.lower() not in canonical:
                raise ValueError("Unknown severe-condition item")
            value = canonical[key.lower()]
            if value not in selected:
                selected.append(value)
        object.__setattr__(self, "selected_procedures", tuple(selected))

    @classmethod
    def from_dict(cls, value):
        if not isinstance(value, dict) or set(value) - {f.name for f in fields(cls)}:
            raise ValueError("Invalid patient fields")
        try:
            return cls(**value)
        except TypeError:
            raise ValueError("Patient latitude and longitude are required") from None

    def to_dict(self):
        return {f.name: list(self.selected_procedures) if f.name == "selected_procedures" else getattr(self, f.name) for f in fields(self)}


def _now(value):
    value = datetime.now(timezone.utc) if value is None else value
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Reference time must be timezone-aware")
    return value.astimezone(timezone.utc)


def _source_gate(block, hospital_id, *, severe, now, policy, simulation):
    cached = block.get("verification", {}).get("unknown_reasons", [])
    reasons = [r for r in cached if isinstance(r, str) and (r.startswith("api_") or r in ("region_unresolved", "unexpected_query_region", "filtered_query_not_returned"))]
    rows = block.get("raw_records", [])
    status = block.get("record_status")
    raw = rows[0] if isinstance(rows, list) and len(rows) == 1 and isinstance(rows[0], dict) else {}
    if status != "matched" or not raw:
        reasons.append("duplicate_hpid" if status == "duplicate" else "record_missing")
    elif raw.get("hpid") != hospital_id:
        reasons.append("source_identity_mismatch")
    source_field = None if severe else "hvidate"
    if severe and simulation:
        source_field = "_simulated_source_updated_at"
    times = normalize_timestamps(raw, now=now, policy=policy, source_updated_field=source_field)
    block["timestamps"] = times
    if times["source_freshness"] == "stale":
        reasons.append("source_stale")
    elif times["source_freshness"] != "fresh":
        reasons.append("source_time_" + times["source_time_status"])
    if times["collection_freshness"] == "stale":
        reasons.append("collection_stale")
    elif times["collection_time_status"] not in ("valid", "missing"):
        reasons.append("collection_time_" + times["collection_time_status"])
    reasons = list(dict.fromkeys(reasons))
    block["verification"] = {"status": "unknown" if reasons else "source_time_checked",
                             "label": "미확인" if reasons else "원천 시각 확인", "unknown_reasons": reasons}
    for item in block.get("items", {}).values():
        parsed = normalize_severe_value(item.get("raw"), present=item.get("present", False)) if severe else normalize_count(item.get("raw"), present=item.get("present", False))
        item_reasons = reasons.copy()
        if item.get("reason") == "field_conflict":
            item_reasons.append("field_conflict")
        valid = parsed["state"] != "unknown" if severe else parsed["status"] in ("valid", "zero")
        if not valid:
            item_reasons.append("value_" + str(parsed["reason"]))
        item.update(information_status="unknown" if item_reasons else "reported",
                    information_label="미확인" if item_reasons else "보고값", unknown_reasons=item_reasons)
        if severe:
            item["effective_state"] = parsed["state"] if not item_reasons else "unknown"
        else:
            item["effective_value"] = parsed["value"] if not item_reasons else None
    return reasons


def _reason_message(code):
    messages = {
        "source_stale": "원천 갱신 시각이 설정된 유효기간을 넘었습니다.",
        "source_time_missing": "원천 갱신 시각이 없습니다. API 수집 시각으로 대체하지 않았습니다.",
        "source_time_invalid_format": "원천 갱신 시각의 형식이 올바르지 않습니다.",
        "source_time_future": "원천 갱신 시각이 허용 범위를 넘어 미래입니다.",
        "collection_stale": "API 수집 자료가 설정된 유효기간을 넘었습니다.",
        "record_missing": "해당 병원의 의료정보 원본 행이 없습니다.",
        "filtered_query_not_returned": "시술 필터 조회에 포함되지 않았습니다. 진료 불가로 해석하지 않았습니다.",
        "duplicate_hpid": "중복 병원 ID의 원본 중 하나를 임의로 선택하지 않았습니다.",
        "field_conflict": "동일 필드의 원본 값이 충돌합니다.",
        "field_definition_unverified": "필드의 공식 정의가 확인되지 않았습니다.",
        "positive_reported_count": "요청한 자원의 최근 보고 수량이 양수입니다.",
        "zero_reported_count": "요청한 자원의 최근 보고 수량이 0입니다.",
        "condition_message_requires_review": "조건 메시지를 사람이 확인해야 합니다.",
        "condition_details_unknown": "가능연령 등 진료·시술의 상세 조건이 확인되지 않았습니다.",
        "procedure_reported_unavailable": "선택한 진료·시술에 불가 정보가 보고됐습니다.",
        "procedure_reported_possible": "선택한 진료·시술에 Y 정보가 보고됐습니다.",
        "procedure_not_provided": "선택한 진료·시술은 정보미제공 상태입니다.",
        "no_medical_requirements": "확인할 의료조건을 선택하지 않았습니다.",
    }
    if code in messages:
        return messages[code]
    if code.startswith("value_"):
        return "의료자원 값이 누락됐거나 음수·잘못된 형식으로 보고됐습니다. 원본 값은 보존했습니다."
    if code.startswith("api_"):
        return "의료정보 조회가 실패했거나 응답 전체를 확보하지 못했습니다."
    return "해당 정보의 신뢰 조건을 확인하지 못했습니다."


def _count_check(block, key, gate):
    source, label = RESOURCE_FIELDS[key]
    item = block.get("items", {}).get(key, {})
    parsed = normalize_count(item.get("raw"), present=item.get("present", False))
    reasons = gate.copy()
    if item.get("definition_status") != "verified_v13":
        reasons.append("field_definition_unverified")
    if item.get("reason") == "field_conflict":
        reasons.append("field_conflict")
    if parsed["status"] not in ("valid", "zero"):
        reasons.append("value_" + (parsed["reason"] or parsed["status"]))
    if reasons:
        status, message = "unknown", "값 또는 원천 갱신 시각을 확인할 수 없습니다."
    elif parsed["value"] == 0:
        status, message, reasons = "not_met", "최근 원천 보고값이 0입니다.", ["zero_reported_count"]
    else:
        status, message, reasons = "confirmed", "최근 원천 보고 수량이 양수입니다.", ["positive_reported_count"]
    if key == "operating_rooms":
        message += " 수술실 수량에 대한 확인이며 특정 수술 가능 여부는 판정하지 않았습니다."
    return {"requirement": key, "source_field": source, "label": label, "scope": "reported_resource_quantity",
            "status": status, "raw": parsed["raw"], "observed_value": parsed["value"],
            "usable_value": parsed["value"] if status != "unknown" else None,
            "reason_codes": list(dict.fromkeys(reasons)), "message": message}


def _procedure_check(block, code, gate):
    label = SEVERE_FIELDS[code][0]
    item = block.get("items", {}).get(code, {})
    parsed = normalize_severe_value(item.get("raw"), present=item.get("present", False))
    reasons = gate.copy()
    if item.get("definition_status") != "verified_v13":
        reasons.append("field_definition_unverified")
    if item.get("reason") == "field_conflict":
        reasons.append("field_conflict")
    if parsed["state"] == "unknown":
        reasons.append("procedure_" + parsed["reason"])
    if reasons:
        status, message = "unknown", "선택한 진료·시술의 보고값 또는 원천 갱신 시각이 미확인입니다."
    elif parsed["state"] == "unavailable_reported":
        status, message, reasons = "not_met", "선택한 진료·시술에 불가 정보가 보고됐습니다.", ["procedure_reported_unavailable"]
    elif code + "Msg" in SEVERE_MESSAGE_FIELDS or item.get("message_raw_fields") or item.get("requires_manual_review"):
        status = "unknown"
        reasons = ["condition_message_requires_review" if item.get("message_status") == "present" else "condition_details_unknown"]
        message = "조건 메시지 또는 가능연령 등의 상세 조건을 사람이 확인해야 합니다."
    else:
        status, message, reasons = "confirmed", "선택한 진료·시술에 Y 정보가 보고됐습니다. 실제 시행·수용 여부는 미판정입니다.", ["procedure_reported_possible"]
    return {"requirement": code, "source_field": code, "label": label, "scope": "reported_procedure_status",
            "status": status, "raw": parsed["raw"], "observed_state": parsed["state"],
            "message_raw": copy.deepcopy(item.get("message_raw")), "reason_codes": list(dict.fromkeys(reasons)), "message": message}


def classify_hospital(hospital, patient, *, now=None, policy=None, simulation=False, data_mode=None):
    patient = patient if isinstance(patient, PatientRequirements) else PatientRequirements.from_dict(patient)
    now, policy = _now(now), policy or FreshnessPolicy()
    result = copy.deepcopy(hospital)
    hpid = result.get("hospital_id")
    if not isinstance(hpid, str) or not hpid or hpid.strip() != hpid:
        raise ValueError("A valid hospital identifier is required")
    if type(simulation) is not bool or (simulation and (data_mode != "synthetic" or not hpid.startswith("SIM_"))):
        raise ValueError("Simulation requires explicit synthetic provenance and identifiers")
    # Raw source evidence is authoritative. Cached normalized values/messages may
    # have been generated earlier and must never contradict current raw records.
    old_resources, old_severe = result.get("medical_resources", {}), result.get("severe_conditions", {})
    canonical = normalize_dataset([{"hpid": hpid}], old_resources.get("raw_records", []), old_severe.get("raw_records", []), now=now, policy=policy)["hospitals"][0]
    for key, old in (("medical_resources", old_resources), ("severe_conditions", old_severe)):
        block = canonical[key]
        block["raw_records"] = copy.deepcopy(old.get("raw_records", []))
        block["verification"] = copy.deepcopy(old.get("verification", {}))
        if old.get("record_status") == "duplicate":
            block["record_status"] = "duplicate"
        result[key] = block
    resources, severe = result["medical_resources"], result["severe_conditions"]
    resource_gate = _source_gate(resources, hpid, severe=False, now=now, policy=policy, simulation=simulation)
    severe_gate = _source_gate(severe, hpid, severe=True, now=now, policy=policy, simulation=simulation)
    checks = []
    for enabled, key in [(patient.needs_emergency_bed, "emergency_beds"), (patient.needs_icu, "icu_beds"),
                         (patient.needs_surgery_resources, "operating_rooms"), (patient.needs_general_inpatient, "general_inpatient_beds")]:
        if enabled:
            checks.append(_count_check(resources, key, resource_gate))
    checks.extend(_procedure_check(severe, code, severe_gate) for code in patient.selected_procedures)
    if not checks:
        checks.append({"requirement": None, "label": "확인 항목", "status": "unknown", "reason_codes": ["no_medical_requirements"], "message": "선택한 의료조건이 없습니다."})
    for check in checks:
        check["reason_details"] = [{"code": code, "message": _reason_message(code)} for code in check["reason_codes"]]
    if any(check["status"] == "not_met" for check in checks):
        classification = "conditions_not_met"
    elif any(check["status"] == "unknown" for check in checks):
        classification = "information_unknown"
    else:
        classification = "data_conditions_confirmed"
    result.update(classification=classification, classification_label=CLASSIFICATION_LABELS[classification], checks=checks,
                  recommendation_reasons=[f"{c['label']}: {c['message']}" for c in checks if c["status"] == "confirmed"],
                  reasons=[{"requirement": c["requirement"], "status": c["status"], "codes": c["reason_codes"], "details": c["reason_details"], "message": c["message"]} for c in checks],
                  evaluated_at_utc=now.isoformat(), acceptance_status="not_assessed", surgery_availability="not_assessed",
                  data_kind="synthetic" if simulation else "medical_observations")
    return result


def _limit(value):
    if type(value) is not int or not 1 <= value <= 5:
        raise ValueError("Recommendation limit must be an integer from 1 to 5")


def recommend_from_nearby_data(nearby, patient, *, eta_client, recommendation_limit=5, now=None, policy=None, simulation=False, clock=None):
    _limit(recommendation_limit)
    read_time = evaluation_clock(now, clock)
    started, policy = read_time(), policy or FreshnessPolicy()
    patient = patient if isinstance(patient, PatientRequirements) else PatientRequirements.from_dict(patient)
    if (nearby.get("data_mode") == "synthetic") != simulation:
        raise ValueError("Synthetic data requires explicit simulation mode and cannot mix with real data")
    position = {"latitude": patient.latitude, "longitude": patient.longitude}
    if nearby.get("position") != position:
        raise ValueError("Nearby search position does not match patient position")
    candidates = nearby.get("candidates", [])
    if not isinstance(candidates, list):
        raise ValueError("Candidates must be an array")
    indexed, invalid = {}, []
    for index, hospital in enumerate(candidates):
        hpid = hospital.get("hospital_id") if isinstance(hospital, dict) else None
        if not isinstance(hpid, str) or not hpid or hpid.strip() != hpid:
            invalid.append({"index": index, "reason": "invalid_hpid", "raw": copy.deepcopy(hospital)})
        else:
            indexed.setdefault(hpid, []).append(hospital)
    duplicates = {key: copy.deepcopy(rows) for key, rows in indexed.items() if len(rows) > 1}
    unique = [rows[0] for rows in indexed.values() if len(rows) == 1]
    validation = copy.deepcopy(nearby.get("validation", {}))
    validation["recommendation_candidates"] = {"duplicate_ids": sorted(duplicates), "duplicate_records": duplicates, "invalid_records": invalid}
    routes = {}
    # Each unique hospital gets at most one route attempt. Reclassify ALL rows
    # after those requests, so elapsed time cannot leave stale positives ranked.
    # A previously future observation may become valid while another route runs;
    # bounded extra rounds allow that candidate a route without retrying failures.
    while True:
        evaluated_at = read_time()
        evaluated_rows = [classify_hospital(hospital, patient, now=evaluated_at, policy=policy, simulation=simulation,
                                          data_mode=nearby.get("data_mode")) for hospital in unique]
        pending = [h for h in evaluated_rows if h["classification"] == "data_conditions_confirmed" and h["hospital_id"] not in routes]
        if not pending:
            break
        for evaluated in pending:
            try:
                eta = eta_client.get_eta(position.copy(), copy.deepcopy(evaluated))
                if not isinstance(eta, dict):
                    raise EtaError("invalid_response")
                checked = parse_eta_response({"routes": [{"result_code": 0, "summary": {"duration": eta.get("duration_seconds"), "distance": eta.get("distance_m")}}]})
                checked["fetched_at_utc"] = eta.get("fetched_at_utc")
                routes[evaluated["hospital_id"]] = {"eta": checked, "route_status": "success"}
            except Exception as error:
                code = str(error) if isinstance(error, EtaError) and str(error) in ("transport_error", "invalid_response", "route_unavailable", "invalid_summary") else "eta_query_failed"
                routes[evaluated["hospital_id"]] = {"eta": None, "route_status": "failed", "route_failure_reason": code}
    groups = {"recommendations": [], "unmet_conditions": [], "unknown_information": [], "eta_failures": [], "qualified_not_selected": []}
    successful, qualified = [], 0
    for evaluated in evaluated_rows:
        route = routes.get(evaluated["hospital_id"])
        if route:
            evaluated.update(copy.deepcopy(route))
        state = evaluated["classification"]
        if state != "data_conditions_confirmed":
            groups["unmet_conditions" if state == "conditions_not_met" else "unknown_information"].append(evaluated)
        else:
            qualified += 1
            if route["route_status"] == "success":
                successful.append(evaluated)
            else:
                groups["eta_failures"].append(evaluated)
    successful.sort(key=lambda h: (h["eta"]["duration_seconds"], h["eta"]["distance_m"], h["hospital_id"]))
    groups["recommendations"] = successful[:recommendation_limit]
    for rank, hospital in enumerate(groups["recommendations"], 1):
        hospital["rank"] = rank
    groups["qualified_not_selected"] = successful[recommendation_limit:]
    for hospital in groups["qualified_not_selected"]:
        hospital["selection_reason"] = "outside_top_limit"
    mode = getattr(eta_client, "mode", "injected_eta_provider")
    timing = copy.deepcopy(nearby.get("timing", {}))
    timing.setdefault("request_started_at_utc", started.isoformat())
    timing.update(recommendation_started_at_utc=started.isoformat(), final_evaluated_at_utc=evaluated_at.isoformat(),
                  evaluation_mode="fixed" if now is not None else "live_clock")
    return {"schema_version": "recommendations-1.0", "generated_at_utc": evaluated_at.isoformat(), "patient": patient.to_dict(), "timing": timing,
            "data_context": {"is_simulation": simulation, "medical_mode": nearby.get("data_mode"), "eta_mode": mode if isinstance(mode, str) else "injected_eta_provider"},
            "acceptance_status": "not_assessed", "ranking_type": "confirmed_data_then_car_eta",
            "result_status": "recommendations_available" if groups["recommendations"] else "no_confirmed_route",
            "candidate_limit": nearby.get("candidate_limit"), "recommendation_limit": recommendation_limit,
            "search": {key: copy.deepcopy(nearby.get(key)) for key in ("position", "input_count", "candidate_count", "search_radius_km", "search_radii_km")},
            "policy": {"max_age_seconds": policy.max_age_seconds, "max_future_skew_seconds": policy.max_future_skew_seconds, "source_timezone_assumption": str(policy.source_timezone)},
            "counts": {"evaluated": len(unique), "quarantined_candidates": len(candidates) - len(unique), "data_conditions_confirmed": qualified, "eta_attempted": len(routes),
                       **{key: len(value) for key, value in groups.items()}},
            "medical_queries": copy.deepcopy(nearby.get("queries", [])), "validation": validation,
            "notice": "보고된 요청 자원·시술 조건과 자동차 ETA를 비교한 결과이며 실제 수술·진료 시행이나 환자 수용을 확정하지 않습니다.",
            **groups}


def recommend_nearby(patient, hospitals, *, medical_client, eta_client, candidate_limit=20, recommendation_limit=5,
                     search_radii_km=(20, 50, 100), region_overrides=None, now=None, policy=None, simulation=False, clock=None):
    _limit(recommendation_limit)
    if type(simulation) is not bool or (getattr(medical_client, "mode", None) == "synthetic") != simulation:
        raise ValueError("Medical provider provenance does not match simulation mode")
    patient = patient if isinstance(patient, PatientRequirements) else PatientRequirements.from_dict(patient)
    policy = policy or FreshnessPolicy()
    read_time = evaluation_clock(now, clock)
    nearby = build_nearby_medical_data(hospitals, patient.latitude, patient.longitude, client=medical_client,
                candidate_limit=candidate_limit, final_limit=recommendation_limit, search_radii_km=search_radii_km,
                region_overrides=region_overrides, now=now, policy=policy, clock=read_time)
    return recommend_from_nearby_data(nearby, patient, eta_client=eta_client, recommendation_limit=recommendation_limit,
                                      now=now, policy=policy, simulation=simulation, clock=read_time)
