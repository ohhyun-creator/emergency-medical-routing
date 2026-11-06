import copy
import unittest
from unittest.mock import patch

import hospital_recommendation
from medical_field_definitions import SEVERE_FIELDS


class SimulationUiDataTests(unittest.TestCase):
    def run_ui(self, **changes):
        from simulation_ui_data import run_ui_simulation
        return run_ui_simulation(37.4, 127.1, needs_icu=True, needs_general_inpatient=True, **changes)

    def test_ui_calls_existing_engine_and_keeps_baseline_top_five(self):
        from simulation_ui_data import run_ui_simulation
        with patch.object(hospital_recommendation, "recommend_nearby", wraps=hospital_recommendation.recommend_nearby) as engine:
            result = run_ui_simulation(37.4, 127.1, needs_icu=True, needs_general_inpatient=True)
        self.assertEqual(engine.call_count, 1)
        self.assertTrue(engine.call_args.kwargs["simulation"])
        self.assertEqual([h["hospital_id"] for h in result["current"]["recommendations"]], ["SIM_F", "SIM_B", "SIM_E", "SIM_A", "SIM_C"])
        self.assertTrue(result["current"]["data_context"]["is_simulation"])

    def test_traffic_delay_reuses_engine_and_changes_top_five(self):
        with patch.object(hospital_recommendation, "recommend_nearby", wraps=hospital_recommendation.recommend_nearby) as engine:
            result = self.run_ui(traffic_delay=True)
        self.assertEqual(engine.call_count, 2)
        self.assertEqual(result["baseline"]["recommendations"][0]["hospital_id"], "SIM_F")
        self.assertEqual(result["current"]["recommendations"][0]["hospital_id"], "SIM_B")
        self.assertNotIn("SIM_F", [h["hospital_id"] for h in result["current"]["recommendations"]])

    def test_location_filters_candidates_without_live_routes(self):
        from simulation_ui_data import run_ui_simulation
        result = run_ui_simulation(35.1, 129.0)
        self.assertEqual(result["current"]["recommendations"], [])
        self.assertEqual(result["current"]["patient"]["latitude"], 35.1)

    def test_selected_procedures_and_resource_flags_reach_engine(self):
        from simulation_ui_data import run_ui_simulation
        result = run_ui_simulation(37.4, 127.1, needs_icu=False, needs_surgery_resources=True,
                                   needs_general_inpatient=False, selected_procedures=["MKioskTy1"])
        patient = result["current"]["patient"]
        self.assertFalse(patient["needs_icu"])
        self.assertTrue(patient["needs_surgery_resources"])
        self.assertEqual(patient["selected_procedures"], ["MKioskTy1"])
        self.assertIn("SIM_B", [h["hospital_id"] for h in result["current"]["unmet_conditions"]])

    def test_all_28_procedures_have_explicit_synthetic_observations(self):
        result = self.run_ui()
        hospital = result["current"]["recommendations"][0]
        self.assertEqual(set(hospital["severe_conditions"]["items"]), set(SEVERE_FIELDS))
        self.assertTrue(all(item["present"] for item in hospital["severe_conditions"]["items"].values()))
        self.assertEqual(hospital["acceptance_status"], "not_assessed")

    def test_exclusions_and_unknown_raw_counts_are_preserved(self):
        result = self.run_ui()["current"]
        self.assertEqual(len(result["unmet_conditions"]), 3)
        self.assertEqual(len(result["unknown_information"]), 5)
        self.assertEqual(result["eta_failures"][0]["hospital_id"], "SIM_ROUTE_FAIL")
        unknown = {h["hospital_id"]: h for h in result["unknown_information"]}
        item = unknown["SIM_NEGATIVE_ICU"]["medical_resources"]["items"]["icu_beds"]
        self.assertEqual(item["raw"], "-1")
        self.assertIsNone(item["effective_value"])

    def test_original_fixture_is_not_changed_and_invalid_input_is_rejected(self):
        from simulation_recommendations import simulation_fixture
        from simulation_ui_data import run_ui_simulation
        fixture = simulation_fixture()
        before = copy.deepcopy(fixture)
        with patch("simulation_ui_data.simulation_fixture", return_value=fixture):
            self.run_ui(traffic_delay=True)
        self.assertEqual(fixture, before)
        for kwargs in ({"latitude": 91, "longitude": 127}, {"latitude": 37, "longitude": 127, "traffic_delay": "false"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                run_ui_simulation(**kwargs)


if __name__ == "__main__":
    unittest.main()
