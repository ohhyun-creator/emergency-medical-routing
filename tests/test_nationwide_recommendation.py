"""Fictional providers; real network and credentials are never used."""
import copy
import json
import threading
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

from hospital_recommendation import PatientRequirements
from kakao_eta import EtaError
from regional_medical_api import MedicalApiError, MedicalApiClient
from nationwide_recommendation import NationwideRecommender, SearchLimits, recommend_for_location
from regional_query_cache import RegionalQueryCache

NOW = datetime(2026, 11, 6, 3, tzinfo=timezone.utc)


class Clock:
    def __init__(self):
        self.value = NOW
        self.seconds = 0
    def now(self):
        return self.value
    def monotonic(self):
        return self.seconds
    def advance(self, seconds):
        self.seconds += seconds
        self.value += timedelta(seconds=seconds)


def fixture(count=8):
    bases = [{'hpid': f'SIM_{i}', 'dutyName': f'가상 병원 {i}',
              'dutyAddr': '서울특별시 구로구 가상로',
              'wgs84Lat': 37.48 + i * .004, 'wgs84Lon': 126.88} for i in range(count)]
    rows = [{'hpid': b['hpid'], 'hvec': '2', 'hvicc': '1', 'hvgc': '3', 'hvoc': '1',
             'hvs38': '100', 'hvidate': NOW.isoformat(), '_fetched_at_utc': NOW.isoformat()} for b in bases]
    medical = Mock()
    medical.mode, medical.severe_sm_type, medical.max_pages = 'synthetic', 1, 1
    medical.fetch_resources.side_effect = lambda region: copy.deepcopy(rows)
    medical.fetch_severe.return_value = [{'hpid': b['hpid'], 'MKioskTy1': 'Y', '_fetched_at_utc': NOW.isoformat()} for b in bases]
    routes = Mock()
    routes.mode = 'offline_mock_kakao'
    routes.get_eta.side_effect = lambda pos, h: {'duration_seconds': 600 - int(h['hospital_id'].split('_')[-1]) * 20,
                                                 'distance_m': 1000, 'fetched_at_utc': NOW.isoformat()}
    return bases, rows, medical, routes


class NationwideRecommendationTests(unittest.TestCase):
    def service(self, bases, medical, routes, **kwargs):
        return NationwideRecommender(bases, medical_client=medical, eta_client=routes,
                                    clock=kwargs.pop('clock', lambda: NOW), simulation=True, **kwargs)

    def test_expand_after_unmet_candidates_reuses_region_and_sorts_eta(self):
        bases, rows, medical, routes = fixture()
        for row in rows[:3]:
            row['hvec'] = '0'
        service = self.service(bases, medical, routes,
                               limits=SearchLimits(radii_km=(5,), initial_candidates=3, candidate_step=3, max_candidates=8))
        result = recommend_for_location(37.479, 126.88, service=service)
        self.assertEqual(result['schema_version'], 'recommendations-1.0')
        self.assertEqual([h['hospital_id'] for h in result['recommendations']], ['SIM_7','SIM_6','SIM_5','SIM_4','SIM_3'])
        self.assertEqual(len(result['unmet_conditions']), 3)
        self.assertEqual(medical.fetch_resources.call_count, 1)
        self.assertEqual(medical.fetch_severe.call_count, 1)
        self.assertEqual(routes.get_eta.call_count, 5)
        self.assertGreater(len(result['discovery']['rounds']), 1)

    def test_route_failures_expand_without_retrying_failed_hospital(self):
        bases, rows, medical, routes = fixture(7)
        original = routes.get_eta.side_effect
        def route(pos, h):
            if h['hospital_id'] in ('SIM_0','SIM_1'):
                raise EtaError('route_unavailable')
            return original(pos,h)
        routes.get_eta.side_effect = route
        result = self.service(bases,medical,routes).recommend(PatientRequirements(37.479,126.88))
        self.assertEqual(len(result['recommendations']), 5)
        self.assertEqual(routes.get_eta.call_count, 7)
        self.assertEqual(len(result['eta_failures']), 2)

    def test_medical_and_route_request_limits_are_explicit(self):
        bases, rows, medical, routes = fixture()
        service = self.service(bases,medical,routes,limits=SearchLimits(max_medical_requests=1,max_eta_requests=2))
        result = service.recommend(PatientRequirements(37.479,126.88))
        self.assertLessEqual(medical.fetch_resources.call_count+medical.fetch_severe.call_count, 1)
        self.assertEqual(routes.get_eta.call_count, 2)
        self.assertIn('eta_request_limit', result['discovery']['limit_reasons'])
        self.assertIn('medical_request_limit', result['discovery']['limit_reasons'])

    def test_same_position_is_unknown_route_and_does_not_call_eta(self):
        bases, rows, medical, routes = fixture(1)
        result = self.service(bases,medical,routes).recommend(PatientRequirements(37.48,126.88))
        routes.get_eta.assert_not_called()
        self.assertEqual(result['recommendations'], [])
        self.assertEqual(result['eta_failures'][0]['route_failure_reason'], 'same_origin_destination')

    def test_stale_missing_negative_and_missing_severe_time_remain_unknown(self):
        bases, rows, medical, routes = fixture(3)
        rows[0]['hvidate'] = (NOW-timedelta(hours=2)).isoformat()
        rows[1].pop('hvicc')
        rows[2]['hvicc'] = '-1'
        result=self.service(bases,medical,routes).recommend(PatientRequirements(37.479,126.88,needs_icu=True))
        self.assertEqual(len(result['unknown_information']), 3)
        routes.get_eta.assert_not_called()
        result=self.service(*[bases,medical,routes]).recommend(PatientRequirements(37.479,126.88,selected_procedures=('MKioskTy1',)))
        self.assertEqual(result['recommendations'], [])
        self.assertTrue(all(h['severe_conditions']['timestamps']['source_updated_at'] is None for h in result['unknown_information']))

    def test_boundaries_and_duplicate_ids_keep_geographic_search(self):
        bases, rows, medical, routes=fixture(3)
        bases[1]['dutyAddr']='경기도 광명시 가상로'
        bases.append(copy.deepcopy(bases[2]))
        def regional(region):
            return [copy.deepcopy(r) for r,b in zip(rows,bases) if b['dutyAddr'].startswith(region['stage1']+' '+region['stage2'])]
        medical.fetch_resources.side_effect=regional
        medical.fetch_severe.return_value=[]
        result=self.service(bases,medical,routes).recommend(PatientRequirements(37.479,126.88))
        self.assertEqual({h['hospital_id'] for h in result['recommendations']},{'SIM_0','SIM_1'})
        self.assertEqual({x.args[0]['stage1'] for x in medical.fetch_resources.call_args_list},{'서울특별시','경기도'})
        self.assertIn('SIM_2',result['validation']['search']['duplicate_ids'])

    def test_radius_and_candidate_caps_and_empty_area_are_reported(self):
        bases, rows, medical, routes=fixture()
        for row in rows: row['hvec']='0'
        result=self.service(bases,medical,routes,limits=SearchLimits(radii_km=(1,),initial_candidates=2,max_candidates=2)).recommend(PatientRequirements(37.479,126.88))
        self.assertIn('candidate_limit',result['discovery']['limit_reasons'])
        self.assertLessEqual(result['counts']['evaluated'],2)
        empty=self.service(bases,medical,routes,limits=SearchLimits(radii_km=(1,))).recommend(PatientRequirements(33,126))
        self.assertEqual(empty['recommendations'],[])
        self.assertIn('radius_limit',empty['discovery']['limit_reasons'])

    def test_invalid_input_and_multi_page_client_fail_before_requests(self):
        bases,rows,medical,routes=fixture()
        service=self.service(bases,medical,routes)
        with self.assertRaises(ValueError): recommend_for_location(float('nan'),126,service=service)
        with self.assertRaises(ValueError): SearchLimits(max_candidates=0)
        medical.max_pages=2
        with self.assertRaises(ValueError): self.service(bases,medical,routes)
        medical.fetch_resources.assert_not_called()

    def test_return_rechecks_freshness_after_route_delay(self):
        bases,rows,medical,routes=fixture(1)
        clock=Clock()
        rows[0]['hvidate']=(NOW-timedelta(minutes=59)).isoformat()
        def delayed(*args):
            clock.advance(120)
            return {'duration_seconds':60,'distance_m':100,'fetched_at_utc':clock.now().isoformat()}
        routes.get_eta.side_effect=delayed
        result=self.service(bases,medical,routes,clock=clock.now).recommend(PatientRequirements(37.479,126.88))
        self.assertEqual(result['recommendations'],[])
        self.assertEqual(len(result['unknown_information']),1)


class RegionalCacheTests(unittest.TestCase):
    def test_default_live_transport_is_rejected_before_network(self):
        client=MedicalApiClient('offline-placeholder',max_pages=1)
        with patch('socket.socket.connect',side_effect=AssertionError('Network forbidden')):
            with self.assertRaises(ValueError): RegionalQueryCache(client)

    def test_waiting_thread_reuses_fresh_cache_after_lock_acquisition(self):
        bases,rows,medical,routes=fixture(1)
        clock=Clock()
        entered=threading.Event()
        def ticks():
            value=clock.monotonic()
            if threading.current_thread().name=='waiting-cache': entered.set()
            return value
        cache=RegionalQueryCache(medical,monotonic=ticks)
        region={'stage1':'서울특별시','stage2':'구로구'}
        errors=[]
        def worker():
            try: cache.new_session(2).fetch_resources(region)
            except Exception as error: errors.append(type(error).__name__)
        with cache._lock:
            thread=threading.Thread(target=worker,name='waiting-cache')
            thread.start()
            self.assertTrue(entered.wait(2))
            clock.advance(5)
            cache.new_session(2).fetch_resources(region)
        thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors,[])
        self.assertEqual(medical.fetch_resources.call_count,1)

    def test_refresh_cache_size_and_zero_ttl_are_bounded(self):
        bases,rows,medical,routes=fixture(1)
        cache=RegionalQueryCache(medical,max_entries=1)
        a={'stage1':'서울특별시','stage2':'구로구'}
        b={'stage1':'경기도','stage2':'광명시'}
        cache.new_session(2).fetch_resources(a)
        cache.new_session(2,refresh=True).fetch_resources(a)
        cache.new_session(2).fetch_resources(b)
        cache.new_session(2).fetch_resources(a)
        self.assertEqual(medical.fetch_resources.call_count,4)
        self.assertEqual(len(cache._entries),1)
        cache=RegionalQueryCache(medical,ttl_seconds=0)
        cache.new_session(2).fetch_resources(a)
        cache.new_session(2).fetch_resources(a)
        self.assertEqual(medical.fetch_resources.call_count,6)

    def test_cross_request_cache_expires_and_keeps_original_collection_time(self):
        bases,rows,medical,routes=fixture(1)
        clock=Clock()
        cache=RegionalQueryCache(medical,ttl_seconds=60,monotonic=clock.monotonic)
        service=NationwideRecommender(bases,medical_client=medical,eta_client=routes,cache=cache,simulation=True,clock=clock.now)
        one=service.recommend(PatientRequirements(37.479,126.88))
        clock.advance(30)
        two=service.recommend(PatientRequirements(37.479,126.88))
        self.assertEqual(medical.fetch_resources.call_count,1)
        self.assertEqual(one['recommendations'][0]['medical_resources']['timestamps']['fetched_at'],two['recommendations'][0]['medical_resources']['timestamps']['fetched_at'])
        self.assertEqual(two['discovery']['requests']['medical'],0)
        self.assertEqual(routes.get_eta.call_count,2)  # GPS/ETA is never shared across requests.
        clock.advance(31)
        medical.fetch_resources.side_effect=MedicalApiError('transport_error')
        three=service.recommend(PatientRequirements(37.479,126.88))
        self.assertEqual(medical.fetch_resources.call_count,2)
        self.assertEqual(three['recommendations'],[])

    def test_explicit_region_mapping_and_provider_isolation(self):
        bases,rows,medical,routes=fixture(1)
        bases[0]['dutyAddr']='강원특별자치도 춘천시 가상로'
        mapping={('강원특별자치도','춘천시'):('강원도','춘천시')}
        cache=RegionalQueryCache(medical,region_mapping=mapping)
        service=NationwideRecommender(bases,medical_client=medical,eta_client=routes,cache=cache,simulation=True,clock=lambda:NOW)
        result=service.recommend(PatientRequirements(37.479,126.88))
        self.assertEqual(medical.fetch_resources.call_args.args[0],{'stage1':'강원도','stage2':'춘천시'})
        self.assertEqual(result['recommendations'][0]['region']['stage1'],'강원특별자치도')
        with self.assertRaises(ValueError):
            NationwideRecommender(bases,medical_client=Mock(),eta_client=routes,cache=cache)

    def test_failed_query_is_not_retried_during_expansion(self):
        bases,rows,medical,routes=fixture(8)
        medical.fetch_resources.side_effect=MedicalApiError('transport_error')
        result=NationwideRecommender(bases,medical_client=medical,eta_client=routes,simulation=True,clock=lambda:NOW).recommend(PatientRequirements(37.479,126.88))
        self.assertEqual(medical.fetch_resources.call_count,1)
        self.assertEqual(result['recommendations'],[])
        self.assertEqual(len(result['unknown_information']),8)


if __name__=='__main__': unittest.main()
