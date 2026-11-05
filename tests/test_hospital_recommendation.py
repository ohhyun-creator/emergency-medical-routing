import copy
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

from hospital_recommendation import PatientRequirements, classify_hospital, recommend_from_nearby_data, recommend_nearby
from kakao_eta import KakaoEtaClient
from nearby_medical_data import LocalMedicalDataClient, build_nearby_medical_data


NOW = datetime(2026, 11, 5, 3, tzinfo=timezone.utc)


def nearby(count=1, resource_changes=None, severe_changes=None):
    bases = [{"hpid": f"SIM_{i}", "dutyName": f"가상병원{i}", "dutyAddr": "경기도 성남시 분당구 가상로 1",
              "wgs84Lat": str(37 + i * .001), "wgs84Lon": "127"} for i in range(count)]
    resources = [{"hpid": b["hpid"], "hvec": "3", "hvicc": "2", "hvoc": "1", "hvgc": "5", "hvs38": "100",
                  "hvidate": "20261105115959", "_fetched_at_utc": NOW.isoformat()} for b in bases]
    severe = [{"hpid": b["hpid"], "MKioskTy1": "Y", "MKioskTy10": "Y", "_simulated_source_updated_at": NOW.isoformat(),
               "_fetched_at_utc": NOW.isoformat()} for b in bases]
    for target, changes in [(resources[0], resource_changes), (severe[0], severe_changes)]:
        for key, value in (changes or {}).items():
            if value is ...:
                target.pop(key, None)
            else:
                target[key] = value
    provider = LocalMedicalDataClient(bases, resources, severe)
    provider.mode = "synthetic"
    return build_nearby_medical_data(bases, 37, 127, client=provider, now=NOW, candidate_limit=max(20, count))


def eta_client(durations, failures=()):
    def transport(url, params, timeout):
        index = round((float(params["destination"].split(",")[1]) - 37) / .001)
        if index in failures:
            raise RuntimeError("private-url")
        return {"routes": [{"result_code": 0, "summary": {"duration": durations[index], "distance": 2000 + index}}]}
    return KakaoEtaClient(transport, clock=lambda: NOW)


class PatientTests(unittest.TestCase):
    def test_optional_fields_and_validation(self):
        patient = PatientRequirements.from_dict({"latitude": 37, "longitude": 127})
        self.assertFalse(patient.needs_icu)
        self.assertEqual(patient.selected_procedures, ())
        self.assertTrue(patient.needs_emergency_bed)
        for changes in [{"needs_icu": "false"}, {"needs_icu": 1}, {"latitude": True}, {"latitude": float("nan")},
                        {"selected_procedures": ["MKioskTy29"]}, {"selected_procedures": "MKioskTy1"}, {"unknown_field": True}]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                PatientRequirements.from_dict({"latitude": 37, "longitude": 127, **changes})


class ClassificationTests(unittest.TestCase):
    def classify(self, *, resource=None, severe=None, simulation=False, now=NOW, **patient):
        candidate = nearby(resource_changes=resource, severe_changes=severe)["candidates"][0]
        return classify_hospital(candidate, PatientRequirements(37, 127, **patient), now=now, simulation=simulation,
                                 data_mode="synthetic" if simulation else "local_snapshot")

    def test_icu_optional_zero_and_missing_are_distinct(self):
        self.assertEqual(self.classify(resource={"hvicc": "0"})["classification"], "data_conditions_confirmed")
        self.assertEqual(self.classify(resource={"hvicc": "0"}, needs_icu=True)["classification"], "conditions_not_met")
        for raw in (..., None, "-1", "bad"):
            result = self.classify(resource={"hvicc": raw}, needs_icu=True)
            self.assertEqual(result["classification"], "information_unknown")

    def test_emergency_and_inpatient_counts_never_substitute(self):
        self.assertEqual(self.classify(resource={"hvec": "0", "hvgc": "100"})["classification"], "conditions_not_met")
        self.assertEqual(self.classify(resource={"hvgc": "0", "hvs38": "100"}, needs_general_inpatient=True)["classification"], "conditions_not_met")
        self.assertEqual(self.classify(resource={"hvgc": ...}, needs_general_inpatient=True)["classification"], "information_unknown")

    def test_stale_unknown_source_and_reevaluation(self):
        for changes, code in [({"hvidate": "20261102120000"}, "source_stale"), ({"hvidate": ...}, "source_time_missing")]:
            result = self.classify(resource=changes)
            self.assertEqual(result["classification"], "information_unknown")
            self.assertIn(code, result["checks"][0]["reason_codes"])
        self.assertEqual(self.classify(now=NOW + timedelta(hours=2))["classification"], "information_unknown")
        # A stale zero is an unknown observation, not a current shortage.
        self.assertEqual(self.classify(resource={"hvec": "0", "hvidate": "20261102120000"})["classification"], "information_unknown")

    def test_rechecked_source_and_embedded_effective_values_are_consistent(self):
        result = self.classify(now=NOW + timedelta(hours=2))
        self.assertIsNone(result["medical_resources"]["items"]["emergency_beds"]["effective_value"])
        self.assertEqual(result["medical_resources"]["verification"]["status"], "unknown")
        result = self.classify(selected_procedures=("MKioskTy1",), simulation=True)
        self.assertEqual(result["severe_conditions"]["verification"]["status"], "source_time_checked")

    def test_surgery_checks_only_requested_resource_and_never_claims_surgery(self):
        result = self.classify(needs_surgery_resources=True)
        self.assertEqual(result["classification"], "data_conditions_confirmed")
        self.assertEqual(result["surgery_availability"], "not_assessed")
        self.assertEqual(result["acceptance_status"], "not_assessed")
        self.assertEqual(self.classify(resource={"hvoc": "0"}, needs_surgery_resources=True)["classification"], "conditions_not_met")
        self.assertEqual(self.classify(resource={"hvoc": ...}, needs_surgery_resources=True)["classification"], "information_unknown")

    def test_severe_y_n_unknown_messages_and_source_time(self):
        for value, expected in [("Y", "data_conditions_confirmed"), ("N", "conditions_not_met"),
                                ("불가능", "conditions_not_met"), ("정보미제공", "information_unknown"), (None, "information_unknown")]:
            with self.subTest(value=value):
                result = self.classify(severe={"MKioskTy1": value}, selected_procedures=("MKioskTy1",), simulation=True)
                self.assertEqual(result["classification"], expected)
        self.assertEqual(self.classify(selected_procedures=("MKioskTy1",))["classification"], "information_unknown")
        for changes in [{"MKioskTy10Msg": "10kg 이상"}, {"MKioskTy10Msg": ...}]:
            self.assertEqual(self.classify(severe=changes, selected_procedures=("MKioskTy10",), simulation=True)["classification"], "information_unknown")

    def test_known_failure_precedence_keeps_unknown_checks_and_no_requirements(self):
        result = self.classify(resource={"hvec": "0", "hvicc": ...}, needs_icu=True)
        self.assertEqual(result["classification"], "conditions_not_met")
        self.assertIn("unknown", [c["status"] for c in result["checks"]])
        self.assertEqual(self.classify(needs_emergency_bed=False)["classification"], "information_unknown")

    def test_direct_classifier_requires_synthetic_provenance(self):
        candidate = nearby()["candidates"][0]
        with self.assertRaises(ValueError):
            classify_hospital(candidate, PatientRequirements(37, 127, selected_procedures=("MKioskTy1",)),
                              now=NOW, simulation=True, data_mode="local_snapshot")


class RankingTests(unittest.TestCase):
    def test_prepared_items_are_rebuilt_from_raw_resource_and_procedure_evidence(self):
        for kind in ("resource_zero", "procedure_no", "new_message"):
            with self.subTest(kind=kind):
                data = nearby()
                hospital = data["candidates"][0]
                patient = PatientRequirements(37, 127, selected_procedures=() if kind == "resource_zero" else ("MKioskTy1",))
                if kind == "resource_zero":
                    hospital["medical_resources"]["raw_records"][0]["hvec"] = "0"
                elif kind == "procedure_no":
                    hospital["severe_conditions"]["raw_records"][0]["MKioskTy1"] = "N"
                else:
                    hospital["severe_conditions"]["raw_records"][0]["MKioskTy1Msg"] = "추가 확인 필요"
                client = Mock()
                result = recommend_from_nearby_data(data, patient, eta_client=client, now=NOW, simulation=True)
                self.assertEqual(len(result["recommendations"]), 0)
                client.get_eta.assert_not_called()
                target = result["unknown_information"] if kind == "new_message" else result["unmet_conditions"]
                self.assertEqual(len(target), 1)

    def test_all_qualified_candidates_sorted_and_failure_replaced(self):
        data = nearby(8)
        before = copy.deepcopy(data)
        result = recommend_from_nearby_data(data, PatientRequirements(37, 127), eta_client=eta_client([900, 800, 700, 600, 500, 400, 300, 200], failures=(0,)), now=NOW, simulation=True)
        self.assertEqual([h["hospital_id"] for h in result["recommendations"]], ["SIM_7", "SIM_6", "SIM_5", "SIM_4", "SIM_3"])
        self.assertEqual([h["rank"] for h in result["recommendations"]], [1, 2, 3, 4, 5])
        self.assertEqual(len(result["eta_failures"]), 1)
        self.assertEqual(len(result["qualified_not_selected"]), 2)
        self.assertEqual(result["counts"]["eta_attempted"], 8)
        self.assertEqual(data, before)

    def test_raw_seconds_sorting_traffic_and_no_qualified_candidates(self):
        patient = PatientRequirements(37, 127)
        data = nearby(2)
        first = recommend_from_nearby_data(data, patient, eta_client=eta_client([60.4, 60.1]), now=NOW, simulation=True)
        delayed = recommend_from_nearby_data(data, patient, eta_client=eta_client([60.4, 600]), now=NOW, simulation=True)
        self.assertEqual(first["recommendations"][0]["hospital_id"], "SIM_1")
        self.assertEqual(delayed["recommendations"][0]["hospital_id"], "SIM_0")
        client = Mock()
        result = recommend_from_nearby_data(nearby(resource_changes={"hvec": "0"}), patient, eta_client=client, now=NOW, simulation=True)
        self.assertEqual(result["recommendations"], [])
        client.get_eta.assert_not_called()
        self.assertEqual(len(result["unmet_conditions"]), 1)

    def test_limits_and_synthetic_data_guard(self):
        with self.assertRaises(ValueError):
            recommend_from_nearby_data(nearby(), PatientRequirements(37, 127), eta_client=eta_client([60]), recommendation_limit=6, now=NOW)
        data = nearby()
        data["data_mode"] = "local_snapshot"
        with self.assertRaises(ValueError):
            recommend_from_nearby_data(data, PatientRequirements(37, 127), eta_client=eta_client([60]), now=NOW, simulation=True)

    def test_simulation_provenance_rejected_before_medical_requests(self):
        provider = Mock(mode="local_snapshot")
        provider.fetch_resources.return_value = []
        provider.fetch_severe.return_value = []
        bases = [{"hpid": "SIM_0", "dutyName": "가상병원", "dutyAddr": "경기도 성남시 분당구 가상로 1", "wgs84Lat": "37", "wgs84Lon": "127"}]
        with self.assertRaises(ValueError):
            recommend_nearby(PatientRequirements(37, 127), bases, medical_client=provider, eta_client=eta_client([60]), now=NOW, simulation=True)
        provider.fetch_resources.assert_not_called()


if __name__ == "__main__":
    unittest.main()
