import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from nationwide_api_probe import build_approval_plan, execute_validation, main, BASE_DIR, ApprovedWire, mock_http
from live_integration_test import ProbeError
from regional_medical_api import API_BASE, OPERATIONS
from kakao_eta import API_URL as KAKAO_URL


class NationwideProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hospitals=json.loads((BASE_DIR/'hospital_api_nationwide.json').read_text(encoding='utf-8'))

    def test_plan_is_bounded_to_four_cases_and_local_530(self):
        plan=build_approval_plan(self.hospitals)
        self.assertEqual(plan['base_count'],530)
        self.assertEqual(set(plan['cases']),{'seoul','chuncheon','busan','border'})
        self.assertEqual(plan['limits']['medical_http_max'],16)
        self.assertEqual(plan['limits']['kakao_http_max'],18)
        self.assertEqual(plan['limits']['total_http_max'],34)
        self.assertEqual(plan['cases']['chuncheon']['kakao_http_max'],3)
        provinces={r['stage1'] for r in plan['cases']['border']['regions']}
        self.assertEqual(provinces,{'서울특별시','경기도'})

    def test_four_region_offline_matrix_uses_engine_and_never_network_or_env(self):
        with patch('socket.socket.connect',side_effect=AssertionError('network forbidden')),patch('os.getenv',side_effect=AssertionError('env forbidden')):
            report=execute_validation(self.hospitals,simulation=True)
        self.assertEqual(report['data_mode'],'offline_mock')
        self.assertEqual(report['actual_http_requests'],0)
        self.assertEqual(report['verification_status'],'offline_mock_verified')
        expected={'seoul':5,'chuncheon':3,'busan':5,'border':5}
        for area,row in report['regions'].items():
            baseline=row['cases']['icu_not_required']
            self.assertEqual(len(baseline['recommendations']),expected[area])
            self.assertEqual(baseline['resource_linked_count'],expected[area])
            durations=[h['eta']['duration_seconds'] for h in baseline['recommendations']]
            self.assertEqual(durations,sorted(durations))
            self.assertTrue(all(h['hospital_id'].startswith('SIM_') for h in baseline['recommendations']))
            self.assertEqual(row['cases']['procedure_1']['recommendations'],[])
            self.assertGreater(len(row['cases']['icu_required']['unknown_information']),0)
            self.assertEqual(row['cases']['icu_required']['unmet_conditions'],[])

    def test_wire_rejects_unapproved_region_pagination_and_repeated_request(self):
        plan=build_approval_plan(self.hospitals)
        transport=Mock(return_value=(200,b'<response/>'))
        wire=ApprovedWire(plan,'offline-key','offline-key',http=transport)
        with self.assertRaises(ProbeError):
            wire.medical_transport(API_BASE+OPERATIONS['resources'],{'pageNo':1,'numOfRows':100,'STAGE1':'제주특별자치도','STAGE2':'제주시'},20)
        self.assertEqual(transport.call_count,0)
        region=plan['regions'][0]
        params={'pageNo':1,'numOfRows':100,'STAGE1':region['stage1'],'STAGE2':region['stage2']}
        wire.medical_transport(API_BASE+OPERATIONS['resources'],params,20)
        with self.assertRaises(ProbeError): wire.medical_transport(API_BASE+OPERATIONS['resources'],params,20)
        with self.assertRaises(ProbeError): wire.medical_transport(API_BASE+OPERATIONS['resources'],{**params,'pageNo':2},20)
        self.assertEqual(transport.call_count,1)

    def test_wire_rejects_extra_medical_filters_and_route_waypoints(self):
        plan=build_approval_plan(self.hospitals)
        transport=Mock(return_value=(200,b'{}'))
        wire=ApprovedWire(plan,'offline-key','offline-key',http=transport)
        case=plan['cases']['seoul']
        p,h=case['development_position'],case['candidates'][0]
        params={'origin':f"{p['longitude']},{p['latitude']}",'destination':f"{h['longitude']},{h['latitude']}",
                'priority':'RECOMMEND','summary':'true','waypoints':'127,37'}
        with self.assertRaises(ProbeError): wire.kakao_transport(KAKAO_URL,params,15)
        r=case['regions'][0]
        params={'pageNo':1,'numOfRows':100,'STAGE1':r['stage1'],'STAGE2':r['stage2'],'QN':'extra'}
        with self.assertRaises(ProbeError): wire.medical_transport(API_BASE+OPERATIONS['resources'],params,20)
        transport.assert_not_called()

    def test_failed_medical_and_route_requests_remain_unknown_without_leak(self):
        def fail(*args): raise RuntimeError('serviceKey=PRIVATE_EXCEPTION_VALUE')
        report=execute_validation(self.hospitals,simulation=True,http=fail)
        self.assertNotIn('PRIVATE_EXCEPTION_VALUE',json.dumps(report))
        self.assertTrue(all(not area['cases']['icu_not_required']['recommendations'] for area in report['regions'].values()))
        self.assertEqual(report['http_counts']['kakao'],0)
        self.assertLessEqual(report['http_counts']['medical'],16)
        self.assertEqual(report['verification_status'],'offline_mock_incomplete')

    def test_live_requires_exact_approval_plan_before_env_or_network(self):
        with patch('os.getenv',side_effect=AssertionError('env forbidden')),patch('socket.socket.connect',side_effect=AssertionError('network forbidden')),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(['--live']),2)
            self.assertEqual(main(['--live','--approved-plan','wrong']),2)
            self.assertEqual(main(['--plan']),0)

    def test_report_excludes_patient_coordinates_headers_raw_records_and_repeated_http(self):
        report=execute_validation(self.hospitals,simulation=True)
        text=json.dumps(report)
        for name in ('Authorization','serviceKey=','raw_records','latitude','longitude'):
            self.assertNotIn(name,text)
        self.assertLessEqual(report['http_counts']['medical'],16)
        self.assertLessEqual(report['http_counts']['kakao'],20)
        self.assertEqual(len(report['requests']),report['http_counts']['total'])


if __name__=='__main__': unittest.main()
