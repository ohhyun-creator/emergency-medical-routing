"""Collectors require explicit regions; imports must not read credentials or call APIs."""
import contextlib
import io
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

class CollectorMetadataTests(unittest.TestCase):
    def test_import_safe_wrappers_use_requested_region(self):
        for filename, function, method in [
            ("fetch_emergency_beds.py", "fetch_emergency_beds", "fetch_resources"),
            ("fetch_severe_conditions.py", "fetch_severe_conditions", "fetch_severe"),
        ]:
            with self.subTest(filename=filename):
                script = Path(__file__).resolve().parents[1] / filename
                with patch("os.getenv", side_effect=AssertionError("Credential read forbidden on import")), patch("socket.socket.connect", side_effect=AssertionError("Network forbidden")):
                    namespace = runpy.run_path(str(script), run_name="collector_under_test")
                client = Mock()
                raw = [{"hpid": "A1", "hvec": "0", "hvidate": "20261102135024", "_fetched_at_utc": "2026-11-05T03:00:00+00:00"}]
                getattr(client, method).return_value = raw
                self.assertEqual(namespace[function]("경기도", "안성시", client=client), raw)
                getattr(client, method).assert_called_once_with({"stage1": "경기도", "stage2": "안성시"})

    def test_existing_output_rejected_before_credentials_or_network(self):
        from regional_medical_api import collector_main
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "existing.json"
            output.write_text("preserved", encoding="utf-8")
            with patch("os.getenv", side_effect=AssertionError("Credential read forbidden")), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(collector_main("resources", ["--stage1", "서울특별시", "--stage2", "강남구", "--output", str(output)]), 1)
            self.assertEqual(output.read_text(encoding="utf-8"), "preserved")

    def test_no_key_fails_without_live_request(self):
        from regional_medical_api import collector_main
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "new.json"
            with patch("os.getenv", return_value=None), patch("socket.socket.connect", side_effect=AssertionError("Network forbidden")), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(collector_main("severe", ["--stage1", "서울특별시", "--stage2", "강남구", "--output", str(output), "--sm-type", "1"]), 1)
            self.assertFalse(output.exists())

if __name__ == "__main__":
    unittest.main()
