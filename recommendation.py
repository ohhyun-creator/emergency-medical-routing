"""Medical filtering and ranking, independent of API keys."""
from kakao_client import valid_number


def check_hospital(hospital, patient):
    reasons = []
    fields = [("emergency_beds", "응급실")]
    if patient.get("needs_icu"):
        fields.append(("icu_beds", "중환자실"))
    for field, label in fields:
        beds = hospital.get(field)
        if type(beds) is not int or beds < 0:
            reasons.append(f"{label} 병상 정보 미확인")
        elif beds == 0:
            reasons.append(f"{label} 가용 병상 부족")
    if patient.get("needs_surgery") and hospital.get("surgery_available") is not True:
        reasons.append("수술 가능 조건 미충족 또는 미확인")
    return reasons


def analyze_hospitals(hospitals, patient, get_travel_time):
    """Return all analyses and ranked candidates; ties retain input order."""
    analyses, results = [], []
    for hospital in hospitals:
        reasons = check_hospital(hospital, patient)
        travel = get_travel_time(patient, hospital)
        if travel is not None and not all(
            valid_number(travel.get(key)) and travel[key] >= 0
            for key in ("distance_km", "duration_min")
        ):
            travel = None
        analyses.append({"hospital": hospital, "reasons": reasons, "travel": travel})
        if not reasons and travel is not None:
            results.append({"name": hospital.get("name", "이름 미확인"), **travel})
    results.sort(key=lambda item: item["duration_min"])
    return analyses, results
