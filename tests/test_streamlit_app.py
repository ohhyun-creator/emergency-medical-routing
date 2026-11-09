import importlib.util
import socket
import unittest
from pathlib import Path
from unittest.mock import patch


HAS_STREAMLIT = importlib.util.find_spec("streamlit") is not None
APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"


@unittest.skipUnless(HAS_STREAMLIT, "Streamlit UI tests require requirements-streamlit.txt")
class StreamlitAppTests(unittest.TestCase):
    def setUp(self):
        # Windows asyncio uses loopback socketpair internally. Only that local
        # connection is permitted; real HTTP providers are blocked separately.
        connect = socket.socket.connect
        def local_only(sock, address):
            if isinstance(address, tuple) and address[0] in ("127.0.0.1", "::1"):
                return connect(sock, address)
            raise AssertionError("External network forbidden")
        for guard in (
            patch("socket.socket.connect", new=local_only),
            patch("urllib.request.urlopen", side_effect=AssertionError("Real API forbidden")),
            patch("requests.sessions.Session.request", side_effect=AssertionError("Real API forbidden")),
            patch.dict("os.environ", {"STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false"}),
        ):
            guard.start()
            self.addCleanup(guard.stop)

    def app(self):
        from streamlit.testing.v1 import AppTest
        return AppTest.from_file(str(APP), default_timeout=30).run()

    def test_initial_page_has_simulation_notice_inputs_and_28_items(self):
        app = self.app()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("가상" in item.value for item in app.warning))
        self.assertEqual(app.number_input(key="latitude").value, 37.4)
        self.assertEqual(len(app.multiselect(key="selected_procedures").options), 28)
        self.assertEqual(len(app.dataframe), 0)

    def test_button_displays_top_five_and_all_exclusion_sections(self):
        app = self.app()
        app.button[0].click().run()
        self.assertEqual(len(app.exception), 0)
        result = app.session_state["simulation_result"]["current"]
        self.assertEqual(result["recommendations"][0]["hospital_id"], "SIM_F")
        self.assertEqual(len(app.dataframe[0].value), 5)
        self.assertTrue(any("조건 미충족" in tab.label for tab in app.tabs))
        self.assertTrue(any("정보 미확인" in tab.label for tab in app.tabs))
        self.assertTrue(any("ETA 실패" in tab.label for tab in app.tabs))
        self.assertTrue(any("원본 보고값" in frame.value.columns for frame in app.dataframe))
        self.assertTrue(any("원천 갱신 시각" in frame.value.columns and "API 수집 시각" in frame.value.columns for frame in app.dataframe))

    def test_traffic_checkbox_changes_rank_after_submit(self):
        app = self.app()
        app.checkbox(key="traffic_delay").set_value(True)
        app.button[0].click().run()
        self.assertEqual(len(app.exception), 0)
        result = app.session_state["simulation_result"]
        self.assertEqual(result["baseline"]["recommendations"][0]["hospital_id"], "SIM_F")
        self.assertEqual(result["current"]["recommendations"][0]["hospital_id"], "SIM_B")
        self.assertTrue(any("교통 지연 전후" in element.value for element in app.subheader))

    def test_distant_location_displays_empty_result_without_error(self):
        app = self.app()
        app.number_input(key="latitude").set_value(35.1)
        app.number_input(key="longitude").set_value(129.0)
        app.button[0].click().run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(app.session_state["simulation_result"]["current"]["recommendations"], [])
        self.assertTrue(any("추천 결과가 없습니다" in item.value for item in app.info))

    def test_resource_and_procedure_input_is_reflected_in_result(self):
        app = self.app()
        app.checkbox(key="needs_icu").set_value(False)
        app.checkbox(key="needs_surgery_resources").set_value(True)
        app.multiselect(key="selected_procedures").set_value(["MKioskTy10"])
        app.button[0].click().run()
        self.assertEqual(len(app.exception), 0)
        patient = app.session_state["simulation_result"]["current"]["patient"]
        self.assertFalse(patient["needs_icu"])
        self.assertTrue(patient["needs_surgery_resources"])
        self.assertEqual(patient["selected_procedures"], ["MKioskTy10"])
        self.assertEqual(app.session_state["simulation_result"]["current"]["recommendations"], [])


if __name__ == "__main__":
    unittest.main()
