import unittest
import runpy
import sys
import types
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from kakao_eta import KakaoEtaClient, EtaError, build_route_parameters, parse_eta_response


class KakaoEtaTests(unittest.TestCase):
    def test_existing_nearby_eta_function_uses_shared_logic_without_live_io(self):
        requests = types.ModuleType("requests")
        requests.RequestException = type("RequestException", (Exception,), {})
        response = Mock()
        response.json.return_value = {"routes": [{"result_code": 0, "summary": {"duration": 576, "distance": 2300}}]}
        requests.get = Mock(return_value=response)
        dotenv = types.ModuleType("dotenv")
        dotenv.load_dotenv = Mock(return_value=False)
        with patch.dict(sys.modules, {"requests": requests, "dotenv": dotenv}), patch("os.getenv", return_value="simulation-placeholder"):
            namespace = runpy.run_path(str(Path(__file__).resolve().parents[1] / "nearby_hospitals.py"), run_name="legacy_eta_test")
            result = namespace["get_travel_time"]({"latitude": 37.41, "longitude": 127.12})
        self.assertEqual(result, {"distance_km": 2.3, "duration_min": 9.6})
        self.assertEqual(requests.get.call_args.kwargs["params"]["origin"], "127.1076419,37.4024648")

    def test_existing_parameter_shape_and_raw_seconds(self):
        origin = {"latitude": 37.4, "longitude": 127.1}
        hospital = {"latitude": 37.41, "longitude": 127.12}
        transport = Mock(return_value={"routes": [{"result_code": 0, "summary": {"duration": 576, "distance": 2300}}]})
        client = KakaoEtaClient(transport, clock=lambda: datetime(2026, 11, 5, 3, tzinfo=timezone.utc))
        result = client.get_eta(origin, hospital)
        self.assertEqual(result["duration_seconds"], 576)
        self.assertEqual(result["distance_m"], 2300)
        self.assertEqual(transport.call_args.args[1], {"origin": "127.1,37.4", "destination": "127.12,37.41", "priority": "RECOMMEND", "summary": "true"})
        self.assertEqual(transport.call_args.args[2], 15)
        self.assertEqual(result["duration_min"], 9.6)

    def test_bad_routes_counts_and_transport_errors_are_not_zero(self):
        for payload in [{}, {"routes": []}, {"routes": [{"result_code": 1}]},
                        {"routes": [{"result_code": 0, "summary": {"duration": -1, "distance": 1}}]},
                        {"routes": [{"result_code": 0, "summary": {"duration": True, "distance": 1}}]},
                        {"routes": [{"result_code": 0, "summary": {"duration": float("nan"), "distance": 1}}]}]:
            with self.subTest(payload=payload), self.assertRaises(EtaError):
                parse_eta_response(payload)
        with self.assertRaises(EtaError) as caught:
            KakaoEtaClient(Mock(side_effect=RuntimeError("private-url"))).get_eta(
                {"latitude": 37, "longitude": 127}, {"latitude": 37.1, "longitude": 127.1})
        self.assertEqual(str(caught.exception), "transport_error")
        for raw in (True, float("inf"), 91):
            with self.assertRaises(ValueError):
                build_route_parameters({"latitude": raw, "longitude": 127}, {"latitude": 37, "longitude": 127})


if __name__ == "__main__":
    unittest.main()
