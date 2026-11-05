import copy
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medical_data import (
    FreshnessPolicy, normalize_count, normalize_severe_value,
    normalize_dataset, normalize_timestamps,
)


NOW = datetime(2026, 11, 5, 3, tzinfo=timezone.utc)
BASE = {"hpid": "A1", "dutyName": "테스트병원", "wgs84Lat": "37.4", "wgs84Lon": "127.1"}


class CountTests(unittest.TestCase):
    def test_distinct_states_and_raw_preservation(self):
        for raw, status, value in [
            (" 12 ", "valid", 12), (0, "zero", 0), ("0", "zero", 0),
            (None, "missing", None), (" ", "missing", None),
            ("-3", "negative", None), (-1, "negative", None),
            ("1.5", "invalid_format", None), (1.5, "invalid_format", None),
            (True, "invalid_format", None), ("Y", "invalid_format", None),
            ("정보미제공", "invalid_format", None), ("1_000", "invalid_format", None),
        ]:
            with self.subTest(raw=raw):
                result = normalize_count(raw)
                self.assertEqual((result["status"], result["value"]), (status, value))
                self.assertEqual(result["raw"], raw)
        self.assertFalse(normalize_count(None, present=False)["present"])
        self.assertEqual(normalize_count(None, present=False)["reason"], "absent")
        self.assertEqual(normalize_count(None)["reason"], "null")
        self.assertEqual(normalize_count("")["reason"], "blank")


class SevereTests(unittest.TestCase):
    def test_three_states_and_unknown_reasons(self):
        for raw, state, reason in [
            ("Y ", "available_reported", "reported_possible"),
            ("N", "unavailable_reported", "reported_impossible"),
            ("불가능", "unavailable_reported", "reported_impossible"),
            ("정보미제공", "unknown", "not_provided"),
            (None, "unknown", "missing"), ("", "unknown", "missing"),
            ("N1", "unknown", "unrecognized_value"),
            (True, "unknown", "unrecognized_value"),
        ]:
            with self.subTest(raw=raw):
                result = normalize_severe_value(raw)
                self.assertEqual((result["state"], result["reason"]), (state, reason))
                self.assertEqual(result["raw"], raw)

    def test_official_definitions_case_aliases_and_messages(self):
        record = {"hpid": "A1", "mkioskty1": "Y", "MKioskTy10": "Y", "MKioskTy10Msg": "10kg 이상"}
        hospital = normalize_dataset([BASE], [], [record], now=NOW)["hospitals"][0]
        conditions = hospital["severe_conditions"]["items"]
        self.assertEqual(len(conditions), 28)
        self.assertEqual(conditions["MKioskTy1"]["label"], "[재관류중재술] 심근경색")
        self.assertEqual(conditions["MKioskTy1"]["definition_status"], "verified_v13")
        self.assertEqual(conditions["MKioskTy10"]["message_raw"], "10kg 이상")
        self.assertTrue(conditions["MKioskTy10"]["requires_manual_review"])
        self.assertEqual(hospital["acceptance_status"], "not_assessed")

    def test_conflicting_case_aliases_are_not_chosen(self):
        row = {"hpid": "A1", "MKioskTy1": "Y", "mkioskty1": "N"}
        item = normalize_dataset([BASE], [], [row], now=NOW)["hospitals"][0]["severe_conditions"]["items"]["MKioskTy1"]
        self.assertEqual(item["state"], "unknown")
        self.assertEqual(item["reason"], "field_conflict")
        self.assertEqual(item["raw_fields"], {"MKioskTy1": "Y", "mkioskty1": "N"})

    def test_undocumented_message_is_unverified_and_missing_conditions_unknown(self):
        row = {"hpid": "A1", "MKioskTy1Msg": "unexpected", "MKioskTy10": "Y"}
        block = normalize_dataset([BASE], [], [row], now=NOW)["hospitals"][0]["severe_conditions"]
        self.assertEqual(block["unverified_fields"], {"MKioskTy1Msg": "unexpected"})
        self.assertEqual(block["items"]["MKioskTy1"]["message_definition_status"], "unverified")
        for fields, expected in [({}, "missing"), ({"MKioskTy10Msg": None}, "null"),
                                 ({"MKioskTy10Msg": " "}, "blank"),
                                 ({"MKioskTy10Msg": "10kg 이상"}, "present"),
                                 ({"MKioskTy10Msg": "A", "mkioskty10msg": "B"}, "conflict")]:
            with self.subTest(fields=fields):
                item = normalize_dataset([BASE], [], [{"hpid": "A1", **fields}], now=NOW)["hospitals"][0]["severe_conditions"]["items"]["MKioskTy10"]
                self.assertEqual(item["message_status"], expected)
                self.assertTrue(item["requires_manual_review"])
                self.assertEqual(item["condition_details_status"], "reported" if expected == "present" else "unknown")


class FreshnessTests(unittest.TestCase):
    def test_documented_korean_clock_and_configurable_timezone(self):
        for raw, expected in [("2026-11-05 오전12:00:00", "2026-11-04T15:00:00+00:00"),
                              ("2026-11-05 오후1:14:12", "2026-11-05T04:14:12+00:00")]:
            self.assertEqual(normalize_timestamps({"hvidate": raw}, now=NOW)["source_updated_at"], expected)
        result = normalize_timestamps({"hvidate": "20261105020000"}, now=NOW,
                                      policy=FreshnessPolicy(source_timezone=timezone.utc))
        self.assertEqual(result["source_age_seconds"], 3600)

    def test_age_boundary_stale_and_separate_collection(self):
        row = {"hvidate": "20261105110000", "_fetched_at_utc": "2026-11-05T03:00:00+00:00"}
        result = normalize_timestamps(row, now=NOW, policy=FreshnessPolicy(max_age_seconds=3600))
        self.assertEqual(result["source_freshness"], "fresh")
        self.assertEqual(result["source_age_seconds"], 3600)
        self.assertEqual(result["source_updated_at"], "2026-11-05T02:00:00+00:00")
        self.assertEqual(result["collection_freshness"], "fresh")
        result = normalize_timestamps(row, now=NOW + timedelta(seconds=1))
        self.assertEqual(result["source_freshness"], "stale")

    def test_no_source_time_fallback(self):
        result = normalize_timestamps({"_fetched_at_utc": NOW.isoformat()}, now=NOW)
        self.assertIsNone(result["source_updated_at"])
        self.assertEqual(result["source_freshness"], "unknown")
        self.assertEqual(result["collection_freshness"], "fresh")

    def test_invalid_future_and_missing_timezone(self):
        for raw, status in [
            ("20260230000000", "invalid_format"), ("20261106000000", "future"),
            ("2026-11-05T02:00:00", "timezone_missing"), ("2026-11-05", "invalid_format"),
            ("2026115", "invalid_format"),
        ]:
            with self.subTest(raw=raw):
                result = normalize_timestamps({"hvidate": raw}, now=NOW)
                self.assertEqual(result["source_time_status"], status)
                self.assertEqual(result["source_freshness"], "unknown")
        with self.assertRaises(ValueError):
            FreshnessPolicy(max_age_seconds=-1)
        with self.assertRaises(ValueError):
            normalize_timestamps({}, now=NOW.replace(tzinfo=None))


class DatasetTests(unittest.TestCase):
    def test_merge_and_raw_preservation(self):
        resource = {"hpid": "A1", "hvec": "0", "hvicc": "-1", "hvoc": "2", "hv9": "3", "hv38": "4", "hv39": "1", "hvs14": "10", "hv999": "Y"}
        original = copy.deepcopy(resource)
        result = normalize_dataset([BASE], [resource], [], now=NOW)
        hospital = result["hospitals"][0]
        items = hospital["medical_resources"]["items"]
        self.assertEqual(items["emergency_beds"]["status"], "zero")
        self.assertEqual(items["icu_beds"]["status"], "negative")
        self.assertEqual(items["trauma_icu_beds"]["value"], 3)
        self.assertEqual(items["trauma_inpatient_beds"]["value"], 4)
        self.assertEqual(items["trauma_operating_rooms"]["value"], 1)
        self.assertEqual(hospital["medical_resources"]["baseline_capacity"]["hvs14"]["value"], 10)
        self.assertEqual(hospital["medical_resources"]["unverified_fields"], {"hv999": "Y"})
        self.assertEqual(hospital["medical_resources"]["raw_records"], [original])
        self.assertEqual(resource, original)
        self.assertEqual(result["validation"]["resources"]["matched_ids"], ["A1"])
        json.dumps(result, allow_nan=False)

    def test_duplicate_ids_quarantined_and_unmatched_reported(self):
        rows = [{"hpid": "A1", "hvec": "1"}, {"hpid": "A1", "hvec": "9"}, {"hpid": "B2", "hvec": "5"}, {"hpid": ""}, None]
        result = normalize_dataset([BASE], rows, [], now=NOW)
        block = result["hospitals"][0]["medical_resources"]
        self.assertEqual(block["record_status"], "duplicate")
        self.assertEqual(len(block["raw_records"]), 2)
        self.assertIsNone(block["items"]["emergency_beds"]["value"])
        self.assertEqual(block["items"]["emergency_beds"]["reason"], "duplicate_hpid")
        validation = result["validation"]["resources"]
        self.assertEqual(validation["duplicate_ids"], ["A1"])
        self.assertEqual(validation["unmatched_ids"], ["B2"])
        self.assertEqual(len(validation["invalid_records"]), 2)
        self.assertEqual(validation["unmatched_records"][0]["raw"], rows[2])

    def test_duplicate_base_and_severe_and_missing_matches(self):
        result = normalize_dataset([BASE, BASE], [], [{"hpid": "A1"}, {"hpid": "A1"}], now=NOW)
        hospital = result["hospitals"][0]
        self.assertEqual(len(result["hospitals"]), 1)
        self.assertEqual(hospital["identity_status"], "duplicate")
        self.assertIsNone(hospital["name"])
        self.assertEqual(hospital["severe_conditions"]["record_status"], "duplicate")
        self.assertEqual(hospital["medical_resources"]["record_status"], "missing")

    def test_whitespace_id_not_silently_merged(self):
        result = normalize_dataset([BASE], [{"hpid": " A1 "}, {"hpid": 123}], [], now=NOW)
        self.assertEqual(result["hospitals"][0]["medical_resources"]["record_status"], "missing")
        self.assertEqual(len(result["validation"]["resources"]["invalid_records"]), 2)

    def test_real_local_data(self):
        root = Path(__file__).resolve().parents[1]
        def load(name):
            return json.loads((root / name).read_text(encoding="utf-8"))
        result = normalize_dataset(load("hospital_api_nationwide.json"), load("emergency_beds_sample.json"), load("severe_conditions_sample.json"), now=NOW)
        self.assertEqual(len(result["hospitals"]), 530)
        self.assertEqual(len(result["validation"]["resources"]["matched_ids"]), 3)
        self.assertEqual(len(result["validation"]["severe"]["matched_ids"]), 3)
        linked = [h for h in result["hospitals"] if h["medical_resources"]["record_status"] == "matched"]
        self.assertTrue(all(h["medical_resources"]["timestamps"]["source_freshness"] == "stale" for h in linked))
        self.assertTrue(all(h["severe_conditions"]["timestamps"]["source_freshness"] == "unknown" for h in linked))
        json.dumps(result, allow_nan=False)


if __name__ == "__main__":
    unittest.main()
