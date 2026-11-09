"""춘천 확대 검증 준비: 기본은 모의 실행이며 실제 호출은 별도 승인 후에만 허용."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4

import nationwide_api_probe as shared_probe
from hospital_recommendation import PatientRequirements
from hospital_search import find_nearby_hospitals, hospital_records
from kakao_eta import EtaError, KakaoEtaClient
from live_integration_test import safe_report_text, save_report, summarize_hospital
from nationwide_api_probe import ApprovedWire, BatchEta, GROUPS, mock_http, utc_now
from nationwide_recommendation import NationwideRecommender, SearchLimits
from regional_medical_api import MedicalApiClient
from regional_query_cache import RegionalQueryCache

BASE_DIR = Path(__file__).resolve().parent
POSITION = {'latitude': 37.8813, 'longitude': 127.7298}
ALLOWED_REGIONS = {('강원특별자치도', '춘천시'), ('강원특별자치도', '홍천군'),
                   ('강원특별자치도', '화천군'), ('경기도', '가평군')}
CONDITIONS = (('icu_not_required', {}), ('icu_required', {'needs_icu': True}),
              ('procedure_1', {'selected_procedures': ('MKioskTy1',)}))


def build_plan(hospitals):
    """인증정보 없이 로컬 기본정보로 정확한 승인 대상과 요청 예산을 계산한다."""
    bases = hospital_records(hospitals)
    search = find_nearby_hospitals(bases, **POSITION, search_radii_km=(50,), candidate_limit=6)
    regions = {(r['stage1'], r['stage2']) for r in search['regions']}
    if search['candidate_count'] != 6 or regions != ALLOWED_REGIONS:
        raise ValueError('Local candidate scope changed; review a new plan before execution')
    case = {'label': '춘천 공개 개발 좌표', 'development_position': POSITION.copy(),
            'regions': search['regions'], 'candidate_count': 6,
            'candidates': [{k: h[k] for k in ('hospital_id', 'name', 'latitude', 'longitude')}
                           for h in search['candidates']],
            'medical_http_max': 8, 'kakao_http_max': 5}
    plan = {'version': 'chuncheon-adaptive-probe-1', 'base_count': len(bases),
            'base_sha256': hashlib.sha256(json.dumps(bases, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
            'cases': {'chuncheon': case}, 'regions': search['regions'],
            'radii_km': [20, 50], 'max_candidates_per_case': 6,
            'conditions': [{'name': name, 'requirements': flags} for name, flags in CONDITIONS],
            'sm_types': [1], 'medical_pages_per_query': 1, 'page_size': 100,
            'automatic_retries': 0, 'redirects': 0,
            'limits': {'medical_http_max': 8, 'kakao_http_max': 5, 'total_http_max': 13}}
    # Use the same module constants that ApprovedWire validates at transmission.
    # Endpoints contain no credential query strings. Changing the target requires
    # a new approval fingerprint before credentials can be loaded by the CLI.
    plan['request_contract'] = {
        'method': 'GET',
        'resources': {'endpoint': shared_probe.API_BASE + shared_probe.OPERATIONS['resources'],
                      'pageNo': 1, 'numOfRows': 100},
        'severe': {'endpoint': shared_probe.API_BASE + shared_probe.OPERATIONS['severe'],
                   'pageNo': 1, 'numOfRows': 100, 'SM_TYPE': 1},
        'kakao': {'endpoint': shared_probe.KAKAO_URL, 'priority': 'RECOMMEND', 'summary': 'true'},
    }
    plan['fingerprint'] = hashlib.sha256(json.dumps(plan, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return plan


class LimitedBatchEta(BatchEta):
    """조건별 재평가에도 배치 전체의 실제 경로 요청은 최대 5회다."""
    def __init__(self, client, clock, simulation, wire):
        super().__init__(client, clock, simulation)
        self.wire = wire
        self.skipped = set()

    def get_eta(self, position, hospital):
        key = (position['latitude'], position['longitude'], hospital['hospital_id'],
               hospital['latitude'], hospital['longitude'])
        if key not in self.cache and self.wire.counts['kakao'] >= 5:
            self.skipped.add(hospital['hospital_id'])
            raise EtaError('route_unavailable')
        return super().get_eta(position, hospital)


def execute_probe(hospitals, *, simulation=True, approved_plan=None,
                  nmc_key=None, kakao_key=None, http=None, clock=None):
    if type(simulation) is not bool:
        raise ValueError('Explicit boolean simulation mode is required')
    plan = build_plan(hospitals)
    if not simulation and (approved_plan != plan['fingerprint'] or not nmc_key or not kakao_key):
        raise ValueError('Matching approval plan and both credentials are required')
    clock = clock or utc_now
    bases = hospital_records(hospitals)
    if simulation:
        for i, row in enumerate(bases):
            row['hpid'] = 'SIM_' + row['hpid']
            row['dutyName'] = f'가상 춘천검증 병원 {i + 1}'
        http = http or mock_http(bases, clock)
        nmc_key = kakao_key = 'offline-placeholder'
    wire = ApprovedWire(plan, nmc_key, kakao_key, http=http, clock=clock)
    medical = MedicalApiClient(nmc_key, transport=wire.medical_transport,
                               page_size=100, max_pages=1, severe_sm_type=1, clock=clock)
    medical.mode = 'synthetic' if simulation else 'live_api'
    cache = RegionalQueryCache(medical)
    eta = LimitedBatchEta(KakaoEtaClient(wire.kakao_transport, clock=clock), clock, simulation, wire)
    limits = SearchLimits(radii_km=(20, 50), initial_candidates=6, candidate_step=1,
                          max_candidates=6, max_medical_requests=8, max_eta_requests=5)
    service = NationwideRecommender(bases, medical_client=medical, eta_client=eta,
                                    cache=cache, limits=limits, clock=clock, simulation=simulation)
    report = {'schema_version': 'chuncheon-validation-1', 'plan_fingerprint': plan['fingerprint'],
              'data_mode': 'offline_mock' if simulation else 'live_api', 'is_simulation': simulation,
              'started_at_utc': clock().isoformat(), 'base_count': len(bases), 'cases': {},
              'approved_scope': {'regions': plan['regions'], 'radii_km': [20, 50],
                                 'candidate_limit': 6, 'limits': plan['limits']},
              'notice': '일반 자동차 ETA이며 구급차 도착시간이나 실제 환자 수용·수술 가능 여부를 확정하지 않습니다.'}
    for label, flags in CONDITIONS:
        result = service.recommend(PatientRequirements(**POSITION, **flags))
        hospitals_evaluated = [h for group in GROUPS for h in result[group]]
        report['cases'][label] = {
            'schema_version': result['schema_version'], 'counts': result['counts'],
            'evaluated_at_utc': result['generated_at_utc'], 'discovery': result['discovery'],
            'resource_linked_count': sum(h['medical_resources']['record_status'] == 'matched'
                                         for h in hospitals_evaluated),
            **{group: [summarize_hospital(h, eta) for h in result[group]] for group in GROUPS}}
    report['requests'] = wire.records
    report['http_counts'] = {**wire.counts, 'total': sum(wire.counts.values())}
    report['actual_http_requests'] = 0 if simulation else report['http_counts']['total']
    report['eta_budget_skipped_ids'] = sorted(eta.skipped)
    report['completed_at_utc'] = clock().isoformat()
    baseline = report['cases']['icu_not_required']
    verified = (baseline['resource_linked_count'] > 0 and bool(baseline['recommendations'])
                and all(e['status'] == 'success' for e in baseline['discovery']['medical_events']))
    report['verification_status'] = ('offline_mock_verified' if verified else 'offline_mock_incomplete') if simulation else (
        'live_api_exchanges_verified' if verified else 'incomplete_api_verification')
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', action='store_true')
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--approved-plan', help='사용자가 승인한 정확한 범위의 fingerprint')
    args = parser.parse_args(argv)
    try:
        hospitals = json.loads((BASE_DIR / 'hospital_api_nationwide.json').read_text(encoding='utf-8'))
        plan = build_plan(hospitals)
        if args.plan:
            print(json.dumps(plan, ensure_ascii=False, indent=2))
            return 0
        if args.live and args.approved_plan != plan['fingerprint']:
            print(json.dumps({'status': 'approval_required', 'plan_fingerprint': plan['fingerprint'],
                              'limits': plan['limits'], 'actual_http_requests': 0}))
            return 2
        nmc_key = kakao_key = None
        if args.live:
            from dotenv import load_dotenv
            load_dotenv(BASE_DIR / '.env', override=False, verbose=False)
            nmc_key, kakao_key = os.getenv('NMC_API_KEY'), os.getenv('KAKAO_REST_API_KEY')
            if not nmc_key or not kakao_key:
                print(json.dumps({'status': 'missing_credentials', 'actual_http_requests': 0}))
                return 2
        report = execute_probe(hospitals, simulation=not args.live, approved_plan=args.approved_plan,
                               nmc_key=nmc_key, kakao_key=kakao_key)
        output = BASE_DIR / 'output' / f"chuncheon_{report['data_mode']}_{utc_now():%Y%m%dT%H%M%SZ}_{uuid4().hex[:8]}.json"
        output.parent.mkdir(exist_ok=True)
        save_report(report, output, secrets=(nmc_key, kakao_key))
        print(safe_report_text({'status': report['verification_status'], 'output': output.name,
                                'actual_http_requests': report['actual_http_requests'],
                                'http_counts': report['http_counts']}, (nmc_key, kakao_key)))
        return 0 if report['verification_status'].endswith('_verified') else 2
    except Exception as error:
        print(json.dumps({'status': 'probe_failed', 'reason': type(error).__name__}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
