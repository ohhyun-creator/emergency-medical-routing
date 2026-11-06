import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from offline_expansion_validation import run_validation, main


class OfflineExpansionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hospitals = json.loads(Path('hospital_api_nationwide.json').read_text(encoding='utf-8'))
        original = copy.deepcopy(cls.hospitals)
        with patch('socket.socket.connect', side_effect=AssertionError('네트워크 금지')) as network, \
             patch('os.getenv', side_effect=AssertionError('환경변수 열람 금지')) as environment:
            cls.report = run_validation(cls.hospitals)
            network.assert_not_called()
            environment.assert_not_called()
        if original != cls.hospitals:
            raise AssertionError('기본정보가 변경됐습니다')

    def test_four_real_geographies_have_fictional_data_and_no_network(self):
        self.assertEqual(self.report['actual_http_requests'], 0)
        self.assertEqual(self.report['base_count'], 530)
        self.assertEqual(self.report['data_mode'], 'offline_mock')
        expected = {'seoul': 20, 'chuncheon': 12, 'busan': 20, 'border': 20}
        for area, expected_count in expected.items():
            result = self.report['regions'][area]['baseline']
            self.assertEqual(result['counts']['evaluated'], expected_count)
            self.assertEqual(len(result['recommendations']), 5)
            self.assertTrue(all(h['hospital_id'].startswith('SIM_') for h in result['recommendations']))
            self.assertTrue(all(h['name'].startswith('가상') for h in result['recommendations']))
        regions = self.report['regions']['border']['baseline']['discovery']['medical_events']
        self.assertEqual({r['region']['stage1'] for r in regions}, {'서울특별시', '경기도'})

    def test_first_twenty_unmet_expand_to_more_candidates_in_all_areas(self):
        for area in self.report['regions'].values():
            result = area['first_twenty_unmet']
            self.assertEqual(result['counts']['evaluated'], 40)
            self.assertEqual(result['counts']['unmet_conditions'], 20)
            self.assertEqual(len(result['recommendations']), 5)
            durations = [h['eta']['duration_seconds'] for h in result['recommendations']]
            self.assertEqual(durations, sorted(durations))
            self.assertEqual(result['discovery']['rounds'][0]['recommendation_count'], 0)
            self.assertEqual(result['discovery']['rounds'][-1]['recommendation_count'], 5)
        rounds = self.report['regions']['chuncheon']['first_twenty_unmet']['discovery']['rounds']
        self.assertEqual([r['radius_km'] for r in rounds], [20, 50, 100, 100])
        self.assertEqual([r['candidate_count'] for r in rounds], [3, 12, 20, 40])

    def test_severe_unknown_does_not_become_unavailable_and_budgets_are_bounded(self):
        for area in self.report['regions'].values():
            severe = area['severe_no_source_time']
            self.assertEqual(severe['recommendations'], [])
            self.assertEqual(severe['counts']['unmet_conditions'], 0)
            self.assertEqual(severe['counts']['unknown_information'], severe['counts']['evaluated'])
            self.assertIn('source_time_missing', severe['unknown_reason_codes'])
            self.assertEqual(severe['discovery']['requests']['eta'], 0)
            self.assertEqual(area['medical_limit']['discovery']['stop_reason'], 'medical_request_limit')
            self.assertEqual(area['eta_limit']['discovery']['stop_reason'], 'eta_request_limit')
            self.assertEqual(area['candidate_limit']['discovery']['stop_reason'], 'candidate_limit')
            for result in area.values():
                limits, requests = result['discovery']['limits'], result['discovery']['requests']
                self.assertLessEqual(requests['medical'], limits['max_medical_requests'])
                self.assertLessEqual(requests['eta'], limits['max_eta_requests'])
                self.assertLessEqual(result['counts']['evaluated'], limits['max_candidates'])
                self.assertLessEqual(max(r['radius_km'] for r in result['discovery']['rounds']), 100)

    def test_saved_summary_has_no_coordinates_keys_or_original_medical_records(self):
        encoded = json.dumps(self.report)
        for key in ('latitude', 'longitude', 'raw_records', 'Authorization', 'serviceKey='):
            self.assertNotIn(key, encoded)

    def test_cli_saves_new_report_but_refuses_existing_file_and_live_flag(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'report.json'
            with patch('offline_expansion_validation.run_validation', return_value=self.report), \
                 patch('socket.socket.connect', side_effect=AssertionError('네트워크 금지')), \
                 contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(['--output', str(target)]), 0)
                content = target.read_bytes()
                self.assertEqual(main(['--output', str(target)]), 2)
                self.assertEqual(content, target.read_bytes())
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(['--live'])


if __name__ == '__main__':
    unittest.main()
