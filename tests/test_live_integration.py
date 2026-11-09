import copy
import contextlib
import io
import json
import tempfile
import types
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch


NOW = datetime(2026, 11, 6, 3, tzinfo=timezone.utc)


def xml(rows):
    items = ''.join('<item>' + ''.join(f'<{key}>{value}</{key}>' for key, value in row.items() if value is not None) + '</item>' for row in rows)
    return f'<response><header><resultCode>00</resultCode></header><body><items>{items}</items><pageNo>1</pageNo><totalCount>{len(rows)}</totalCount></body></response>'.encode()


def mock_http(*, stale=False, no_source=False, failed_resources=False, outside=False, count=3):
    from regional_medical_api import OPERATIONS
    bases = [{"hpid": f"SIM_{i}", "dutyName": f"가상 테스트 병원 {i}", "dutyAddr": "경기도 용인시 처인구 가상로 1",
              "wgs84Lat": str(37.24 + .001 * i), "wgs84Lon": "127.214"} for i in range(count)]
    if outside:
        bases[0]["dutyAddr"] = "경기도 용인시 기흥구 가상로 1"
    resources = [{"hpid": b["hpid"], "hvec": "2", "hvicc": "0" if i == 0 else "1", "hvgc": "3", "hvoc": "1",
                  **({} if no_source else {"hvidate": "20261103120000" if stale else NOW.isoformat()})} for i, b in enumerate(bases)]
    severe = [{"hpid": b["hpid"], "MKioskTy1": "Y", "MKioskTy1Msg": "민감할 수 있는 원본 메시지 제외"} for b in bases[:1]]
    calls = []
    def transport(url, params, headers, timeout):
        calls.append((url, copy.deepcopy(params), copy.deepcopy(headers)))
        if url.endswith(OPERATIONS["hospitals"]):
            return 200, xml(bases)
        if url.endswith(OPERATIONS["resources"]):
            if failed_resources:
                raise RuntimeError('serviceKey=DO_NOT_PRINT_PRIVATE_VALUE')
            return 200, xml(resources)
        if url.endswith(OPERATIONS["severe"]):
            return 200, xml(severe)
        return 200, json.dumps({"routes": [{"result_code": 0, "summary": {"duration": 600, "distance": 3000}}]}).encode()
    return transport, calls


class LiveIntegrationTests(unittest.TestCase):
    def probe(self, **changes):
        from live_integration_test import execute_probe
        http, calls = mock_http(**changes)
        report = execute_probe('offline-nmc-placeholder', 'offline-kakao-placeholder', http=http, clock=lambda: NOW, simulation=True)
        return report, calls

    def test_import_has_no_credentials_or_network_side_effects(self):
        import importlib.util
        path = Path(__file__).resolve().parents[1] / 'live_integration_test.py'
        spec = importlib.util.spec_from_file_location('isolated_probe', path)
        module = importlib.util.module_from_spec(spec)
        with patch('os.getenv', side_effect=AssertionError('No credential access')), patch('socket.socket.connect', side_effect=AssertionError('No network')):
            spec.loader.exec_module(module)
        self.assertTrue(callable(module.main))

    def test_region_sm_type_and_max_six_requests(self):
        report, calls = self.probe()
        self.assertEqual(report['request_counts']['medical'], 3)
        self.assertEqual(report['request_counts']['kakao'], 3)
        self.assertEqual(len(calls), 6)
        self.assertEqual(calls[0][1]['Q0'], '경기도')
        # Hospital-list Q1 is a district name; resource STAGE2 uses the full
        # city/district. Keep response-address validation for exact scope.
        self.assertEqual(calls[0][1]['Q1'], '처인구')
        self.assertEqual(calls[1][1]['STAGE2'], '용인시 처인구')
        self.assertEqual(calls[2][1]['SM_TYPE'], 1)
        self.assertTrue(report['is_simulation'])

    def test_icu_cases_share_route_cache_and_keep_actual_engine_classifications(self):
        report, _ = self.probe()
        self.assertEqual(len(report['cases']['icu_not_required']['recommendations']), 3)
        self.assertEqual(len(report['cases']['icu_required']['recommendations']), 2)
        self.assertEqual(report['cases']['icu_required']['unmet_conditions'][0]['hospital_id'], 'SIM_0')
        self.assertEqual(report['cases']['procedure_1']['recommendations'], [])
        self.assertIn('source_time_missing', report['cases']['procedure_1']['unknown_information'][0]['reason_codes'])

    def test_stale_or_missing_source_never_filled_by_diagnostic_eta(self):
        for kwargs in ({'stale': True}, {'no_source': True}, {'failed_resources': True}):
            with self.subTest(kwargs=kwargs):
                report, calls = self.probe(**kwargs)
                self.assertEqual(report['cases']['icu_not_required']['recommendations'], [])
                self.assertEqual(len(report['cases']['icu_not_required']['unknown_information']), 3)
                self.assertEqual(len(report['eta_observations']), 3)
                self.assertTrue(all(row['purpose'] == 'transport_diagnostic_only' for row in report['eta_observations']))
                self.assertNotIn('DO_NOT_PRINT_PRIVATE_VALUE', json.dumps(report))

    def test_region_mismatch_is_quarantined_before_routes(self):
        report, _ = self.probe(outside=True)
        self.assertEqual(report['hospital_count'], 2)
        self.assertEqual(report['validation']['outside_region_ids'], ['SIM_0'])
        self.assertNotIn('SIM_0', [row['hospital_id'] for row in report['eta_observations']])

    def test_more_than_three_hospitals_does_not_expand_route_budget(self):
        report, calls = self.probe(count=5)
        self.assertEqual(report['request_counts']['kakao'], 3)
        self.assertTrue(report['eta_budget_skipped_ids'])
        self.assertEqual(len(calls), 6)

    def test_only_whitelisted_summary_is_saved_without_raw_messages_keys_or_overwrite(self):
        from live_integration_test import save_report
        report, _ = self.probe()
        serialized = json.dumps(report, ensure_ascii=False)
        for prohibited in ('offline-nmc-placeholder', 'offline-kakao-placeholder', '민감할 수 있는 원본 메시지 제외', 'Authorization', 'serviceKey=', 'raw_records'):
            self.assertNotIn(prohibited, serialized)
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'new.json'
            save_report(report, output)
            before = output.read_bytes()
            with self.assertRaises(FileExistsError):
                save_report(report, output)
            self.assertEqual(before, output.read_bytes())

    def test_http_errors_and_redirects_do_not_leak_private_exception(self):
        from live_integration_test import execute_probe
        report = execute_probe('offline-nmc-placeholder', 'offline-kakao-placeholder', http=Mock(side_effect=RuntimeError('secret URL serviceKey=PRIVATE')), clock=lambda: NOW, simulation=True)
        self.assertEqual(report['hospital_count'], 0)
        self.assertEqual(report['request_counts']['medical'], 3)
        self.assertEqual(report['request_counts']['kakao'], 0)
        self.assertNotIn('PRIVATE', json.dumps(report))

    def test_redirect_handler_denies_redirect_without_another_request(self):
        from live_integration_test import NoRedirect
        self.assertIsNone(NoRedirect().redirect_request(None, None, 302, 'redirect', {}, 'https://unapproved.example/'))

    def test_transport_rejects_other_regions_and_extra_pages_before_http(self):
        from live_integration_test import ProbeWire, ProbeError
        from regional_medical_api import API_BASE, OPERATIONS
        http = Mock()
        wire = ProbeWire('offline-placeholder', 'offline-placeholder', http=http, clock=lambda: NOW)
        for params in ({'pageNo': 2, 'numOfRows': 100},
                       {'pageNo': 1, 'numOfRows': 100, 'STAGE1': '서울특별시', 'STAGE2': '강남구'},
                       {'pageNo': 1, 'numOfRows': 100, 'STAGE1': '경기도', 'STAGE2': '용인시 처인구', 'SM_TYPE': 2}):
            with self.subTest(params=params), self.assertRaises(ProbeError):
                wire.medical_transport(API_BASE + OPERATIONS['severe'], params, 20)
        http.assert_not_called()

    def test_offline_and_plan_cli_never_load_env_or_connect(self):
        import live_integration_test as module
        with tempfile.TemporaryDirectory() as folder:
            with (patch.object(module, 'BASE_DIR', Path(folder)), patch('os.getenv', side_effect=AssertionError('No credential read')),
                  contextlib.redirect_stdout(io.StringIO()), patch('socket.socket.connect', side_effect=AssertionError('No network'))):
                self.assertEqual(module.main(['--plan']), 0)
                self.assertEqual(module.main([]), 0)
            files = list((Path(folder) / 'output').glob('*.json'))
            self.assertEqual(len(files), 1)
            self.assertTrue(json.loads(files[0].read_text(encoding='utf-8'))['is_simulation'])

    def test_existing_output_rejected_before_loading_env(self):
        import live_integration_test as module
        dotenv = types.ModuleType('dotenv')
        dotenv.load_dotenv = Mock(side_effect=AssertionError('No env access'))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'output').mkdir()
            output = root / 'output' / 'existing.json'
            output.write_text('preserved', encoding='utf-8')
            with patch.object(module, 'BASE_DIR', root), patch.dict(sys.modules, {'dotenv': dotenv}), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(module.main(['--live', '--output', str(output)]), 1)
            dotenv.load_dotenv.assert_not_called()
            self.assertEqual(output.read_text(encoding='utf-8'), 'preserved')

    def test_missing_credentials_are_explicitly_not_executed(self):
        from live_integration_test import execute_probe
        http = Mock(side_effect=AssertionError('No network'))
        report = execute_probe(None, None, http=http, clock=lambda: NOW)
        self.assertEqual(report['verification_status'], 'not_executed_missing_credentials')
        self.assertEqual(report['request_counts']['total'], 0)
        self.assertEqual(report['cases']['icu_required']['status'], 'not_run')
        self.assertEqual(report['cases']['icu_not_required']['recommendations'], [])
        http.assert_not_called()

    def test_live_cli_missing_credentials_saves_preflight_and_exits_nonzero(self):
        import live_integration_test as module
        dotenv = types.ModuleType('dotenv')
        dotenv.load_dotenv = Mock(return_value=False)
        with tempfile.TemporaryDirectory() as folder:
            with (patch.object(module, 'BASE_DIR', Path(folder)), patch.dict(sys.modules, {'dotenv': dotenv}),
                  patch('os.getenv', return_value=None), contextlib.redirect_stdout(io.StringIO())):
                self.assertEqual(module.main(['--live']), 2)
            files = list((Path(folder) / 'output').glob('*.json'))
            self.assertEqual(len(files), 1)
            report = json.loads(files[0].read_text(encoding='utf-8'))
            self.assertEqual(report['verification_status'], 'not_executed_missing_credentials')


if __name__ == '__main__':
    unittest.main()
