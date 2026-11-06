import socket
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.app import create_app
from backend.service import SimulationService

class WebApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(request_limit=1000), raise_server_exceptions=False)
        self.payload = {"latitude":37.4,"longitude":127.1,"needs_icu":True,"needs_general_inpatient":True}
        self.guard = patch("urllib.request.urlopen", side_effect=AssertionError("External HTTP forbidden"))
        self.guard.start()
        self.addCleanup(self.guard.stop)

    def post(self, **kwargs):
        return self.client.post("/v1/recommendations", json={**self.payload, **kwargs})

    def test_health_and_field_catalog(self):
        self.assertEqual(self.client.get("/health").json()["mode"], "simulation")
        fields = self.client.get("/v1/medical-fields").json()
        self.assertEqual(len(fields["procedures"]), 28)
        self.assertEqual(fields["resources"]["general_inpatient_beds"]["source_field"], "hvgc")
        self.assertEqual(fields["general_inpatient_baseline"]["source_field"], "hvs38")

    def test_existing_engine_ranks_and_preserves_unknown_zero_and_failure(self):
        r=self.post(); self.assertEqual(r.status_code,200); d=r.json()
        self.assertEqual(d["schema_version"],"recommendations-1.0")
        self.assertEqual(len(d["recommendations"]),5)
        self.assertEqual(d["recommendations"][0]["hospital_id"],"SIM_F")
        self.assertEqual(d["acceptance_status"],"not_assessed")
        self.assertTrue(d["data_context"]["is_simulation"])
        self.assertIn("SIM_ZERO_ER",[h["hospital_id"] for h in d["unmet_conditions"]])
        self.assertIn("SIM_MISSING_ICU",[h["hospital_id"] for h in d["unknown_information"]])
        self.assertIn("SIM_ROUTE_FAIL",[h["hospital_id"] for h in d["eta_failures"]])
        h=d["recommendations"][0]
        self.assertIsNotNone(h["eta"]["fetched_at_utc"])
        self.assertIn("final_evaluated_at_utc",d["timing"])
        self.assertIn("source_updated_at",h["medical_resources"]["timestamps"])

    def test_conditions_and_traffic_change_existing_ranking(self):
        self.assertNotEqual(self.post().json()["recommendations"][0]["hospital_id"],
                            self.post(traffic_delay=True).json()["recommendations"][0]["hospital_id"])
        ids=[h["hospital_id"] for h in self.post(needs_icu=False).json()["recommendations"]]
        self.assertIn("SIM_ZERO_ICU",ids)

    def test_severe_missing_source_time_never_becomes_confirmed(self):
        d=self.post(selected_procedures=["MKioskTy2"]).json()
        self.assertEqual(d["recommendations"],[])
        self.assertTrue(d["unknown_information"])

    def test_distant_location_is_empty(self):
        d=self.post(latitude=33.5,longitude=126.5).json()
        self.assertEqual(d["recommendations"],[])
        self.assertEqual(d["discovery"]["stop_reason"],"radius_limit")

    def test_invalid_inputs_are_safe_and_do_not_echo_location(self):
        for payload in ({"latitude":"secret-value"}, {"needs_icu":"false"}, {"selected_procedures":["bad"]},
                        {"longitude":181}, {"latitude":True}, {"serviceKey":"do-not-echo"},
                        {"location_context":{"source":"browser_geolocation","accuracy_m":2000,"position_age_seconds":0}}):
            with self.subTest(payload=payload):
                r=self.post(**payload)
                self.assertEqual(r.status_code,422)
                self.assertNotIn("secret-value",r.text)
                self.assertNotIn("do-not-echo",r.text)

    def test_status_does_not_query_eta(self):
        with patch("backend.service.KakaoEtaClient.get_eta",side_effect=AssertionError("ETA forbidden")):
            r=self.client.post("/v1/medical-status",json=self.payload)
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["eta_requests"],0)
        self.assertEqual(len(r.json()["hospitals"]),20)

    def test_errors_do_not_leak_provider_exception(self):
        with patch.object(SimulationService,"recommend",side_effect=RuntimeError("serviceKey=secret")):
            r=self.post()
        self.assertEqual(r.status_code,500)
        self.assertNotIn("serviceKey",r.text)

    def test_request_limit(self):
        c=TestClient(create_app(request_limit=1))
        self.assertEqual(c.post("/v1/recommendations",json=self.payload).status_code,200)
        self.assertEqual(c.post("/v1/recommendations",json=self.payload).status_code,429)
        self.assertEqual(c.get("/health").status_code,200)

    def test_private_results_not_cacheable(self):
        self.assertIn("no-store",self.post().headers["cache-control"])

    def test_position_changes_candidate_distances(self):
        a=self.post().json(); b=self.post(latitude=37.42).json()
        self.assertNotEqual(a["recommendations"][0]["straight_distance_km"],b["recommendations"][0]["straight_distance_km"])

    def test_mock_providers_never_open_external_socket(self):
        original=socket.socket.connect
        def guard(sock,address):
            if isinstance(address,tuple) and address[0] in ("127.0.0.1","::1"):
                return original(sock,address)
            raise AssertionError("External connection forbidden")
        with patch("socket.socket.connect",new=guard):
            self.assertEqual(self.post().status_code,200)

    def test_body_limit_checks_received_bytes_not_just_header(self):
        content=b'{"latitude":37.4,"longitude":127.1}'+b' '*20000
        for length in (None,"1"):
            request=self.client.build_request("POST","/v1/recommendations",content=content,headers={"Content-Type":"application/json"})
            if length is None:
                request.headers.pop("content-length",None)
                request.headers["transfer-encoding"]="chunked"
            else:
                request.headers["content-length"]=length
            self.assertEqual(self.client.send(request).status_code,413)

    def test_malformed_content_length_is_safe_client_error(self):
        response=self.client.post("/v1/recommendations",content=b'{}',headers={"Content-Length":"invalid","Content-Type":"application/json"})
        self.assertEqual(response.status_code,400)
