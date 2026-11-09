"""P1 regressions. All data and transports are fictional; no credentials/network."""

import copy
import importlib.util
import json
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from hospital_recommendation import PatientRequirements, recommend_from_nearby_data, recommend_nearby
from nearby_medical_data import LocalMedicalDataClient, build_nearby_medical_data
from regional_medical_api import MedicalApiClient, MedicalApiError


ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 11, 5, 3, tzinfo=timezone.utc)
REGION = {"stage1": "서울특별시", "stage2": "강남구"}


class Clock:
    def __init__(self):
        self.value = NOW

    def __call__(self):
        return self.value


def fixture(count=1):
    bases = [{"hpid": f"A{i}", "dutyName": "가상병원", "dutyAddr": "서울특별시 강남구 가상로 1",
              "wgs84Lat": str(37 + i * .001), "wgs84Lon": "127"} for i in range(count)]
    resources = [{"hpid": b["hpid"], "hvec": "2", "hvidate": "20261105110100",
                  "_fetched_at_utc": NOW.isoformat()} for b in bases]
    return bases, resources


def nearby(count=1):
    bases, resources = fixture(count)
    return build_nearby_medical_data(bases, 37, 127, client=LocalMedicalDataClient(bases, resources, []), now=NOW)


def eta():
    return {"duration_seconds": 60, "distance_m": 1000, "fetched_at_utc": NOW.isoformat()}


def xml(ids, total, page=1):
    items = "".join(f"<item><hpid>{hpid}</hpid></item>" for hpid in ids)
    return f"<response><header><resultCode>00</resultCode></header><body><items>{items}</items><pageNo>{page}</pageNo><totalCount>{total}</totalCount></body></response>".encode()


def load_legacy(name, *, forbid_io=False):
    requests = types.ModuleType("requests")
    requests.RequestException = type("RequestException", (Exception,), {})
    requests.get = Mock(side_effect=AssertionError("Network forbidden"))
    dotenv = types.ModuleType("dotenv")
    dotenv.load_dotenv = Mock(side_effect=AssertionError("Credential loading forbidden")) if forbid_io else Mock()
    spec = importlib.util.spec_from_file_location("review_" + name, ROOT / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"requests": requests, "dotenv": dotenv}), patch("os.getenv", return_value="offline-placeholder"):
        if forbid_io:
            with patch("builtins.open", side_effect=AssertionError("File I/O forbidden")), patch.object(Path, "open", side_effect=AssertionError("File I/O forbidden")):
                spec.loader.exec_module(module)
        else:
            spec.loader.exec_module(module)
    requests.get.assert_not_called()
    dotenv.load_dotenv.assert_not_called()
    return module


class TimingTests(unittest.TestCase):
    def test_expired_hospital_is_removed_while_fresh_alternative_keeps_eta_rank(self):
        clock = Clock()
        data = nearby(2)
        data["candidates"][1]["medical_resources"]["raw_records"][0]["hvidate"] = NOW.isoformat()
        client = Mock()
        def delayed(position, hospital):
            clock.value += timedelta(minutes=2)
            return {**eta(), "duration_seconds": 120 if hospital["hospital_id"] == "A1" else 60}
        client.get_eta.side_effect = delayed
        result = recommend_from_nearby_data(data, PatientRequirements(37, 127), eta_client=client, clock=clock)
        self.assertEqual([h["hospital_id"] for h in result["recommendations"]], ["A1"])
        self.assertEqual(result["recommendations"][0]["rank"], 1)
        self.assertEqual(result["counts"]["eta_attempted"], 2)
        self.assertEqual(result["counts"]["data_conditions_confirmed"], 1)
        stale = result["unknown_information"][0]
        self.assertIsNone(stale["medical_resources"]["items"]["emergency_beds"]["effective_value"])
        self.assertEqual(stale["acceptance_status"], "not_assessed")

    def test_medical_fetch_elapsed_time_is_evaluated_at_completion(self):
        clock = Clock()
        bases, resources = fixture()
        provider = LocalMedicalDataClient(bases, resources, [])
        fetch = provider.fetch_resources
        def delayed(region):
            clock.value += timedelta(minutes=2)
            return fetch(region)
        provider.fetch_resources = delayed
        result = build_nearby_medical_data(bases, 37, 127, client=provider, clock=clock)
        block = result["candidates"][0]["medical_resources"]
        self.assertIn("source_stale", block["verification"]["unknown_reasons"])
        self.assertEqual(result["timing"]["request_started_at_utc"], NOW.isoformat())
        self.assertEqual(result["timing"]["final_evaluated_at_utc"], clock.value.isoformat())

    def test_late_collection_is_not_future_relative_to_request_start(self):
        clock = Clock()
        bases, resources = fixture()
        provider = LocalMedicalDataClient(bases, resources, [])
        def delayed(region):
            clock.value += timedelta(minutes=6)
            return [{**resources[0], "hvidate": clock.value.isoformat(), "_fetched_at_utc": clock.value.isoformat()}]
        provider.fetch_resources = delayed
        result = build_nearby_medical_data(bases, 37, 127, client=provider, clock=clock)
        self.assertEqual(result["candidates"][0]["medical_resources"]["verification"]["status"], "source_time_checked")

    def test_eta_delay_expires_previously_qualified_resource_before_return(self):
        clock = Clock()
        client = Mock()
        def delayed(*args):
            clock.value += timedelta(minutes=2)
            return eta()
        client.get_eta.side_effect = delayed
        result = recommend_from_nearby_data(nearby(), PatientRequirements(37, 127), eta_client=client, clock=clock)
        self.assertEqual(result["recommendations"], [])
        self.assertEqual(len(result["unknown_information"]), 1)
        self.assertIn("source_stale", result["unknown_information"][0]["checks"][0]["reason_codes"])
        self.assertEqual(result["counts"]["eta_attempted"], 1)

    def test_outer_recommendation_keeps_live_clock_through_medical_collection(self):
        clock = Clock()
        bases, resources = fixture()
        provider = LocalMedicalDataClient(bases, resources, [])
        def delayed(region):
            clock.value += timedelta(minutes=2)
            return resources
        provider.fetch_resources = delayed
        route = Mock()
        result = recommend_nearby(PatientRequirements(37, 127), bases, medical_client=provider, eta_client=route, clock=clock)
        self.assertEqual(result["recommendations"], [])
        route.get_eta.assert_not_called()

    def test_explicit_now_remains_fixed_even_with_advancing_clock(self):
        clock = Clock()
        client = Mock()
        def delayed(*args):
            clock.value += timedelta(days=1)
            return eta()
        client.get_eta.side_effect = delayed
        result = recommend_from_nearby_data(nearby(), PatientRequirements(37, 127), eta_client=client, now=NOW, clock=clock)
        self.assertEqual(len(result["recommendations"]), 1)
        self.assertEqual(result["generated_at_utc"], NOW.isoformat())


class ImportTests(unittest.TestCase):
    def test_legacy_scripts_import_without_credentials_network_or_file_io(self):
        for name in ("test_kakao", "real_hospital_routes", "fetch_hospitals"):
            with self.subTest(name=name), patch("socket.socket.connect", side_effect=AssertionError("Network forbidden")):
                module = load_legacy(name, forbid_io=True)
                self.assertTrue(callable(module.main))


class NationwideTests(unittest.TestCase):
    def fetch(self, payloads):
        module = load_legacy("fetch_hospitals")
        return module.fetch_hospitals("offline-placeholder", transport=Mock(side_effect=payloads), page_size=1)

    def test_middle_empty_page_is_incomplete(self):
        with self.assertRaises(MedicalApiError) as caught:
            self.fetch([xml(["A"], 3), xml([], 3, 2)])
        self.assertEqual(caught.exception.code, "incomplete_response")

    def test_duplicate_hpid_is_rejected_without_last_write_wins(self):
        with self.assertRaises(MedicalApiError) as caught:
            self.fetch([xml(["A"], 2), xml(["A"], 2, 2)])
        self.assertEqual(caught.exception.code, "duplicate_hpid")

    def test_short_response_cannot_be_mistaken_for_complete_collection(self):
        with self.assertRaises(MedicalApiError) as caught:
            self.fetch([xml(["A"], 3), xml(["B"], 3, 2), xml([], 3, 3)])
        self.assertEqual(caught.exception.code, "incomplete_response")

    def test_default_snapshots_have_distinct_names_and_main_preserves_existing_output(self):
        module = load_legacy("fetch_hospitals")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "output").mkdir()
            with patch.object(module, "BASE_DIR", root):
                first = module.save_snapshot([{"hpid": "A"}], 1)
                second = module.save_snapshot([{"hpid": "A"}], 1)
            self.assertNotEqual(first, second)
            with patch("os.getenv", side_effect=AssertionError("Credential access forbidden")), patch.object(module, "fetch_hospitals", side_effect=AssertionError("Network forbidden")):
                self.assertEqual(module.main(["--output", str(first)]), 1)
            self.assertEqual(json.loads(first.read_text(encoding="utf-8")), [{"hpid": "A"}])

    def test_complete_collection_and_new_snapshot_preserve_existing_json(self):
        module = load_legacy("fetch_hospitals")
        rows, total = self.fetch([xml(["A"], 2), xml(["B"], 2, 2)])
        with tempfile.TemporaryDirectory() as folder:
            original = Path(folder) / "hospital_api_nationwide.json"
            original.write_text("preserved", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                module.save_snapshot(rows, total, original)
            output = Path(folder) / "new_snapshot.json"
            self.assertEqual(module.save_snapshot(rows, total, output), output)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), rows)
            self.assertEqual(original.read_text(encoding="utf-8"), "preserved")

    def test_incomplete_or_duplicate_rows_cannot_be_saved(self):
        module = load_legacy("fetch_hospitals")
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "new.json"
            for rows, total in [([{"hpid": "A"}], 2), ([{"hpid": "A"}, {"hpid": "A"}], 2)]:
                with self.subTest(rows=rows), self.assertRaises((ValueError, MedicalApiError)):
                    module.save_snapshot(rows, total, output)
                self.assertFalse(output.exists())


class DuplicateRecommendationTests(unittest.TestCase):
    def test_identical_and_conflicting_duplicate_candidates_are_quarantined(self):
        for conflict in (False, True):
            with self.subTest(conflict=conflict):
                data = nearby(2)
                duplicate = copy.deepcopy(data["candidates"][0])
                if conflict:
                    duplicate["medical_resources"]["raw_records"][0]["hvec"] = "0"
                data["candidates"].append(duplicate)
                client = Mock()
                client.get_eta.return_value = eta()
                result = recommend_from_nearby_data(data, PatientRequirements(37, 127), eta_client=client, now=NOW)
                self.assertEqual([h["hospital_id"] for h in result["recommendations"]], ["A1"])
                self.assertEqual(client.get_eta.call_count, 1)
                quarantine = result["validation"]["recommendation_candidates"]
                self.assertEqual(quarantine["duplicate_ids"], ["A0"])
                self.assertEqual(len(quarantine["duplicate_records"]["A0"]), 2)


class SevereContractTests(unittest.TestCase):
    def test_invalid_sm_type_is_rejected_before_transport(self):
        transport = Mock()
        for value in (0, 29, True, "", "MKioskTy1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                MedicalApiClient("offline-placeholder", transport=transport, severe_sm_type=value)
        transport.assert_not_called()

    def test_unfiltered_severe_is_not_assumed_supported(self):
        transport = Mock()
        client = MedicalApiClient("offline-placeholder", transport=transport)
        with self.assertRaises(MedicalApiError) as caught:
            client.fetch_severe(REGION)
        self.assertEqual(caught.exception.code, "sm_type_required")
        transport.assert_not_called()

    def test_explicit_sm_type_request_records_filter_scope(self):
        transport = Mock(return_value=xml(["A0"], 1))
        client = MedicalApiClient("offline-placeholder", transport=transport, severe_sm_type=1, clock=lambda: NOW)
        rows = client.fetch_severe(REGION)
        self.assertEqual(transport.call_args.args[1]["SM_TYPE"], 1)
        self.assertEqual(rows[0]["_query_sm_type"], 1)
        self.assertEqual(rows[0]["_query_scope"], "procedure_filtered")

    def test_filtered_absence_remains_unknown_not_unavailable(self):
        bases, _ = fixture()
        client = MedicalApiClient("offline-placeholder", transport=Mock(return_value=xml([], 0)), severe_sm_type=1, clock=lambda: NOW)
        result = build_nearby_medical_data(bases, 37, 127, client=client, now=NOW)
        block = result["candidates"][0]["severe_conditions"]
        self.assertEqual(block["items"]["MKioskTy1"]["effective_state"], "unknown")
        self.assertIn("filtered_query_not_returned", block["verification"]["unknown_reasons"])


if __name__ == "__main__":
    unittest.main()
