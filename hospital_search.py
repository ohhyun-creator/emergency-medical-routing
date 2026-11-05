"""Coordinate-first nationwide hospital candidate search, without network I/O."""

import copy
import math
import re


def resolve_region(address):
    """Parse address filters; never invent ambiguous administrative names.

    In particular V13 does not specify STAGE2 for Sejong. Callers can supply an
    explicit hpid -> region override after checking the provider's convention.
    """
    if not isinstance(address, str):
        return None
    parts = address.split()
    if len(parts) < 2 or not parts[0].endswith(("도", "특별시", "광역시", "특별자치시")):
        return None
    if not re.fullmatch(r"[가-힣0-9]+[시군구]", parts[1]):
        return None
    stage2 = parts[1]
    if stage2.endswith("시") and len(parts) > 2 and re.fullmatch(r"[가-힣0-9]+구", parts[2]):
        stage2 += " " + parts[2]
    return {"stage1": parts[0], "stage2": stage2}


def hospital_records(data):
    """Accept original arrays or the existing normalized JSON envelope."""
    if isinstance(data, dict) and isinstance(data.get("hospitals"), list):
        rows = []
        for hospital in data["hospitals"]:
            if isinstance(hospital, dict) and isinstance(hospital.get("raw_hospital_records"), list):
                rows.extend(copy.deepcopy(hospital["raw_hospital_records"]))
            else:
                rows.append(copy.deepcopy(hospital))
        return rows
    if not isinstance(data, list):
        raise ValueError("Expected raw hospital array or normalized hospitals envelope")
    return copy.deepcopy(data)


def _number(raw, lower, upper):
    if isinstance(raw, bool):
        raise ValueError("Boolean is not a coordinate")
    try:
        value = float(raw)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Invalid coordinate") from None
    if not math.isfinite(value) or not lower <= value <= upper:
        raise ValueError("Coordinate outside valid range")
    return value


def distance_km(lat1, lon1, lat2, lon2):
    lat1, lat2 = math.radians(lat1), math.radians(lat2)
    dlat, dlon = lat2 - lat1, math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6371.0088 * 2 * math.asin(min(1.0, math.sqrt(max(0.0, a))))


def find_nearby_hospitals(hospitals, latitude, longitude, *, search_radii_km=(20, 50, 100),
                          candidate_limit=20, final_limit=5, region_overrides=None):
    """Return straight-distance candidates, not medical recommendations.

    All source rows sharing a duplicate hpid are quarantined. Regions are derived
    AFTER spatial selection, so both sides of a district/province border survive.
    final_limit is configuration for a future ranking stage, not a truncation here.
    """
    latitude, longitude = _number(latitude, -90, 90), _number(longitude, -180, 180)
    if type(candidate_limit) is not int or type(final_limit) is not int or not 1 <= final_limit <= candidate_limit:
        raise ValueError("Require integer limits: 1 <= final_limit <= candidate_limit")
    if region_overrides is not None and not isinstance(region_overrides, dict):
        raise ValueError("Region overrides must be an object")
    radii = list(search_radii_km)
    if not radii or any(type(r) not in (int, float) or not math.isfinite(r) or r <= 0 for r in radii):
        raise ValueError("Search radii must be finite positive numbers")
    if any(a >= b for a, b in zip(radii, radii[1:])):
        raise ValueError("Search radii must be strictly increasing")
    rows = hospital_records(hospitals)
    groups, invalid = {}, []
    for index, row in enumerate(rows):
        hpid = row.get("hpid") if isinstance(row, dict) else None
        if not isinstance(hpid, str) or not hpid or hpid.strip() != hpid:
            invalid.append({"index": index, "reason": "invalid_hpid", "raw": row})
        else:
            groups.setdefault(hpid, []).append(row)
    duplicates = {hpid: records for hpid, records in groups.items() if len(records) > 1}
    invalid_coordinates, candidates = [], []
    for hpid, records in groups.items():
        if hpid in duplicates:
            continue
        row = records[0]
        try:
            lat, lon = _number(row.get("wgs84Lat"), -90, 90), _number(row.get("wgs84Lon"), -180, 180)
        except ValueError:
            invalid_coordinates.append({"hospital_id": hpid, "reason": "invalid_or_missing_coordinates", "raw": row})
            continue
        region = (region_overrides or {}).get(hpid)
        source = "override" if region is not None else "address_parsed"
        if region is not None:
            if not isinstance(region, dict) or any(not isinstance(region.get(k), str) or not region[k].strip() for k in ("stage1", "stage2")):
                raise ValueError("Region overrides require nonblank stage1/stage2 strings")
            region = {k: region[k].strip() for k in ("stage1", "stage2")}
        else:
            region = resolve_region(row.get("dutyAddr"))
        candidates.append({"hospital_id": hpid, "name": row.get("dutyName"), "latitude": lat, "longitude": lon,
                           "straight_distance_km": distance_km(latitude, longitude, lat, lon),
                           "region": region, "region_source": source if region else "unresolved",
                           "base_record": row})
    candidates.sort(key=lambda h: (h["straight_distance_km"], h["hospital_id"]))
    radius = radii[-1]
    for trial in radii:
        if sum(h["straight_distance_km"] <= trial for h in candidates) >= candidate_limit:
            radius = trial
            break
    nearby = [h for h in candidates if h["straight_distance_km"] <= radius][:candidate_limit]
    regions = sorted({(h["region"]["stage1"], h["region"]["stage2"]) for h in nearby if h["region"]})
    return {"position": {"latitude": latitude, "longitude": longitude}, "input_count": len(rows),
            "candidate_limit": candidate_limit, "final_limit": final_limit, "candidate_count": len(nearby),
            "search_radius_km": radius, "search_radii_km": radii, "selection_type": "straight_distance_candidates",
            "candidates": nearby, "regions": [{"stage1": a, "stage2": b} for a, b in regions],
            "validation": {"duplicate_ids": sorted(duplicates), "duplicate_records": duplicates,
                           "invalid_records": invalid, "invalid_coordinates": invalid_coordinates,
                           "unresolved_region_ids": [h["hospital_id"] for h in nearby if not h["region"]]}}
