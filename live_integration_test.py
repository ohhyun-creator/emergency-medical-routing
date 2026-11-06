"""Bounded NMC/Kakao integration probe. Default mode is offline; --live is explicit.

Secrets are loaded only by main's live path. No URL, header, raw response, phone
number or free-text medical message is logged or written to the result file.
"""

import argparse
import copy
import json
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import unquote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4

from hospital_recommendation import PatientRequirements, recommend_from_nearby_data
from hospital_search import resolve_region
from kakao_eta import API_URL as KAKAO_URL, EtaError, KakaoEtaClient
from medical_data import normalize_dataset
from nearby_medical_data import build_nearby_medical_data
from regional_medical_api import API_BASE, OPERATIONS, MedicalApiClient, MedicalApiError

BASE_DIR = Path(__file__).resolve().parent
REGION = {"stage1": "경기도", "stage2": "용인시 처인구"}
HOSPITAL_LIST_DISTRICT = '처인구'
PLAN = {"medical_max": 3, "kakao_max": 3, "total_max": 6, "sm_types": [1],
        "page_size": 100, "max_pages_per_source": 1, "retries": 0, "redirects": 0}
CORE_FIELDS = ("emergency_beds", "icu_beds", "general_inpatient_beds", "operating_rooms")
CASE_FLAGS = (('icu_not_required', {}), ('icu_required', {'needs_icu': True}),
              ('general_inpatient_required', {'needs_general_inpatient': True}),
              ('surgery_resource_required', {'needs_surgery_resources': True}),
              ('procedure_1', {'selected_procedures': ('MKioskTy1',)}))


def utc_now():
    return datetime.now(timezone.utc)


class ProbeError(Exception):
    def __init__(self, code, http_status=None):
        super().__init__(code)
        self.code, self.http_status = code, http_status


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http_get(url, params, headers, timeout):
    """No retry/redirect; exceptions never retain or print request details."""
    try:
        request = Request(url + '?' + urlencode(params), headers=headers, method='GET')
        with build_opener(NoRedirect()).open(request, timeout=timeout) as response:
            body = response.read(2_000_001)
            if len(body) > 2_000_000:
                raise ProbeError('response_too_large')
            return response.status, body
    except HTTPError as error:
        raise ProbeError('http_error', error.code) from None
    except ProbeError:
        raise
    except Exception:
        raise ProbeError('transport_error') from None


class ProbeWire:
    def __init__(self, nmc_key, kakao_key, *, http, clock):
        self._nmc_key, self._kakao_key = nmc_key, kakao_key
        self.http, self.clock = http, clock
        self.records = []
        self.counts = {'hospitals': 0, 'resources': 0, 'severe': 0, 'kakao': 0}

    def _perform(self, kind, url, params, headers, timeout):
        limit = 3 if kind == 'kakao' else 1
        if self.counts[kind] >= limit:
            raise ProbeError('request_budget_exhausted')
        self.counts[kind] += 1
        entry = {'operation': kind, 'attempted_at_utc': self.clock().isoformat(), 'transport_status': 'failed', 'http_status': None}
        if kind != 'kakao':
            entry['region'] = REGION.copy()
        if kind == 'severe':
            entry['sm_type'] = 1
        self.records.append(entry)
        try:
            status, body = self.http(url, params, headers, timeout)
            entry['http_status'] = status
            if not 200 <= status < 300:
                raise ProbeError('http_error', status)
            entry['transport_status'] = 'success'
            if kind != 'kakao':
                try:
                    root = ET.fromstring(body)
                    for node in root.iter():
                        node.tag = node.tag.split('}')[-1]
                    code = root.findtext('.//resultCode') or root.findtext('.//returnReasonCode')
                    entry['api_result_code'] = code.strip() if code and re.fullmatch(r'[0-9]{1,4}', code.strip()) else None
                    entry['response_row_count'] = len(root.findall('.//items/item'))
                except (ET.ParseError, TypeError, ValueError):
                    entry['response_parse_status'] = 'invalid_xml'
            return body
        except Exception as error:
            entry['reason'] = error.code if isinstance(error, ProbeError) else 'transport_error'
            if isinstance(error, ProbeError) and error.http_status is not None:
                entry['http_status'] = error.http_status
            raise ProbeError(entry['reason'], entry['http_status']) from None
        finally:
            entry['completed_at_utc'] = self.clock().isoformat()

    def medical_transport(self, url, params, timeout):
        kinds = {API_BASE + value: key for key, value in OPERATIONS.items()}
        kind = kinds.get(url)
        if kind not in ('hospitals', 'resources', 'severe') or params.get('pageNo') != 1 or params.get('numOfRows') != 100:
            raise ProbeError('request_scope_rejected')
        params = dict(params)
        if kind == 'hospitals':
            # V13 p24: Q1 is a district query. The live combined city/district
            # value returned no rows; test the district spelling separately.
            # Returned addresses still must match the exact canonical REGION.
            params.update(Q0=REGION['stage1'], Q1=HOSPITAL_LIST_DISTRICT)
        elif params.get('STAGE1') != REGION['stage1'] or params.get('STAGE2') != REGION['stage2']:
            raise ProbeError('request_scope_rejected')
        if kind == 'severe' and params.get('SM_TYPE') != 1:
            raise ProbeError('request_scope_rejected')
        if not self._nmc_key:
            raise ProbeError('missing_credentials')
        # Supports a portal-encoded key without double URL encoding. Never log it.
        params['serviceKey'] = unquote(self._nmc_key)
        return self._perform(kind, url, params, {}, min(timeout, 20))

    def kakao_transport(self, url, params, timeout):
        if url != KAKAO_URL:
            raise ProbeError('request_scope_rejected')
        if not self._kakao_key:
            raise ProbeError('missing_credentials')
        body = self._perform('kakao', url, params, {'Authorization': 'KakaoAK ' + self._kakao_key}, min(timeout, 15))
        try:
            return json.loads(body)
        except (ValueError, TypeError):
            raise ProbeError('invalid_json') from None


class ScopedProbeClient(MedicalApiClient):
    def fetch_region_hospitals(self):
        # Existing complete-page parser; the injected transport enforces Q0/Q1.
        return self._fetch('hospitals', None)


class SnapshotProvider:
    severe_sm_type = 1

    def __init__(self, observations, *, simulation):
        self.observations = observations
        self.mode = 'synthetic' if simulation else 'live_api_snapshot'

    def _fetch(self, kind, region):
        if region != REGION:
            raise MedicalApiError('invalid_response')
        source = self.observations[kind]
        if source['status'] != 'success':
            raise MedicalApiError(source['reason'], copy.deepcopy(source['rows']))
        return copy.deepcopy(source['rows'])

    def fetch_resources(self, region):
        return self._fetch('resources', region)

    def fetch_severe(self, region):
        return self._fetch('severe', region)


class CachedEta:
    def __init__(self, wire):
        self.wire = wire
        self.client = KakaoEtaClient(wire.kakao_transport, clock=wire.clock)
        self.mode = 'bounded_live_kakao' if wire.http is http_get else 'offline_mock_kakao'
        self.cache, self.skipped = {}, set()

    def get_eta(self, position, hospital, *, purpose='medical_candidate'):
        hpid = hospital['hospital_id']
        signature = (position['latitude'], position['longitude'], hospital['latitude'], hospital['longitude'])
        if hpid in self.cache:
            row = self.cache[hpid]
            if row['signature'] != signature:
                raise EtaError('invalid_response')
            if row['status'] == 'failed':
                raise EtaError('route_unavailable')
            return copy.deepcopy(row['eta'])
        if len(self.cache) >= 3:
            self.skipped.add(hpid)
            raise EtaError('route_unavailable')
        row = {'hospital_id': hpid, 'name': hospital['name'], 'purpose': purpose, 'signature': signature,
               'status': 'failed', 'eta': None, 'reason': None}
        self.cache[hpid] = row
        try:
            row['eta'] = self.client.get_eta(position, hospital)
            row['status'] = 'success'
            return copy.deepcopy(row['eta'])
        except Exception as error:
            row['reason'] = str(error) if isinstance(error, EtaError) and str(error) in ('transport_error', 'invalid_response', 'route_unavailable', 'invalid_summary') else 'eta_query_failed'
            raise EtaError('route_unavailable') from None


def _safe_hpid(value):
    return isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,32}', value) is not None


def _numeric_raw(value):
    if value is None or type(value) is int:
        return value
    return value if isinstance(value, str) and re.fullmatch(r'\s*[+-]?[0-9]+\s*', value) else '[invalid_format_omitted]'


def summarize_hospital(hospital, eta_provider=None):
    reasons = sorted({code for check in hospital.get('checks', []) for code in check['reason_codes']})
    row = {'hospital_id': hospital['hospital_id'], 'name': hospital['name'],
           'classification': hospital.get('classification'), 'classification_label': hospital.get('classification_label'),
           'reason_codes': reasons, 'acceptance_status': 'not_assessed'}
    row['checks'] = [{key: check.get(key) for key in ('requirement', 'source_field', 'status', 'observed_value', 'usable_value', 'observed_state', 'reason_codes', 'message')} for check in hospital.get('checks', [])]
    resources = hospital['medical_resources']
    row['resources'] = {key: {'source_field': resources['items'][key]['source_field'],
                             'raw': _numeric_raw(resources['items'][key].get('raw')),
                             'status': resources['items'][key]['status'],
                             'effective_value': resources['items'][key].get('effective_value'),
                             'unknown_reasons': resources['items'][key].get('unknown_reasons', [])} for key in CORE_FIELDS}
    baseline = resources.get('baseline_capacity', {}).get('hvs38', {})
    row['general_inpatient_baseline_hvs38'] = {'raw': _numeric_raw(baseline.get('raw')), 'value': baseline.get('value'), 'not_available_beds': True}
    row['timestamps'] = {}
    for source in ('medical_resources', 'severe_conditions'):
        times = hospital[source]['timestamps']
        row['timestamps'][source] = {key: times.get(key) for key in ('source_updated_at', 'fetched_at', 'source_time_status', 'source_freshness', 'collection_freshness', 'source_timezone_assumption')}
    severe = hospital['severe_conditions']['items']['MKioskTy1']
    row['severe_item_1'] = {'state': severe['state'], 'effective_state': severe.get('effective_state'),
                          'condition_message_present': bool(severe.get('message_raw_fields')), 'message_content_omitted': True}
    if hospital.get('eta'):
        row['eta'] = copy.deepcopy(hospital['eta'])
    if hospital.get('rank') is not None:
        row['rank'] = hospital['rank']
    if hospital.get('route_status') == 'failed':
        row['route_failure_reason'] = 'request_budget_exhausted' if eta_provider and hospital['hospital_id'] in eta_provider.skipped else hospital.get('route_failure_reason')
    return row


def execute_probe(nmc_key, kakao_key, *, http=None, clock=None, simulation=False):
    if simulation and http is None:
        raise ValueError('Offline execution requires an explicit mock transport')
    clock = clock or utc_now
    wire = ProbeWire(nmc_key, kakao_key, http=http or http_get, clock=clock)
    started = clock().isoformat()
    sources, queries = {}, {}
    client = None
    if nmc_key:
        client = ScopedProbeClient(nmc_key, transport=wire.medical_transport, page_size=100, max_pages=1, severe_sm_type=1, clock=clock)
    for kind in ('hospitals', 'resources', 'severe'):
        source = {'status': 'failed', 'reason': 'missing_credentials', 'rows': []}
        if client:
            try:
                method = {'hospitals': lambda: client.fetch_region_hospitals(),
                          'resources': lambda: client.fetch_resources(REGION),
                          'severe': lambda: client.fetch_severe(REGION)}[kind]
                source.update(rows=method(), status='success', reason=None)
            except MedicalApiError as error:
                source.update(reason=error.code, rows=error.partial_records)
        sources[kind] = source
        queries[kind] = {'status': source['status'], 'reason': source['reason'], 'row_count': len(source['rows']),
                         'completed_at_utc': clock().isoformat(), 'region': REGION.copy()}
        if kind == 'severe':
            queries[kind].update(sm_type=1, scope='procedure_filtered', absence_means='unknown_not_N')

    outside, invalid, bases = [], [], []
    for row in sources['hospitals']['rows'] if sources['hospitals']['status'] == 'success' else []:
        if not isinstance(row, dict) or not _safe_hpid(row.get('hpid')):
            invalid.append('invalid_hpid')
        elif resolve_region(row.get('dutyAddr')) != REGION:
            outside.append(row['hpid'])
        else:
            bases.append(row)
    normalized = normalize_dataset(bases, [], [], now=clock())
    verified = [h for h in normalized['hospitals'] if h['identity_status'] == 'unique']
    routable = sorted([h for h in verified if h['coordinate_status'] == 'valid'], key=lambda h: h['hospital_id'])
    ids = {h['hospital_id'] for h in verified}
    for kind in ('resources', 'severe'):
        rows = sources[kind]['rows']
        reported_ids = [row.get('hpid') for row in rows if isinstance(row, dict) and _safe_hpid(row.get('hpid'))]
        queries[kind].update(matched_hospital_ids=sorted(ids & set(reported_ids)),
                             missing_hospital_ids=sorted(ids - set(reported_ids)),
                             unmatched_hospital_ids=sorted(set(reported_ids) - ids),
                             duplicate_ids=sorted({key for key in reported_ids if reported_ids.count(key) > 1}))
    report = {'schema_version': 'live-integration-1.0', 'is_simulation': simulation,
              'data_mode': 'offline_mock' if simulation else 'live_api', 'started_at_utc': started,
              'region': REGION.copy(), 'request_plan': PLAN.copy(), 'source_queries': queries,
              'hospital_count': len(verified), 'hospitals': [], 'cases': {},
              'validation': {'outside_region_ids': outside, 'invalid_hpid_count': len(invalid),
                             'duplicate_base_ids': normalized['validation']['hospitals']['duplicate_ids']},
              'credential_availability': {'nmc': bool(nmc_key), 'kakao': bool(kakao_key)},
              'notice': '일반 자동차 ETA이며 구급차의 실제 도착시간이 아닙니다. 실제 환자 수용·수술 가능 여부는 미판정입니다.'}
    eta = CachedEta(wire)
    if routable:
        anchor = routable[0]
        position = {'latitude': anchor['latitude'], 'longitude': anchor['longitude']}
        report['development_origin'] = {**position, 'anchor_hospital_id': anchor['hospital_id'],
                                        'source': 'verified_public_hospital_coordinate', 'not_patient_gps': True}
        nearby = build_nearby_medical_data(bases, **position, client=SnapshotProvider(sources, simulation=simulation),
                                          candidate_limit=max(3, len(bases)), final_limit=3, clock=clock)
        report['engine_status'] = 'executed'
        for name, flags in CASE_FLAGS:
            result = recommend_from_nearby_data(nearby, PatientRequirements(**position, **flags), eta_client=eta,
                                                recommendation_limit=3, clock=clock, simulation=simulation)
            report['cases'][name] = {'status': 'executed', 'patient_requirements': result['patient'],
                                     'evaluated_at_utc': result['generated_at_utc'], 'counts': result['counts'],
                                     **{key: [summarize_hospital(h, eta) for h in result[key]] for key in
                                        ('recommendations', 'unmet_conditions', 'unknown_information', 'eta_failures', 'qualified_not_selected')}}
        # These calls test transport only, never fill medical recommendation gaps.
        for hospital in nearby['candidates']:
            if len(eta.cache) >= 3:
                break
            if hospital['hospital_id'] not in eta.cache:
                try:
                    eta.get_eta(position, hospital, purpose='transport_diagnostic_only')
                except EtaError:
                    pass
        final = recommend_from_nearby_data(nearby, PatientRequirements(**position, selected_procedures=('MKioskTy1',)),
                                            eta_client=eta, recommendation_limit=3, clock=clock, simulation=simulation)
        # All hospitals appear in one of the final classifications. Store only
        # whitelisted observations, not the raw API/normalization payload.
        final_rows = [h for key in ('recommendations', 'unmet_conditions', 'unknown_information', 'eta_failures', 'qualified_not_selected') for h in final[key]]
        report['hospitals'] = [summarize_hospital(h, eta) for h in final_rows]
        report['resource_linked_count'] = sum(h['medical_resources']['record_status'] == 'matched' for h in final_rows)
        report['resource_source_time_checked_count'] = sum(h['medical_resources']['verification']['status'] == 'source_time_checked' for h in final_rows)
        report['all_four_resource_fields_reported_count'] = sum(all(h['medical_resources']['items'][key]['information_status'] == 'reported' for key in CORE_FIELDS) for h in final_rows)
    else:
        report.update(development_origin=None, resource_linked_count=0, resource_source_time_checked_count=0,
                      all_four_resource_fields_reported_count=0, engine_status='not_run_no_verified_hospital_coordinate')
        report['cases'] = {name: {'status': 'not_run', 'reason': 'no_verified_hospital_coordinate',
                                  'recommendations': [], 'unmet_conditions': [], 'unknown_information': [], 'eta_failures': []}
                           for name, flags in CASE_FLAGS}
    report['eta_observations'] = [{key: value for key, value in row.items() if key != 'signature'} for row in eta.cache.values()]
    report['eta_budget_skipped_ids'] = sorted(eta.skipped)
    report['requests'] = copy.deepcopy(wire.records)
    medical = sum(wire.counts[key] for key in ('hospitals', 'resources', 'severe'))
    report['request_counts'] = {'medical': medical, 'kakao': wire.counts['kakao'], 'total': medical + wire.counts['kakao']}
    complete = all(query['status'] == 'success' for query in queries.values()) and bool(verified) and any(row['status'] == 'success' for row in eta.cache.values())
    if simulation:
        report['verification_status'] = 'offline_mock_verified' if complete else 'offline_mock_incomplete'
    elif not nmc_key and not kakao_key:
        report['verification_status'] = 'not_executed_missing_credentials'
    elif not nmc_key or not kakao_key:
        report['verification_status'] = 'partial_missing_credentials'
    else:
        report['verification_status'] = 'api_exchange_verified' if complete else 'incomplete_api_verification'
    report['completed_at_utc'] = clock().isoformat()
    return report


def safe_report_text(report, secrets=()):
    encoded = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    for secret in secrets:
        if secret:
            for value in {secret, unquote(secret)}:
                encoded = encoded.replace(value, '[REDACTED]')
    return encoded


def save_report(report, output, *, secrets=()):
    output = Path(output)
    encoded = safe_report_text(report, secrets)
    with output.open('x', encoding='utf-8') as stream:
        stream.write(encoded + '\n')


def offline_http():
    """Small fictional fixture; never reads a real snapshot or credentials."""
    now = utc_now().isoformat()
    bases = [{'hpid': f'SIM_{i}', 'dutyName': f'가상 통합검증 병원 {i}', 'dutyAddr': '경기도 용인시 처인구 가상로 1',
              'wgs84Lat': str(37.24 + .001 * i), 'wgs84Lon': '127.214'} for i in range(3)]
    resources = [{'hpid': row['hpid'], 'hvec': '2', 'hvicc': '0' if i == 0 else '1', 'hvgc': '3', 'hvoc': '1', 'hvidate': now} for i, row in enumerate(bases)]
    severe = [{'hpid': bases[0]['hpid'], 'MKioskTy1': 'Y'}]
    def response(rows):
        root = ET.Element('response')
        ET.SubElement(ET.SubElement(root, 'header'), 'resultCode').text = '00'
        body = ET.SubElement(root, 'body')
        items = ET.SubElement(body, 'items')
        for row in rows:
            item = ET.SubElement(items, 'item')
            for key, value in row.items():
                ET.SubElement(item, key).text = value
        ET.SubElement(body, 'pageNo').text = '1'
        ET.SubElement(body, 'totalCount').text = str(len(rows))
        return ET.tostring(root, encoding='utf-8')
    def transport(url, params, headers, timeout):
        for kind, rows in (('hospitals', bases), ('resources', resources), ('severe', severe)):
            if url == API_BASE + OPERATIONS[kind]:
                return 200, response(rows)
        return 200, json.dumps({'routes': [{'result_code': 0, 'summary': {'duration': 600, 'distance': 3000}}]}).encode()
    return transport


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='Explicitly permit at most 3 NMC and 3 Kakao requests')
    parser.add_argument('--plan', action='store_true', help='Print request budget without loading credentials')
    parser.add_argument('--output', type=Path, help='New JSON under output/ only')
    args = parser.parse_args(argv)
    if args.plan:
        print(json.dumps({'region': REGION, **PLAN}, ensure_ascii=False))
        return 0
    mode = 'live' if args.live else 'offline_mock'
    path = args.output or BASE_DIR / 'output' / f'integration_{mode}_{utc_now():%Y%m%dT%H%M%SZ}_{uuid4().hex[:8]}.json'
    try:
        path = path.resolve()
        if path.parent != (BASE_DIR / 'output').resolve() or path.suffix.lower() != '.json':
            raise ValueError('Output must be a new .json directly under output/')
        if path.exists():
            raise FileExistsError('Output exists')
        if args.live:
            from dotenv import load_dotenv
            load_dotenv(BASE_DIR / '.env', override=False, verbose=False)
            nmc_key, kakao_key = os.getenv('NMC_API_KEY'), os.getenv('KAKAO_REST_API_KEY')
            report = execute_probe(nmc_key, kakao_key)
        else:
            nmc_key = kakao_key = None
            report = execute_probe('offline-placeholder', 'offline-placeholder', http=offline_http(), simulation=True)
        path.parent.mkdir(exist_ok=True)
        save_report(report, path, secrets=(nmc_key, kakao_key))
        summary = {key: report[key] for key in ('data_mode', 'verification_status', 'hospital_count', 'resource_linked_count', 'resource_source_time_checked_count', 'request_counts')}
        summary['output'] = path.name
        summary['source_queries'] = {key: {field: value for field, value in query.items() if field in ('status', 'reason', 'row_count')} for key, query in report['source_queries'].items()}
        print(safe_report_text(summary, (nmc_key, kakao_key)))
        return 0 if not args.live or report['verification_status'] == 'api_exchange_verified' else 2
    except Exception as error:
        # Do not print traceback, exception text, request object or environment.
        print(json.dumps({'status': 'runner_failed', 'reason': type(error).__name__}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
