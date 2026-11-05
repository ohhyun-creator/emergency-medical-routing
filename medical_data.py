"""Offline, loss-preserving medical data normalization. No I/O or credentials.

Reported resource quantities and Y/N values are observations, not acceptance
decisions. A recent collection never repairs an unknown source update time.
"""

import copy
import math
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from medical_field_definitions import (
    BASELINE_FIELDS, COUNT_FIELDS, GUIDE_FILE, SEVERE_FIELDS,
    SEVERE_MESSAGE_FIELDS, definition,
)

UTC = timezone.utc
KST = timezone(timedelta(hours=9))


@dataclass(frozen=True)
class FreshnessPolicy:
    # Project defaults, not clinical guarantees or an API service-level promise.
    max_age_seconds: int = 3600
    max_future_skew_seconds: int = 300
    source_timezone: timezone = KST

    def __post_init__(self):
        for value in (self.max_age_seconds, self.max_future_skew_seconds):
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError("Freshness thresholds must be finite non-negative seconds")
        if self.source_timezone is None or self.source_timezone.utcoffset(None) is None:
            raise ValueError("An explicit fixed source timezone is required")


def normalize_count(raw, *, present=True):
    """Accept integer JSON numbers and signed ASCII integer strings only."""
    result = {"raw": copy.deepcopy(raw), "present": present, "value": None}
    if not present or raw is None or (isinstance(raw, str) and not raw.strip()):
        reason = "absent" if not present else "null" if raw is None else "blank"
        return {**result, "status": "missing", "reason": reason}
    text = raw.strip() if isinstance(raw, str) else raw
    if type(text) is not int and not (isinstance(text, str) and re.fullmatch(r"[+-]?[0-9]+", text)):
        return {**result, "status": "invalid_format", "reason": "not_integer"}
    try:
        number = int(text)
    except ValueError:
        return {**result, "status": "invalid_format", "reason": "not_integer"}
    if number < 0:
        return {**result, "status": "negative", "reason": "negative_reported_count"}
    return {**result, "value": number, "status": "zero" if number == 0 else "valid", "reason": None}


def normalize_severe_value(raw, *, present=True):
    result = {"raw": copy.deepcopy(raw), "present": present, "state": "unknown", "reason": "unrecognized_value"}
    if not present or raw is None or (isinstance(raw, str) and not raw.strip()):
        return {**result, "reason": "missing"}
    if not isinstance(raw, str):
        return result
    value = raw.strip()
    if value == "Y":
        return {**result, "state": "available_reported", "reason": "reported_possible"}
    if value in ("N", "불가능", "불가"):
        return {**result, "state": "unavailable_reported", "reason": "reported_impossible"}
    if value == "정보미제공":
        return {**result, "reason": "not_provided"}
    return result


def _aware_now(now):
    now = datetime.now(UTC) if now is None else now
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be a timezone-aware datetime")
    return now.astimezone(UTC)


def _parse_time(raw, *, source, policy):
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None, "missing"
    if not isinstance(raw, str):
        return None, "invalid_format"
    text = raw.strip()
    try:
        if source and re.fullmatch(r"[0-9]{14}", text):
            parsed = datetime.strptime(text, "%Y%m%d%H%M%S").replace(tzinfo=policy.source_timezone)
        else:
            # V13 hvidate's human-readable example. The timezone is a configured assumption.
            korean = re.fullmatch(r"([0-9]{4}-[0-9]{2}-[0-9]{2})\s*(오전|오후)\s*([0-9]{1,2}):([0-9]{2}):([0-9]{2})", text)
            if source and korean:
                date, ampm, hour, minute, second = korean.groups()
                if not 1 <= int(hour) <= 12:
                    raise ValueError("Invalid 12-hour clock")
                hour = int(hour) % 12 + (12 if ampm == "오후" else 0)
                parsed = datetime.strptime(f"{date} {hour:02d}:{minute}:{second}", "%Y-%m-%d %H:%M:%S").replace(tzinfo=policy.source_timezone)
            else:
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|[+-][0-9]{2}:[0-9]{2})?", text):
                    return None, "invalid_format"
                parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    return None, "timezone_missing"
        return parsed.astimezone(UTC), "valid"
    except (ValueError, OverflowError):
        return None, "invalid_format"


def normalize_timestamps(record, *, now=None, policy=None, source_updated_field="hvidate"):
    policy = policy or FreshnessPolicy()
    now = _aware_now(now)
    result = {"source_updated_field": source_updated_field, "source_timezone_assumption": str(policy.source_timezone)}
    for prefix, field, source in [("source", source_updated_field, True), ("collection", "_fetched_at_utc", False)]:
        raw = record.get(field) if field else None
        parsed, status = _parse_time(raw, source=source, policy=policy)
        age = (now - parsed).total_seconds() if parsed else None
        if age is not None and age < -policy.max_future_skew_seconds:
            status = "future"
        freshness = "unknown"
        if status == "valid":
            freshness = "stale" if age > policy.max_age_seconds else "fresh"
        key = "source_updated_at" if source else "fetched_at"
        result.update({key: parsed.isoformat() if parsed else None, key + "_raw": copy.deepcopy(raw),
                       prefix + "_time_status": status, prefix + "_age_seconds": age,
                       prefix + "_freshness": freshness})
    return result


def _field(record, canonical):
    """Allow case aliases documented inconsistently in V13, reject ambiguity."""
    matches = {k: v for k, v in record.items() if isinstance(k, str) and k.lower() == canonical.lower()}
    conflict = len(matches) > 1
    return (next(iter(matches.values())) if len(matches) == 1 else None), matches, conflict


def _index(records, source):
    if not isinstance(records, list):
        raise ValueError(f"{source} must be a JSON array")
    groups, invalid = {}, []
    for index, record in enumerate(records):
        hpid = record.get("hpid") if isinstance(record, dict) else None
        if not isinstance(hpid, str) or not hpid or hpid.strip() != hpid:
            invalid.append({"index": index, "reason": "invalid_hpid", "raw": copy.deepcopy(record)})
            continue
        groups.setdefault(hpid, []).append(copy.deepcopy(record))
    duplicates = sorted(k for k, v in groups.items() if len(v) > 1)
    return groups, {"input_count": len(records), "duplicate_ids": duplicates,
                    "duplicate_records": {k: copy.deepcopy(groups[k]) for k in duplicates},
                    "invalid_records": invalid}


def _count_item(record, field, label, page, blocked_reason):
    raw, raw_fields, conflict = _field(record, field)
    item = {**normalize_count(raw, present=bool(raw_fields)), **definition(field, label, page), "raw_fields": raw_fields}
    if blocked_reason or conflict:
        item.update(value=None, status="unknown", reason=blocked_reason or "field_conflict")
    return item


def _source_block(rows, *, severe, now, policy):
    status = "duplicate" if len(rows) > 1 else "matched" if rows else "missing"
    record = rows[0] if status == "matched" else {}
    blocked = "duplicate_hpid" if status == "duplicate" else None
    block = {"record_status": status, "raw_records": copy.deepcopy(rows), "items": {},
             "timestamps": normalize_timestamps(record, now=now, policy=policy, source_updated_field=None if severe else "hvidate")}
    known = {"hpid", "phpid", "dutyname", "dutytel3", "rnum", "_fetched_at_utc"}
    if severe:
        for field, (label, page) in SEVERE_FIELDS.items():
            raw, raw_fields, conflict = _field(record, field)
            message, message_fields, message_conflict = _field(record, field + "Msg")
            documented_message = field + "Msg" in SEVERE_MESSAGE_FIELDS
            message_status = (
                "conflict" if message_conflict else "missing" if not message_fields
                else "null" if message is None
                else "blank" if isinstance(message, str) and not message.strip()
                else "present" if isinstance(message, str) else "invalid_format"
            )
            item = {**normalize_severe_value(raw, present=bool(raw_fields)), **definition(field, label, page),
                    "raw_fields": raw_fields, "message_raw": copy.deepcopy(message), "message_raw_fields": message_fields,
                    "requires_manual_review": documented_message or bool(message_fields),
                    "message_definition_status": "verified_v13" if documented_message else "unverified",
                    "message_status": message_status,
                    "condition_details_status": "reported" if message_status == "present" else "unknown"}
            if blocked or conflict:
                item.update(state="unknown", reason=blocked or "field_conflict")
            block["items"][field] = item
            known.add(field.lower())
            if documented_message:
                known.add((field + "Msg").lower())
    else:
        known.add("hvidate")
        for field, (key, label, page) in COUNT_FIELDS.items():
            block["items"][key] = _count_item(record, field, label, page, blocked)
            known.add(field.lower())
        block["baseline_capacity"] = {}
        for field, (label, page) in BASELINE_FIELDS.items():
            # Keep this section compact: only baseline fields actually reported.
            if _field(record, field)[1]:
                block["baseline_capacity"][field] = _count_item(record, field, label, page, blocked)
            known.add(field.lower())
    # Unmapped flags (including N1) remain verbatim, without invented semantics.
    block["unverified_fields"] = {k: copy.deepcopy(v) for k, v in record.items() if k.lower() not in known}
    return block


def _coordinate(raw, lower, upper):
    if isinstance(raw, bool):
        return None
    try:
        number = float(raw)
        return number if math.isfinite(number) and lower <= number <= upper else None
    except (TypeError, ValueError, OverflowError):
        return None


def normalize_dataset(hospitals, resources, severe_conditions=None, *, now=None, policy=None):
    """Left join on exact, nonblank string hpid. Never choose a duplicate row.

    All base hospitals survive, including invalid/missing coordinates. Unmatched
    and invalid source rows are retained in the validation report.
    """
    now = _aware_now(now)
    policy = policy or FreshnessPolicy()
    bases, base_report = _index(hospitals, "hospitals")
    resource_map, resource_report = _index(resources, "resources")
    severe_map, severe_report = _index([] if severe_conditions is None else severe_conditions, "severe_conditions")
    for groups, report in [(resource_map, resource_report), (severe_map, severe_report)]:
        report["matched_ids"] = sorted(set(groups) & set(bases))
        report["unmatched_ids"] = sorted(set(groups) - set(bases))
        report["missing_ids"] = sorted(set(bases) - set(groups))
        report["unmatched_records"] = [{"hpid": hpid, "raw": row} for hpid in report["unmatched_ids"] for row in groups[hpid]]
    output = []
    for hpid, base_rows in bases.items():
        base = base_rows[0] if len(base_rows) == 1 else {}
        latitude = _coordinate(base.get("wgs84Lat"), -90, 90)
        longitude = _coordinate(base.get("wgs84Lon"), -180, 180)
        output.append({
            "hospital_id": hpid, "identity_status": "unique" if len(base_rows) == 1 else "duplicate",
            "name": base.get("dutyName"), "address": base.get("dutyAddr"),
            "phone": base.get("dutyTel3") or base.get("dutyTel1"), "emergency_type": base.get("dutyEmclsName"),
            "latitude": latitude, "longitude": longitude,
            "coordinate_status": "valid" if latitude is not None and longitude is not None else "invalid_or_missing",
            "raw_hospital_records": base_rows,
            "medical_resources": _source_block(resource_map.get(hpid, []), severe=False, now=now, policy=policy),
            "severe_conditions": _source_block(severe_map.get(hpid, []), severe=True, now=now, policy=policy),
            "acceptance_status": "not_assessed",
        })
    return {"schema_version": "1.0", "generated_at_utc": now.isoformat(),
            "definition_guide": GUIDE_FILE,
            "policy": {"max_age_seconds": policy.max_age_seconds, "max_future_skew_seconds": policy.max_future_skew_seconds,
                       "source_timezone_assumption": str(policy.source_timezone)},
            "acceptance_status": "not_assessed", "hospitals": output,
            "validation": {"hospitals": base_report, "resources": resource_report, "severe": severe_report}}
