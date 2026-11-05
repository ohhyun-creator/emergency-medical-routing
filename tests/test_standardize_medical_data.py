import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import standardize_medical_data as cli


class OfflineCliTests(unittest.TestCase):
    def test_local_export_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            paths = [root / name for name in ("base.json", "resources.json", "severe.json")]
            for path, rows in zip(paths, [
                [{"hpid": "A1", "dutyName": "테스트"}],
                [{"hpid": "A1", "hvec": "0", "hvidate": "20261102135024"}],
                [{"hpid": "A1", "MKioskTy1": "정보미제공"}],
            ]):
                path.write_text(json.dumps(rows), encoding="utf-8")
            before = [path.read_bytes() for path in paths]
            output = root / "new.json"
            args = ["--hospitals", str(paths[0]), "--resources", str(paths[1]),
                    "--severe", str(paths[2]), "--output", str(output),
                    "--now", "2026-11-05T03:00:00Z", "--max-age-minutes", "30"]
            with patch("socket.socket.connect", side_effect=AssertionError("Network forbidden")):
                self.assertEqual(cli.main(args), 0)
            result = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(result["policy"]["max_age_seconds"], 1800)
            self.assertEqual(result["hospitals"][0]["medical_resources"]["items"]["emergency_beds"]["status"], "zero")
            written = output.read_bytes()
            self.assertEqual(cli.main(args), 1)
            self.assertEqual(output.read_bytes(), written)
            self.assertEqual([path.read_bytes() for path in paths], before)
            self.assertEqual(cli.main(args[:args.index("--output")] + ["--output", str(paths[0])]), 1)
            self.assertEqual([path.read_bytes() for path in paths], before)

    def test_invalid_policy_and_naive_now_do_not_write(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "new.json"
            self.assertEqual(cli.main(["--output", str(output), "--max-age-minutes", "nan"]), 1)
            self.assertEqual(cli.main(["--output", str(output), "--now", "2026-11-05T12:00:00"]), 1)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
