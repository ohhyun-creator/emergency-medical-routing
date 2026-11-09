"""Mock all optional API dependencies. Never import test_kakao or read .env."""

import importlib.util
import contextlib
import io
import json
import sys
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, mock_open, patch


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.requests = types.ModuleType("requests")
        self.requests.RequestException = type("RequestException", (Exception,), {})
        self.requests.get = Mock(side_effect=AssertionError("Live API forbidden"))
        dotenv = types.ModuleType("dotenv")
        dotenv.load_dotenv = Mock(side_effect=AssertionError(".env read forbidden"))
        self.modules = patch.dict(sys.modules, {"requests": self.requests, "dotenv": dotenv})
        self.modules.start()
        self.addCleanup(self.modules.stop)
        spec = importlib.util.spec_from_file_location("integration_under_test", Path(__file__).resolve().parents[1] / "integrate_hospitals.py")
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)

    def test_legacy_merge_has_normalized_data_and_safe_duplicates(self):
        base = [{"hpid": "A1", "dutyName": "테스트", "wgs84Lat": "37.4", "wgs84Lon": "127.1"}]
        now = datetime(2026, 11, 5, 3, tzinfo=timezone.utc)
        merged = self.module.merge_hospital_data(base, [{"hpid": "A1", "hvec": "0"}], [], now=now)
        self.assertEqual(merged[0]["emergency_beds"], 0)
        self.assertEqual(merged[0]["medical_data"]["medical_resources"]["items"]["emergency_beds"]["status"], "zero")
        self.assertEqual(merged[0]["route_status"], "not_checked")
        merged = self.module.merge_hospital_data(base, [{"hpid": "A1", "hvec": "1"}, {"hpid": "A1", "hvec": "9"}], [], now=now)
        self.assertIsNone(merged[0]["emergency_beds"])
        self.assertIsNone(merged[0]["medical_resources"])
        self.assertEqual(merged[0]["medical_data"]["medical_resources"]["record_status"], "duplicate")

    def test_existing_eta_request_and_conversion(self):
        response = Mock()
        response.json.return_value = {"routes": [{"result_code": 0, "summary": {"distance": 2300, "duration": 576}}]}
        self.requests.get.side_effect = None
        self.requests.get.return_value = response
        hospital = {"latitude": 37.41, "longitude": 127.12}
        self.assertEqual(self.module.get_travel_time(hospital), {"distance_km": 2.3, "duration_min": 9.6})
        kwargs = self.requests.get.call_args.kwargs
        self.assertEqual(kwargs["params"]["origin"], "127.1076419,37.4024648")
        self.assertEqual(kwargs["params"]["destination"], "127.12,37.41")
        self.assertEqual(kwargs["params"]["priority"], "RECOMMEND")
        self.assertEqual(kwargs["timeout"], 15)
        response.raise_for_status.assert_called_once()

    def test_failed_eta_stays_unknown(self):
        self.requests.get.side_effect = self.requests.RequestException()
        self.assertIsNone(self.module.get_travel_time({"latitude": 37.4, "longitude": 127.1}))

    def test_legacy_export_preserves_validation_and_quarantined_raw_rows(self):
        base = {"hpid": "A1", "wgs84Lat": "37.4", "wgs84Lon": "127.1"}
        unique = {**base, "hpid": "B2"}
        unmatched = {"hpid": "C3", "hvec": "4"}
        invalid = {"hpid": "", "hvec": "7"}
        with (
            patch.object(self.module, "configure_kakao"),
            patch.object(self.module, "load_json", side_effect=[[base, base, unique], [{"hpid": "B2"}, unmatched, invalid], []]),
            patch.object(self.module, "get_travel_time", return_value={"distance_km": 2, "duration_min": 3}),
            patch.object(self.module.time, "sleep"),
            patch("builtins.open", mock_open()),
            patch.object(json, "dump") as dump,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.module.main()
        report = dump.call_args.args[0]["validation"]
        self.assertEqual(report["resources"]["matched_ids"], ["B2"])
        self.assertEqual(report["resources"]["unmatched_records"][0]["raw"], unmatched)
        self.assertEqual(report["resources"]["invalid_records"][0]["raw"], invalid)
        self.assertEqual(report["hospitals"]["duplicate_records"]["A1"], [base, base])


if __name__ == "__main__":
    unittest.main()
