"""Offline regressions for need-driven nationwide expansion."""
import copy
import unittest
from unittest.mock import patch

from hospital_recommendation import PatientRequirements
from nationwide_recommendation import NationwideRecommender, SearchLimits
from regional_medical_api import MedicalApiError
from regional_query_cache import RegionalQueryCache
from test_nationwide_recommendation import fixture, Clock, NOW


class ExpandedSearchTests(unittest.TestCase):
    def setUp(self):
        self.guard = patch('socket.socket.connect', side_effect=AssertionError('실제 네트워크 금지'))
        self.guard.start()
        self.addCleanup(self.guard.stop)

    def run_case(self, count, *, zero_before=0, limits=None, distances=None, failures=()):
        bases, rows, medical, routes = fixture(count)
        for i, base in enumerate(bases):
            # Approximately 111 km per latitude degree; no patient coordinates.
            base['wgs84Lat'] = 37 + (distances[i] if distances else i + 1) / 111.2
            base['wgs84Lon'] = 127
        for row in rows[:zero_before]:
            row['hvec'] = '0'
        def eta(position, hospital):
            index = int(hospital['hospital_id'].split('_')[-1])
            if index in failures:
                raise RuntimeError('모의 경로 실패')
            return {'duration_seconds': 1800 - index * 10, 'distance_m': 5000,
                    'fetched_at_utc': NOW.isoformat()}
        routes.get_eta.side_effect = eta
        service = NationwideRecommender(bases, medical_client=medical, eta_client=routes,
                                        limits=limits, simulation=True, clock=lambda: NOW)
        return service.recommend(PatientRequirements(37, 127)), medical, routes

    def test_service_defaults_start_with_twenty_and_never_exceed_100km(self):
        result, _, _ = self.run_case(25, distances=[1 + i * .1 for i in range(25)])
        self.assertEqual(result['counts']['evaluated'], 20)
        self.assertEqual(result['discovery']['limits']['radii_km'], (20, 50, 100))
        self.assertEqual(result['discovery']['limits']['max_candidates'], 60)
        self.assertEqual(result['discovery']['limits']['max_medical_requests'], 60)
        self.assertEqual(result['discovery']['limits']['max_eta_requests'], 40)
        with self.assertRaises(ValueError):
            SearchLimits(radii_km=(20, 101))

    def test_five_confirmed_routes_stop_without_filling_twenty(self):
        result, _, routes = self.run_case(8, distances=[1, 2, 3, 4, 6, 30, 31, 60])
        self.assertEqual(result['counts']['evaluated'], 5)
        self.assertEqual(result['search']['search_radius_km'], 20)
        self.assertEqual(len(result['discovery']['rounds']), 1)
        self.assertEqual(result['discovery']['stop_reason'], 'target_reached')
        self.assertEqual(routes.get_eta.call_count, 5)

    def test_first_twenty_unmet_expand_and_rank_farther_faster_routes(self):
        result, medical, routes = self.run_case(35, zero_before=20,
                                                distances=[1 + i * .1 for i in range(35)])
        self.assertEqual([r['candidate_limit'] for r in result['discovery']['rounds']], [20, 40])
        self.assertEqual([h['hospital_id'] for h in result['recommendations']],
                         ['SIM_34', 'SIM_33', 'SIM_32', 'SIM_31', 'SIM_30'])
        self.assertEqual(len(result['unmet_conditions']), 20)
        self.assertEqual(medical.fetch_resources.call_count, 1)
        self.assertEqual(medical.fetch_severe.call_count, 1)
        self.assertEqual(routes.get_eta.call_count, 15)

    def test_radius_expands_only_while_recommendations_are_insufficient(self):
        result, _, _ = self.run_case(7, distances=[1, 2, 3, 25, 30, 60, 70])
        self.assertEqual([r['radius_km'] for r in result['discovery']['rounds']], [20, 50])
        self.assertEqual(len(result['recommendations']), 5)
        result, _, _ = self.run_case(7, zero_before=3, distances=[1, 2, 3, 25, 30, 60, 70])
        self.assertEqual([r['radius_km'] for r in result['discovery']['rounds']], [20, 50, 100])
        self.assertEqual(len(result['recommendations']), 4)
        self.assertEqual(result['discovery']['stop_reason'], 'radius_limit')

    def test_medical_budget_stops_expansion_and_explains_unknown(self):
        result, medical, routes = self.run_case(30, limits=SearchLimits(max_medical_requests=0))
        self.assertEqual(result['discovery']['stop_reason'], 'medical_request_limit')
        self.assertEqual(len(result['discovery']['rounds']), 1)
        self.assertEqual(result['discovery']['requests']['total'], 0)
        self.assertGreater(len(result['unknown_information']), 0)
        self.assertEqual(result['unmet_conditions'], [])
        medical.fetch_resources.assert_not_called()
        routes.get_eta.assert_not_called()

    def test_eta_budget_and_candidate_budget_have_distinct_reasons(self):
        result, _, routes = self.run_case(30, limits=SearchLimits(max_eta_requests=2))
        self.assertEqual(result['discovery']['stop_reason'], 'eta_request_limit')
        self.assertEqual(routes.get_eta.call_count, 2)
        self.assertEqual(len(result['recommendations']), 2)
        result, _, routes = self.run_case(30, zero_before=30,
                                         distances=[1 + i * .1 for i in range(30)],
                                         limits=SearchLimits(max_candidates=20))
        self.assertEqual(result['discovery']['stop_reason'], 'candidate_limit')
        self.assertEqual(result['counts']['evaluated'], 20)
        routes.get_eta.assert_not_called()

    def test_route_failures_allow_more_candidates_without_retries(self):
        result, _, routes = self.run_case(30, distances=[1 + i * .1 for i in range(30)],
                                         failures=tuple(range(18)))
        self.assertEqual([r['recommendation_count'] for r in result['discovery']['rounds']], [2, 5])
        self.assertEqual(routes.get_eta.call_count, 30)
        self.assertEqual(len(result['eta_failures']), 18)


class ExpandedCacheTests(unittest.TestCase):
    def test_raw_values_and_timestamps_survive_cache_without_mutation(self):
        _, rows, medical, _ = fixture(1)
        original = copy.deepcopy(rows)
        clock = Clock()
        cache = RegionalQueryCache(medical, monotonic=clock.monotonic)
        region = {'stage1': '서울특별시', 'stage2': '구로구'}
        fetched = cache.new_session(2).fetch_resources(region)
        fetched[0]['hvec'] = '999'
        clock.advance(30)
        session = cache.new_session(2)
        cached = session.fetch_resources(region)
        self.assertEqual(cached, original)
        self.assertEqual(session.events[0]['cache_status'], 'hit')
        self.assertEqual(session.events[0]['cache_age_seconds'], 30)

    def test_expired_cache_failure_is_explicit_and_never_returns_old_success(self):
        _, _, medical, _ = fixture(1)
        clock = Clock()
        cache = RegionalQueryCache(medical, ttl_seconds=60, monotonic=clock.monotonic)
        region = {'stage1': '서울특별시', 'stage2': '구로구'}
        cache.new_session(2).fetch_resources(region)
        clock.advance(61)
        medical.fetch_resources.side_effect = MedicalApiError('transport_error')
        session = cache.new_session(2)
        with self.assertRaises(MedicalApiError) as caught:
            session.fetch_resources(region)
        self.assertEqual(caught.exception.partial_records, [])
        self.assertEqual(session.events[0]['status'], 'failed')
        self.assertEqual(session.events[0]['cache_status'], 'expired')
        self.assertEqual(session.events[0]['reason'], 'transport_error')
        with self.assertRaises(MedicalApiError):
            session.fetch_resources(region)
        self.assertEqual(medical.fetch_resources.call_count, 2)


if __name__ == '__main__':
    unittest.main()
