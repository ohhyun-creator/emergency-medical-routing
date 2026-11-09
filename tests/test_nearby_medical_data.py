import contextlib
import io
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from nearby_medical_data import build_nearby_medical_data, LocalMedicalDataClient, main
from regional_medical_api import MedicalApiError


NOW = datetime(2026, 11, 5, 3, tzinfo=timezone.utc)


def base(hpid="A", address="경기도 성남시 분당구 도로 1", lon="127.01"):
    return {"hpid": hpid, "dutyName": hpid, "dutyAddr": address, "wgs84Lat": "37", "wgs84Lon": lon}


class NearbyMedicalTests(unittest.TestCase):
    def test_border_queries_independent_failures_and_hpid_join(self):
        rows = [base(), base("B", "충청북도 진천군 도로 1", "126.99")]
        client = Mock()
        client.mode = "mock"
        def resources(region):
            if region["stage1"] == "충청북도":
                raise MedicalApiError("transport_error")
            return [{"hpid": "A", "hvec": "0", "hvgc": "5", "hvs38": "100", "hvidate": "20261105115959"}, {"hpid": "X"}]
        client.fetch_resources.side_effect = resources
        client.fetch_severe.return_value = [{"hpid": "A", "MKioskTy1": "Y", "_fetched_at_utc": NOW.isoformat()}]
        # B's severe call must not repeat A, otherwise the duplicate would correctly be quarantined.
        client.fetch_severe.side_effect = lambda r: [] if r["stage1"] == "충청북도" else client.fetch_severe.return_value
        result = build_nearby_medical_data(rows, 37, 127, client=client, candidate_limit=2, final_limit=1, now=NOW)
        self.assertEqual(len(result["candidates"]), 2)
        self.assertEqual(client.fetch_resources.call_count, 2)
        self.assertEqual(client.fetch_severe.call_count, 2)
        a = next(h for h in result["candidates"] if h["hospital_id"] == "A")
        b = next(h for h in result["candidates"] if h["hospital_id"] == "B")
        resources = a["medical_resources"]
        self.assertEqual(resources["items"]["emergency_beds"]["effective_value"], 0)
        self.assertEqual(resources["items"]["general_inpatient_beds"]["effective_value"], 5)
        self.assertEqual(resources["baseline_capacity"]["hvs38"]["value"], 100)
        self.assertIn("api_transport_error", b["medical_resources"]["verification"]["unknown_reasons"])
        self.assertIn("source_time_missing", a["severe_conditions"]["verification"]["unknown_reasons"])
        self.assertEqual(a["severe_conditions"]["items"]["MKioskTy1"]["state"], "available_reported")
        self.assertEqual(a["severe_conditions"]["items"]["MKioskTy1"]["effective_state"], "unknown")
        self.assertEqual(result["validation"]["medical"]["resources"]["unmatched_ids"], ["X"])
        self.assertTrue(all(h["acceptance_status"] == "not_assessed" for h in result["candidates"]))

    def test_stale_missing_duplicates_and_partial_failure_are_unknown(self):
        for records, expected in [([], "record_missing"),
                                  ([{"hpid": "A", "hvec": "4", "hvidate": "20261102135024"}], "source_stale"),
                                  ([{"hpid": "A", "hvec": "4"}, {"hpid": "A", "hvec": "9"}], "duplicate_hpid")]:
            with self.subTest(expected=expected):
                client = Mock(mode="mock")
                client.fetch_resources.return_value = records
                client.fetch_severe.return_value = []
                result = build_nearby_medical_data([base()], 37, 127, client=client, now=NOW)
                block = result["candidates"][0]["medical_resources"]
                self.assertEqual(block["verification"]["label"], "미확인")
                self.assertIn(expected, block["verification"]["unknown_reasons"])
                self.assertIsNone(block["items"]["emergency_beds"]["effective_value"])
        client = Mock(mode="mock")
        partial = {"hpid": "A", "hvec": "4", "hvidate": "20261105115959"}
        client.fetch_resources.side_effect = MedicalApiError("page_limit", [partial])
        client.fetch_severe.side_effect = RuntimeError("secret-in-url")
        result = build_nearby_medical_data([base()], 37, 127, client=client, now=NOW)
        block = result["candidates"][0]["medical_resources"]
        self.assertEqual(block["raw_records"], [partial])
        self.assertIsNone(block["items"]["emergency_beds"]["effective_value"])
        self.assertNotIn("secret-in-url", json.dumps(result))

    def test_unresolved_region_retained_without_requests(self):
        client = Mock(mode="mock")
        result = build_nearby_medical_data([base(address="주소 미확인")], 37, 127, client=client, now=NOW)
        self.assertEqual(len(result["candidates"]), 1)
        client.fetch_resources.assert_not_called()
        client.fetch_severe.assert_not_called()
        self.assertIn("region_unresolved", result["candidates"][0]["medical_resources"]["verification"]["unknown_reasons"])

    def test_local_snapshots_keep_original_collection_time_and_duplicates(self):
        resources = [{"hpid": "A", "hvec": "1", "_fetched_at_utc": "2026-11-02T00:00:00Z"}, {"hpid": "A", "hvec": "2"}]
        client = LocalMedicalDataClient([base()], resources, [])
        result = build_nearby_medical_data([base()], 37, 127, client=client, now=NOW)
        self.assertEqual(result["data_mode"], "local_snapshot")
        self.assertEqual(result["candidates"][0]["medical_resources"]["raw_records"], resources)

    def test_malformed_snapshot_ids_are_preserved_without_crashing(self):
        invalid = [{"hpid": []}, {"hpid": {}}, {"hpid": None}, {"hpid": 5}, None]
        client = LocalMedicalDataClient([base()], invalid, invalid)
        result = build_nearby_medical_data([base()], 37, 127, client=client, now=NOW)
        self.assertEqual(result["validation"]["provider"]["resources_unassigned_records"], invalid)
        self.assertEqual(result["validation"]["provider"]["severe_unassigned_records"], invalid)

    def test_overrides_are_canonicalized_for_snapshot_routing(self):
        overrides = {"A": {"stage1": " 서울특별시 ", "stage2": " 강남구 ", "note": "confirmed"}}
        rows = [{"hpid": "A", "hvec": "1", "hvidate": "20261105115959"}]
        client = LocalMedicalDataClient([base()], rows, [], region_overrides=overrides)
        result = build_nearby_medical_data([base()], 37, 127, client=client, region_overrides=overrides, now=NOW)
        self.assertEqual(result["candidates"][0]["medical_resources"]["items"]["emergency_beds"]["effective_value"], 1)

    def test_offline_cli_and_output_protection(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, rows in [("base", [base()]), ("resources", []), ("severe", [])]:
                (root / (name + ".json")).write_text(json.dumps(rows), encoding="utf-8")
            output = root / "result.json"
            args = ["--latitude", "37", "--longitude", "127", "--hospitals", str(root / "base.json"),
                    "--resources", str(root / "resources.json"), "--severe", str(root / "severe.json"), "--output", str(output)]
            with patch("socket.socket.connect", side_effect=AssertionError("Network forbidden")), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(args), 0)
                written = output.read_bytes()
                self.assertEqual(main(args), 1)
            self.assertEqual(output.read_bytes(), written)
            self.assertEqual(json.loads(written)["candidate_count"], 1)


if __name__ == "__main__":
    unittest.main()
