import contextlib
import copy
import io
import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from chuncheon_api_probe import build_plan, execute_probe, main
from nationwide_api_probe import ApprovedWire
from regional_medical_api import API_BASE, OPERATIONS
from live_integration_test import ProbeError
from kakao_eta import API_URL


class ChuncheonProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hospitals = json.loads(Path('hospital_api_nationwide.json').read_text(encoding='utf-8'))

    def test_plan_has_exact_four_regions_six_candidates_and_thirteen_budget(self):
        plan = build_plan(self.hospitals)
        self.assertEqual(plan['limits'], {'medical_http_max': 8, 'kakao_http_max': 5, 'total_http_max': 13})
        self.assertEqual(plan['radii_km'], [20, 50])
        self.assertEqual({(r['stage1'], r['stage2']) for r in plan['regions']}, {
            ('강원특별자치도', '춘천시'), ('강원특별자치도', '홍천군'),
            ('강원특별자치도', '화천군'), ('경기도', '가평군')})
        self.assertEqual([h['hospital_id'] for h in plan['cases']['chuncheon']['candidates']],
                         ['A2200033', 'A2200013', 'A2200009', 'E2200025', 'A2200014', 'A2100282'])
        self.assertEqual(plan['automatic_retries'], 0)

    def test_plan_fingerprint_changes_and_unapproved_regions_fail_closed(self):
        original = build_plan(self.hospitals)['fingerprint']
        with patch('nationwide_api_probe.KAKAO_URL', 'https://example.invalid/directions'):
            self.assertNotEqual(build_plan(self.hospitals)['fingerprint'], original)
        with patch('nationwide_api_probe.API_BASE', 'https://example.invalid/medical/'):
            self.assertNotEqual(build_plan(self.hospitals)['fingerprint'], original)
        rows = copy.deepcopy(self.hospitals)
        rows[0]['dutyName'] += ' changed'
        self.assertNotEqual(build_plan(rows)['fingerprint'], build_plan(self.hospitals)['fingerprint'])
        for row in rows:
            if row['hpid'] == 'A2200033': row['dutyAddr'] = '서울특별시 종로구 가상로'
        with self.assertRaises(ValueError): build_plan(rows)

    def test_live_never_loads_credentials_or_requests_without_exact_plan(self):
        with patch('socket.socket.connect', side_effect=AssertionError('Network forbidden')) as network, \
             patch('os.getenv', side_effect=AssertionError('Environment forbidden')) as environment, \
             patch('dotenv.load_dotenv', side_effect=AssertionError('Credential file forbidden')) as dotenv, \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(['--live']), 2)
            self.assertEqual(main(['--live', '--approved-plan', 'old-plan']), 2)
            self.assertEqual(main(['--plan']), 0)
            with self.assertRaises(ValueError): execute_probe(self.hospitals, simulation=False)
            network.assert_not_called()
            environment.assert_not_called()
            dotenv.assert_not_called()

    def test_offline_combines_engine_expands_and_caps_physical_calls_across_conditions(self):
        with patch('socket.socket.connect', side_effect=AssertionError('Network forbidden')) as network, \
             patch('os.getenv', side_effect=AssertionError('Environment forbidden')) as environment:
            report = execute_probe(self.hospitals)
            network.assert_not_called()
            environment.assert_not_called()
        self.assertEqual(report['actual_http_requests'], 0)
        self.assertEqual(report['http_counts'], {'medical': 8, 'kakao': 5, 'total': 13})
        normal = report['cases']['icu_not_required']
        self.assertEqual([r['radius_km'] for r in normal['discovery']['rounds']], [20, 50])
        self.assertEqual(normal['counts']['evaluated'], 6)
        self.assertEqual(len(normal['recommendations']), 5)
        self.assertTrue(all(h['hospital_id'].startswith('SIM_') for h in normal['recommendations']))
        self.assertEqual(report['cases']['procedure_1']['recommendations'], [])
        self.assertTrue(all(h['timestamps']['severe_conditions']['source_updated_at'] is None
                            for h in report['cases']['procedure_1']['unknown_information']))
        for forbidden in ('Authorization', 'serviceKey=', 'raw_records', 'latitude', 'longitude'):
            self.assertNotIn(forbidden, json.dumps(report))

    def test_failure_stays_unknown_does_not_retry_or_leak_error_body(self):
        http = Mock(side_effect=RuntimeError('serviceKey=PRIVATE_SENTINEL'))
        report = execute_probe(self.hospitals, http=http)
        self.assertEqual(report['http_counts']['medical'], 8)
        self.assertEqual(report['http_counts']['kakao'], 0)
        self.assertEqual(http.call_count, 8)
        self.assertNotIn('PRIVATE_SENTINEL', json.dumps(report))
        self.assertEqual(report['cases']['icu_not_required']['recommendations'], [])
        self.assertEqual(report['cases']['icu_not_required']['unmet_conditions'], [])
        self.assertGreater(len(report['cases']['icu_not_required']['unknown_information']), 0)

    def test_wire_blocks_outside_regions_retries_and_sixth_eta(self):
        plan = build_plan(self.hospitals)
        http = Mock(return_value=(200, b'{}'))
        wire = ApprovedWire(plan, 'offline-placeholder', 'offline-placeholder', http=http)
        params = {'STAGE1': '서울특별시', 'STAGE2': '종로구', 'pageNo': 1, 'numOfRows': 100}
        with self.assertRaises(ProbeError):
            wire.medical_transport(API_BASE + OPERATIONS['resources'], params, 20)
        case = plan['cases']['chuncheon']
        origin = case['development_position']
        for h in case['candidates'][:5]:
            p = {'origin': f"{origin['longitude']},{origin['latitude']}",
                 'destination': f"{h['longitude']},{h['latitude']}", 'priority': 'RECOMMEND', 'summary': 'true'}
            wire.kakao_transport(API_URL, p, 15)
        with self.assertRaises(ProbeError): wire.kakao_transport(API_URL, p, 15)
        h = case['candidates'][5]
        p['destination'] = f"{h['longitude']},{h['latitude']}"
        with self.assertRaises(ProbeError): wire.kakao_transport(API_URL, p, 15)
        self.assertEqual(http.call_count, 5)


if __name__ == '__main__': unittest.main()
