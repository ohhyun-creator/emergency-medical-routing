"""오프라인 전용 전국 확대 검증. 실제 API/환경변수/인증파일을 사용하지 않는다."""
import argparse
import hashlib
import json
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from hospital_recommendation import PatientRequirements
from hospital_search import find_nearby_hospitals, hospital_records
from kakao_eta import KakaoEtaClient
from live_integration_test import summarize_hospital
from nationwide_recommendation import NationwideRecommender, SearchLimits
from nearby_medical_data import LocalMedicalDataClient

BASE_DIR = Path(__file__).resolve().parent
# 공개 개발 좌표만 사용한다. 실제 사용자 GPS나 환자 위치가 아니다.
DEVELOPMENT_POINTS = {
    'seoul': (37.5665, 126.9780),
    'chuncheon': (37.8813, 127.7298),
    'busan': (35.1796, 129.0756),
    'border': (37.4785, 126.8780),
}
SCENARIOS = ('baseline', 'first_twenty_unmet', 'severe_no_source_time',
             'medical_limit', 'eta_limit', 'candidate_limit')


class SyntheticMedicalClient(LocalMedicalDataClient):
    mode = 'synthetic'
    severe_sm_type = 1
    max_pages = 1


def _fixtures(hospitals, latitude, longitude, scenario, now):
    bases = hospital_records(hospitals)
    for i, row in enumerate(bases):
        row['hpid'] = 'SIM_' + row['hpid']
        row['dutyName'] = f'가상 확대검증 병원 {i + 1}'
    nearest = find_nearby_hospitals(bases, latitude, longitude,
                                  search_radii_km=(100,), candidate_limit=20)
    first_twenty = {h['hospital_id'] for h in nearest['candidates']}
    resources, severe = [], []
    for row in bases:
        zero = scenario in ('first_twenty_unmet', 'candidate_limit') and row['hpid'] in first_twenty
        resources.append({'hpid': row['hpid'], 'hvec': '0' if zero else '3',
                          'hvicc': '2', 'hvgc': '6', 'hvs38': '100', 'hvoc': '1',
                          'hvidate': now.isoformat(), '_fetched_at_utc': now.isoformat()})
        # Y를 가정해도 원천 갱신 시각은 만들지 않는다.
        severe.append({'hpid': row['hpid'], 'MKioskTy1': 'Y', '_fetched_at_utc': now.isoformat()})
    return bases, SyntheticMedicalClient(bases, resources, severe)


def _mock_eta(clock):
    def transport(url, params, timeout):
        # 가상 교통값은 직선거리와 독립적이다. 외부로 전송하지 않는다.
        seed = int(hashlib.sha256(params['destination'].encode()).hexdigest()[:8], 16)
        return {'routes': [{'result_code': 0, 'summary': {
            'duration': 180 + seed % 1800, 'distance': 1000 + seed % 9000}}]}
    client = KakaoEtaClient(transport, clock=clock)
    client.mode = 'offline_mock_kakao'
    return client


def run_validation(hospitals, *, now=None):
    """실제 엔진을 모의 제공자와 실행한다. 입력 기본정보는 변경하지 않는다."""
    now = now or datetime.now(timezone.utc)
    report = {'schema_version': 'offline-expansion-1', 'data_mode': 'offline_mock',
              'is_simulation': True, 'actual_http_requests': 0,
              'base_count': len(hospital_records(hospitals)), 'regions': {},
              'notice': '병원 위치 분포만 로컬 기본정보를 사용하며 의료정보와 자동차 ETA는 모두 가상입니다.'}
    for area, (latitude, longitude) in DEVELOPMENT_POINTS.items():
        scenarios = {}
        for scenario in SCENARIOS:
            bases, medical = _fixtures(hospitals, latitude, longitude, scenario, now)
            limits = SearchLimits()
            if scenario == 'medical_limit':
                limits = replace(limits, max_medical_requests=0)
            elif scenario == 'eta_limit':
                limits = replace(limits, max_eta_requests=2)
            elif scenario == 'candidate_limit':
                limits = replace(limits, max_candidates=20)
            service = NationwideRecommender(bases, medical_client=medical,
                                            eta_client=_mock_eta(lambda: now),
                                            limits=limits, clock=lambda: now, simulation=True)
            patient = PatientRequirements(latitude, longitude,
                selected_procedures=('MKioskTy1',) if scenario == 'severe_no_source_time' else ())
            result = service.recommend(patient)
            scenarios[scenario] = {
                'schema_version': result['schema_version'], 'counts': result['counts'],
                'evaluated_at_utc': result['generated_at_utc'], 'discovery': result['discovery'],
                'recommendations': [summarize_hospital(h) for h in result['recommendations']],
                'unknown_reason_codes': sorted({code for h in result['unknown_information']
                                               for reason in h['reasons'] for code in reason['codes']}),
                'acceptance_status': result['acceptance_status'],
            }
        report['regions'][area] = scenarios
    report['simulated_provider_requests'] = {
        kind: sum(case['discovery']['requests'][kind] for area in report['regions'].values()
                  for case in area.values()) for kind in ('medical', 'eta')}
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='기존 파일을 덮어쓰지 않는 신규 JSON 경로')
    args = parser.parse_args(argv)
    try:
        output = args.output or BASE_DIR / 'output' / (
            f'offline_expansion_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{uuid4().hex[:8]}.json')
        if output.exists() or output.suffix.lower() != '.json':
            raise ValueError('신규 JSON 경로만 허용합니다')
        hospitals = json.loads((BASE_DIR / 'hospital_api_nationwide.json').read_text(encoding='utf-8'))
        report = run_validation(hospitals)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('x', encoding='utf-8') as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write('\n')
        print(json.dumps({'data_mode': report['data_mode'], 'actual_http_requests': 0,
                          'output': output.name}, ensure_ascii=False))
        return 0
    except (OSError, ValueError) as error:
        print(json.dumps({'status': 'failed', 'reason': type(error).__name__}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
