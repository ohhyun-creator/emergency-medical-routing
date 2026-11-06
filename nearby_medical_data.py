"""Nationwide coordinate search plus regional medical data joining.

Default CLI mode reads local snapshots. It does not query routes, diagnose,
rank medical suitability or assert hospital acceptance.
"""

import argparse
import copy
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from hospital_search import find_nearby_hospitals, hospital_records, resolve_region
from medical_data import FreshnessPolicy, normalize_dataset
from regional_medical_api import MedicalApiClient, MedicalApiError, validate_region

BASE_DIR = Path(__file__).resolve().parent
SAFE_QUERY_ERRORS = {
    "transport_error", "invalid_xml", "invalid_response", "api_error", "incomplete_response",
    "page_limit", "pagination_mismatch", "invalid_total_count", "changing_total_count", "missing_credentials",
    "missing_total_count", "missing_page_number", "duplicate_xml_fields",
    "sm_type_required",
}


def evaluation_clock(now=None, clock=None):
    """Explicit now freezes evaluation; otherwise read UTC at each boundary."""
    if clock is not None and not callable(clock):
        raise ValueError("clock must be callable")
    def read():
        value = now if now is not None else (clock() if clock else datetime.now(timezone.utc))
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Evaluation time must be timezone-aware")
        return value.astimezone(timezone.utc)
    return read


class LocalMedicalDataClient:
    """Route existing snapshots by base hpid, without inventing collection times."""
    mode = "local_snapshot"

    def __init__(self, hospitals, resources, severe_conditions, *, region_overrides=None):
        if not isinstance(resources, list) or not isinstance(severe_conditions, list):
            raise ValueError("Medical snapshots must be JSON arrays")
        if region_overrides is not None and not isinstance(region_overrides, dict):
            raise ValueError("Region overrides must be an object")
        overrides = region_overrides or {}
        groups = {}
        for row in hospital_records(hospitals):
            if isinstance(row, dict) and isinstance(row.get("hpid"), str) and row["hpid"] and row["hpid"].strip() == row["hpid"]:
                groups.setdefault(row["hpid"], []).append(row)
        self._regions = {}
        for hpid, rows in groups.items():
            if len(rows) == 1:
                self._regions[hpid] = validate_region(overrides[hpid]) if hpid in overrides else resolve_region(rows[0].get("dutyAddr"))
        self._rows = {"resources": copy.deepcopy(resources), "severe": copy.deepcopy(severe_conditions)}
        self.validation = {kind + "_unassigned_records": [copy.deepcopy(row) for row in records
                           if self._row_region(row) is None]
                           for kind, records in self._rows.items()}

    def _row_region(self, row):
        hpid = row.get("hpid") if isinstance(row, dict) else None
        if not isinstance(hpid, str) or not hpid or hpid.strip() != hpid:
            return None
        return self._regions.get(hpid)

    def _fetch(self, kind, region):
        return [copy.deepcopy(row) for row in self._rows[kind] if self._row_region(row) == region]

    def fetch_resources(self, region):
        return self._fetch("resources", region)

    def fetch_severe(self, region):
        return self._fetch("severe", region)


def _information_status(block, query, region, origins, *, severe):
    reasons = []
    if region is None:
        reasons.append("region_unresolved")
    elif query["status"] != "success":
        reasons.append("api_" + query["reason"])
    if origins and region is not None and (region["stage1"], region["stage2"]) not in origins:
        reasons.append("unexpected_query_region")
    status = block["record_status"]
    if status == "missing":
        reasons.append("record_missing")
        if query and query.get("scope") == "procedure_filtered":
            reasons.append("filtered_query_not_returned")
    elif status == "duplicate":
        reasons.append("duplicate_hpid")
    else:
        times = block["timestamps"]
        if times["source_freshness"] == "stale":
            reasons.append("source_stale")
        elif times["source_freshness"] != "fresh":
            reasons.append("source_time_" + times["source_time_status"])
        if times["collection_freshness"] == "stale":
            reasons.append("collection_stale")
        elif times["collection_time_status"] not in ("valid", "missing"):
            reasons.append("collection_time_" + times["collection_time_status"])
    block["verification"] = {"status": "unknown" if reasons else "source_time_checked",
                             "label": "미확인" if reasons else "원천 시각 확인", "unknown_reasons": reasons}
    for item in block["items"].values():
        item_reasons = reasons.copy()
        valid = item["state"] != "unknown" if severe else item["status"] in ("valid", "zero")
        if not valid:
            item_reasons.append("value_" + (item["reason"] or "unknown"))
        item["information_status"] = "unknown" if item_reasons else "reported"
        item["information_label"] = "미확인" if item_reasons else "보고값"
        item["unknown_reasons"] = item_reasons
        if severe:
            item["effective_state"] = item["state"] if not item_reasons else "unknown"
        else:
            item["effective_value"] = item["value"] if not item_reasons else None


def build_nearby_medical_data(hospitals, latitude, longitude, *, client, search_radii_km=(20, 50, 100),
                             candidate_limit=20, final_limit=5, region_overrides=None, now=None, policy=None, clock=None):
    read_time = evaluation_clock(now, clock)
    started = read_time()
    policy = policy or FreshnessPolicy()
    search = find_nearby_hospitals(hospitals, latitude, longitude, search_radii_km=search_radii_km,
                                    candidate_limit=candidate_limit, final_limit=final_limit,
                                    region_overrides=region_overrides)
    source_rows = {"resources": [], "severe": []}
    provenance = {"resources": {}, "severe": {}}
    queries, query_map = [], {}
    for region in search["regions"]:
        region_key = (region["stage1"], region["stage2"])
        for kind, method in [("resources", client.fetch_resources), ("severe", client.fetch_severe)]:
            query_started = read_time()
            reason, status = None, "success"
            try:
                records = method(copy.deepcopy(region))
                if not isinstance(records, list):
                    raise MedicalApiError("invalid_response")
            except MedicalApiError as error:
                status = "failed"
                reason = error.code if error.code in SAFE_QUERY_ERRORS else "query_failed"
                records = error.partial_records if isinstance(error.partial_records, list) else []
            except Exception:
                status, reason, records = "failed", "query_failed", []
            records = copy.deepcopy(records)
            source_rows[kind].extend(records)
            for row in records:
                if isinstance(row, dict) and isinstance(row.get("hpid"), str):
                    provenance[kind].setdefault(row["hpid"], set()).add(region_key)
            query = {"region": region.copy(), "source": kind, "status": status, "reason": reason, "row_count": len(records)}
            query.update(started_at_utc=query_started.isoformat(), completed_at_utc=read_time().isoformat())
            sm_type = getattr(client, "severe_sm_type", None)
            if kind == "severe" and type(sm_type) is int:
                query.update(scope="procedure_filtered", sm_type=sm_type)
            queries.append(query)
            query_map[(region_key, kind)] = query
    collected = read_time()
    normalized = normalize_dataset([h["base_record"] for h in search["candidates"]], source_rows["resources"],
                                   source_rows["severe"], now=collected, policy=policy)
    medical_map = {h["hospital_id"]: h for h in normalized["hospitals"]}
    candidates = []
    for candidate in search["candidates"]:
        hospital = medical_map[candidate["hospital_id"]]
        region = candidate["region"]
        hospital.update(straight_distance_km=candidate["straight_distance_km"], region=region, region_source=candidate["region_source"])
        for kind, key in [("resources", "medical_resources"), ("severe", "severe_conditions")]:
            query = query_map[((region["stage1"], region["stage2"]), kind)] if region else None
            _information_status(hospital[key], query, region, provenance[kind].get(hospital["hospital_id"], set()), severe=kind == "severe")
        candidates.append(hospital)
    mode = getattr(client, "mode", "injected_client")
    provider_validation = getattr(client, "validation", {})
    return {"schema_version": "nearby-medical-1.0", "generated_at_utc": normalized["generated_at_utc"],
            "timing": {"request_started_at_utc": started.isoformat(), "medical_collection_completed_at_utc": collected.isoformat(),
                       "final_evaluated_at_utc": collected.isoformat(), "evaluation_mode": "fixed" if now is not None else "live_clock"},
            "position": search["position"], "input_count": search["input_count"], "candidate_count": len(candidates),
            "candidate_limit": candidate_limit, "final_limit": final_limit, "search_radius_km": search["search_radius_km"],
            "search_radii_km": search["search_radii_km"], "selection_type": "straight_distance_candidates",
            "ranking_status": "not_implemented", "acceptance_status": "not_assessed",
            "data_mode": mode if isinstance(mode, str) else "injected_client", "policy": normalized["policy"],
            "candidates": candidates, "queries": queries,
            "validation": {"search": search["validation"], "medical": normalized["validation"],
                           "provider": provider_validation if isinstance(provider_validation, dict) else {}}}


def _load_json(path):
    if path.suffix.lower() != ".json":
        raise ValueError("Input must be .json")
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--latitude", required=True, type=float)
    parser.add_argument("--longitude", required=True, type=float)
    parser.add_argument("--hospitals", type=Path, default=BASE_DIR / "hospital_api_nationwide.json")
    parser.add_argument("--resources", type=Path, default=BASE_DIR / "emergency_beds_sample.json")
    parser.add_argument("--severe", type=Path, default=BASE_DIR / "severe_conditions_sample.json")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--candidate-limit", type=int, default=20)
    parser.add_argument("--final-limit", type=int, default=5)
    parser.add_argument("--radii-km", type=float, nargs="+", default=[20, 50, 100])
    parser.add_argument("--max-age-minutes", type=float, default=60)
    parser.add_argument("--now", help="Timezone-aware ISO reference time")
    parser.add_argument("--region-overrides", type=Path, help="JSON object: hpid -> stage1/stage2")
    parser.add_argument("--live", action="store_true", help="Explicit live NMC queries using NMC_API_KEY from process environment; never loads .env")
    parser.add_argument("--sm-type", type=int, help="Explicit V13 severe procedure filter; omitted live severe queries fail closed")
    args = parser.parse_args(argv)
    try:
        if args.output.exists():
            raise FileExistsError("Output exists")
        if args.output.suffix.lower() != ".json":
            raise ValueError("Output must be a new .json file")
        hospitals = _load_json(args.hospitals)
        overrides = _load_json(args.region_overrides) if args.region_overrides else None
        if overrides is not None and not isinstance(overrides, dict):
            raise ValueError("Region overrides must be an object")
        policy = FreshnessPolicy(max_age_seconds=args.max_age_minutes * 60)
        now = datetime.fromisoformat(args.now.replace("Z", "+00:00")) if args.now else None
        client = MedicalApiClient(os.getenv("NMC_API_KEY"), severe_sm_type=args.sm_type) if args.live else LocalMedicalDataClient(
            hospitals, _load_json(args.resources), _load_json(args.severe), region_overrides=overrides)
        result = build_nearby_medical_data(hospitals, args.latitude, args.longitude, client=client,
                    search_radii_km=args.radii_km, candidate_limit=args.candidate_limit, final_limit=args.final_limit,
                    region_overrides=overrides, now=now, policy=policy)
        encoded = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(encoded + "\n")
    except (OSError, ValueError, MedicalApiError) as error:
        reason = error.code if isinstance(error, MedicalApiError) else type(error).__name__
        print(f"Nearby data failed: {reason}", file=sys.stderr)
        return 1
    print(f"Mode: {result['data_mode']}; candidates: {result['candidate_count']}; medical ranking: not implemented")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
