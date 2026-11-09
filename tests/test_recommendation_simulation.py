import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from simulation_recommendations import main, run_scenario, run_simulation


class SimulationTests(unittest.TestCase):
    def test_baseline_top_five_and_separate_exclusions_without_network(self):
        with patch("socket.socket.connect", side_effect=AssertionError("Network forbidden")):
            result = run_scenario("baseline")
        self.assertEqual([h["hospital_id"] for h in result["recommendations"]], ["SIM_F", "SIM_B", "SIM_E", "SIM_A", "SIM_C"])
        self.assertEqual([h["eta"]["duration_seconds"] for h in result["recommendations"]], [360, 420, 540, 600, 720])
        self.assertEqual({h["hospital_id"] for h in result["unmet_conditions"]}, {"SIM_ZERO_ER", "SIM_ZERO_ICU", "SIM_ZERO_WARD"})
        self.assertEqual(len(result["unknown_information"]), 5)
        self.assertEqual(result["eta_failures"][0]["hospital_id"], "SIM_ROUTE_FAIL")
        self.assertTrue(result["data_context"]["is_simulation"])
        self.assertTrue(all(h["data_kind"] == "synthetic" for h in result["recommendations"]))
        json.dumps(result, allow_nan=False)

    def test_required_scenarios(self):
        with patch("socket.socket.connect", side_effect=AssertionError("Network forbidden")):
            delayed = run_scenario("traffic_delay")
            self.assertEqual(delayed["recommendations"][0]["hospital_id"], "SIM_B")
            self.assertNotIn("SIM_F", [h["hospital_id"] for h in delayed["recommendations"]])
            no_icu = run_scenario("icu_not_required")
            self.assertIn("SIM_ZERO_ICU", [h["hospital_id"] for h in no_icu["recommendations"]])
            surgery = run_scenario("surgery_resources")
            self.assertIn("SIM_D", [h["hospital_id"] for h in surgery["unmet_conditions"]])
            severe = run_scenario("severe_item")
            self.assertIn("SIM_B", [h["hospital_id"] for h in severe["unmet_conditions"]])
            self.assertIn("SIM_E", [h["hospital_id"] for h in severe["unknown_information"]])
            for name in ("conditional_message", "no_qualified", "medical_api_failure", "eta_api_failure"):
                with self.subTest(name=name):
                    self.assertEqual(run_scenario(name)["recommendations"], [])

    def test_all_scenarios_cli_and_exclusive_output(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "simulation.json"
            with patch("socket.socket.connect", side_effect=AssertionError("Network forbidden")), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["--output", str(output)]), 0)
                before = output.read_bytes()
                self.assertEqual(main(["--output", str(output)]), 1)
            self.assertEqual(output.read_bytes(), before)
            data = json.loads(before)
            self.assertEqual(len(data["scenario_summaries"]), 9)
            self.assertTrue(data["is_simulation"])


if __name__ == "__main__":
    unittest.main()
