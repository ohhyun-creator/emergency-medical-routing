"""Four-area validation. Offline by default; live mode requires an approved plan.

The approval fingerprint is an execution scope check, not a substitute for the
user's permission. Never run --live before that permission has been received.
"""
import argparse
import copy
import hashlib
import json
import os
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote
from uuid import uuid4

from hospital_recommendation import PatientRequirements
from hospital_search import find_nearby_hospitals, resolve_region
from kakao_eta import API_URL as KAKAO_URL, EtaError, KakaoEtaClient
from live_integration_test import http_get, ProbeError, safe_report_text, save_report, summarize_hospital
from nationwide_recommendation import NationwideRecommender, SearchLimits
from regional_medical_api import API_BASE, OPERATIONS, MedicalApiClient
from regional_query_cache import RegionalQueryCache

BASE_DIR=Path(__file__).resolve().parent
DEVELOPMENT_CASES={
    'seoul':{'label':'서울 도심 개발 좌표','latitude':37.5665,'longitude':126.9780},
    'chuncheon':{'label':'춘천 도심 개발 좌표','latitude':37.8813,'longitude':127.7298},
    'busan':{'label':'부산 도심 개발 좌표','latitude':35.1796,'longitude':129.0756},
    'border':{'label':'서울·광명 경계 개발 좌표','latitude':37.4785,'longitude':126.8780},
}
CASE_FLAGS=(('icu_not_required',{}),('icu_required',{'needs_icu':True}),
            ('general_inpatient_required',{'needs_general_inpatient':True}),
            ('surgery_resource_required',{'needs_surgery_resources':True}),
            ('procedure_1',{'selected_procedures':('MKioskTy1',)}))
GROUPS=('recommendations','unmet_conditions','unknown_information','eta_failures','qualified_not_selected')


def utc_now():
    return datetime.now(timezone.utc)


def build_approval_plan(hospitals):
    cases={}
    regions=set()
    for name,point in DEVELOPMENT_CASES.items():
        search=find_nearby_hospitals(hospitals,point['latitude'],point['longitude'],
            search_radii_km=(10,),candidate_limit=5,final_limit=5)
        case_regions=search['regions']
        regions.update((r['stage1'],r['stage2']) for r in case_regions)
        cases[name]={'label':point['label'],'development_position':{k:point[k] for k in ('latitude','longitude')},
                     'regions':case_regions,'candidate_count':search['candidate_count'],
                     'candidates':[{k:h[k] for k in ('hospital_id','name','latitude','longitude')} for h in search['candidates']],
                     'medical_http_max':2*len(case_regions),'kakao_http_max':len(search['candidates'])}
    route_limit=sum(case['kakao_http_max'] for case in cases.values())
    plan={'version':'nationwide-probe-1','base_count':len(hospitals),
          'base_sha256':hashlib.sha256(json.dumps(hospitals,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
          'cases':cases,'regions':[{'stage1':a,'stage2':b} for a,b in sorted(regions)],
          'sm_types':[1],'radius_km':10,'max_candidates_per_case':5,
          'medical_pages_per_query':1,'page_size':100,'automatic_retries':0,'redirects':0,
          'limits':{'medical_http_max':2*len(regions),'kakao_http_max':route_limit,'total_http_max':2*len(regions)+route_limit}}
    plan['fingerprint']=hashlib.sha256(json.dumps(plan,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return plan


class ApprovedWire:
    def __init__(self, plan, nmc_key, kakao_key, *, http=None, clock=None):
        self.plan=copy.deepcopy(plan)
        self._nmc_key,self._kakao_key=nmc_key,kakao_key
        self.http=http or http_get
        self.clock=clock or utc_now
        self.records=[]
        self.counts={'medical':0,'kakao':0}
        self._seen=set()
        self._regions={(r['stage1'],r['stage2']) for r in plan['regions']}
        self._routes={}
        for name,case in plan['cases'].items():
            p=case['development_position']
            origin=f"{p['longitude']},{p['latitude']}"
            for h in case['candidates']:
                self._routes[(origin,f"{h['longitude']},{h['latitude']}")]=name

    def _perform(self, kind, identity, url, params, headers, timeout, scope):
        if identity in self._seen:
            raise ProbeError('repeat_request_blocked')
        if self.counts[kind]>=self.plan['limits'][kind+'_http_max']:
            raise ProbeError('request_budget_exhausted')
        self._seen.add(identity)
        self.counts[kind]+=1
        event={'kind':kind,**scope,'attempted_at_utc':self.clock().isoformat(),'status':'failed','http_status':None}
        self.records.append(event)
        started=time.perf_counter()
        try:
            status,body=self.http(url,params,headers,timeout)
            event['http_status']=status
            if not 200<=status<300:
                raise ProbeError('http_error',status)
            event['status']='http_success'
            return body
        except Exception as error:
            event['reason']=error.code if isinstance(error,ProbeError) and error.code in ('http_error','transport_error','response_too_large') else 'transport_error'
            if isinstance(error,ProbeError): event['http_status']=error.http_status
            raise ProbeError(event['reason'],event['http_status']) from None
        finally:
            event['elapsed_ms']=round((time.perf_counter()-started)*1000,3)
            event['completed_at_utc']=self.clock().isoformat()

    def medical_transport(self,url,params,timeout):
        operation=next((k for k in ('resources','severe') if url==API_BASE+OPERATIONS[k]),None)
        region=(params.get('STAGE1'),params.get('STAGE2'))
        allowed={'serviceKey','STAGE1','STAGE2','pageNo','numOfRows'}
        if operation=='severe': allowed.add('SM_TYPE')
        if set(params)-allowed:
            raise ProbeError('request_scope_rejected')
        if operation is None or region not in self._regions or params.get('pageNo')!=1 or params.get('numOfRows')!=100:
            raise ProbeError('request_scope_rejected')
        if operation=='severe' and params.get('SM_TYPE')!=1:
            raise ProbeError('request_scope_rejected')
        if not self._nmc_key: raise ProbeError('missing_credentials')
        safe_params=dict(params,serviceKey=unquote(self._nmc_key))
        return self._perform('medical',(operation,region),url,safe_params,{},min(timeout,20),
            {'source':operation,'region':dict(zip(('stage1','stage2'),region)),'sm_type':1 if operation=='severe' else None})

    def kakao_transport(self,url,params,timeout):
        route=(params.get('origin'),params.get('destination'))
        if set(params)!={'origin','destination','priority','summary'} or url!=KAKAO_URL or route not in self._routes or params.get('priority')!='RECOMMEND' or params.get('summary')!='true':
            raise ProbeError('request_scope_rejected')
        if route[0]==route[1]: raise ProbeError('same_origin_destination')
        if not self._kakao_key: raise ProbeError('missing_credentials')
        body=self._perform('kakao',('kakao',route),url,params,{'Authorization':'KakaoAK '+self._kakao_key},min(timeout,15),
                           {'case':self._routes[route]})
        try:
            return json.loads(body)
        except (TypeError,ValueError):
            raise ProbeError('invalid_json') from None

    # Interface declaration after review of http_get's NoRedirect/no-retry path.
    # Injected mock transports are trusted offline collaborators, never production
    # retrying clients. Arbitrary third-party transports require their own audit.
    medical_transport.single_http_no_redirect=True


class BatchEta:
    """Probe-only ephemeral reuse across condition cases at one development point.

    Preserve the initial timestamp. Expired/failing routes are not retried within
    an approved batch; the normal web entry point has no cross-request ETA cache.
    """
    def __init__(self,client,clock,simulation):
        self.client,self.clock=client,clock
        self.mode='offline_mock_kakao' if simulation else 'bounded_live_kakao'
        self.cache={}

    def get_eta(self,position,hospital):
        key=(position['latitude'],position['longitude'],hospital['hospital_id'],hospital['latitude'],hospital['longitude'])
        if key not in self.cache:
            try:
                result=self.client.get_eta(position,hospital)
                self.cache[key]=(self.clock(),result)
            except Exception:
                self.cache[key]=(self.clock(),None)
        when,result=self.cache[key]
        if result is None or not 0<=(self.clock()-when).total_seconds()<60:
            raise EtaError('route_unavailable')
        return copy.deepcopy(result)


def mock_http(hospitals,clock):
    """Public base geometry, fictional IDs/names/medical quantities/traffic."""
    region_rows={}
    for row in hospitals:
        region=resolve_region(row.get('dutyAddr'))
        if region:
            region_rows.setdefault((region['stage1'],region['stage2']),[]).append(row)
    def xml(rows):
        root=ET.Element('response')
        ET.SubElement(ET.SubElement(root,'header'),'resultCode').text='00'
        body=ET.SubElement(root,'body')
        items=ET.SubElement(body,'items')
        for row in rows:
            item=ET.SubElement(items,'item')
            for k,v in row.items():
                if v is not None: ET.SubElement(item,k).text=str(v)
        ET.SubElement(body,'pageNo').text='1'
        ET.SubElement(body,'totalCount').text=str(len(rows))
        return ET.tostring(root,encoding='utf-8')
    def transport(url,params,headers,timeout):
        if url.startswith(API_BASE):
            bases=region_rows.get((params.get('STAGE1'),params.get('STAGE2')),[])
            if url.endswith(OPERATIONS['resources']):
                rows=[{'hpid':r['hpid'],'hvec':'2','hvicc':'-1' if i%3==0 else None if i%3==1 else '2',
                       'hvgc':'4','hvoc':'1','hvs38':'100','hvidate':clock().isoformat()} for i,r in enumerate(bases)]
            else:
                rows=[{'hpid':r['hpid'],'MKioskTy1':'Y'} for r in bases]
            return 200,xml(rows)
        seed=int(hashlib.sha256(params['destination'].encode()).hexdigest()[:6],16)
        return 200,json.dumps({'routes':[{'result_code':0,'summary':{'duration':120+seed%600,'distance':1000+seed%3000}}]}).encode()
    return transport


def execute_validation(hospitals, *, simulation=True, approved_plan=None, nmc_key=None, kakao_key=None, http=None, clock=None):
    clock=clock or utc_now
    plan=build_approval_plan(hospitals)
    if not simulation and approved_plan!=plan['fingerprint']:
        raise ValueError('Explicit approval of this exact plan is required')
    if not simulation and (not nmc_key or not kakao_key):
        raise ValueError('Both credentials are required')
    bases=copy.deepcopy(hospitals)
    if simulation:
        for i,row in enumerate(bases):
            row['hpid']='SIM_'+row['hpid']
            row['dutyName']=f'가상 전국검증 병원 {i+1}'
        http=http or mock_http(bases,clock)
        nmc_key=kakao_key='offline-placeholder'
    wire=ApprovedWire(plan,nmc_key,kakao_key,http=http,clock=clock)
    client=MedicalApiClient(nmc_key,transport=wire.medical_transport,page_size=100,max_pages=1,severe_sm_type=1,clock=clock)
    client.mode='synthetic' if simulation else 'live_api'
    cache=RegionalQueryCache(client)
    report={'schema_version':'nationwide-validation-1','data_mode':'offline_mock' if simulation else 'live_api',
            'is_simulation':simulation,'plan_fingerprint':plan['fingerprint'],'started_at_utc':clock().isoformat(),
            'base_count':len(bases),'regions':{},'notice':'가상 결과와 실제 결과를 구분합니다. 자동차 ETA이며 실제 수용·수술 가능 여부는 미판정입니다.'}
    for name,case in plan['cases'].items():
        limits=SearchLimits(radii_km=(10,),initial_candidates=3,candidate_step=2,max_candidates=5,
                            max_medical_requests=case['medical_http_max'],max_eta_requests=case['kakao_http_max'])
        eta=BatchEta(KakaoEtaClient(wire.kakao_transport,clock=clock),clock,simulation)
        service=NationwideRecommender(bases,medical_client=client,eta_client=eta,cache=cache,limits=limits,simulation=simulation,clock=clock)
        area={'label':case['label'],'planned_regions':case['regions'],'cases':{}}
        for label,flags in CASE_FLAGS:
            result=service.recommend(PatientRequirements(**case['development_position'],**flags))
            all_hospitals=[h for group in GROUPS for h in result[group]]
            area['cases'][label]={'schema_version':result['schema_version'],'counts':result['counts'],
                'evaluated_at_utc':result['generated_at_utc'],'discovery':result['discovery'],
                'resource_linked_count':sum(h['medical_resources']['record_status']=='matched' for h in all_hospitals),
                'resource_source_time_checked_count':sum(h['medical_resources']['verification']['status']=='source_time_checked' for h in all_hospitals),
                'validation':{'duplicate_ids':result['validation']['search']['duplicate_ids'],
                              'invalid_coordinates_count':len(result['validation']['search']['invalid_coordinates'])},
                **{group:[summarize_hospital(h) for h in result[group]] for group in GROUPS}}
        report['regions'][name]=area
    report['requests']=wire.records
    report['http_counts']={**wire.counts,'total':sum(wire.counts.values())}
    report['actual_http_requests']=0 if simulation else sum(wire.counts.values())
    medical_verified=all(
        row['cases']['icu_not_required']['resource_linked_count']>0
        and all(event['status']=='success' for event in row['cases']['icu_not_required']['discovery']['medical_events'])
        for row in report['regions'].values())
    routes_verified=all(any(event['status']=='success' for case in row['cases'].values()
                           for event in case['discovery']['eta_events']) for row in report['regions'].values())
    complete=medical_verified and routes_verified
    report['verification_status']=('offline_mock_verified' if complete else 'offline_mock_incomplete') if simulation else (
        'live_api_exchanges_verified' if complete else 'incomplete_api_verification')
    report['verification_detail']={'medical_resources_linked_all_areas':medical_verified,
                                   'at_least_one_valid_route_per_area':routes_verified,
                                   'empty_recommendations_can_be_a_valid_medical_result':True}
    report['completed_at_utc']=clock().isoformat()
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',action='store_true')
    parser.add_argument('--live',action='store_true')
    parser.add_argument('--approved-plan',help='Fingerprint of the plan explicitly approved by the user')
    args=parser.parse_args(argv)
    try:
        hospitals=json.loads((BASE_DIR/'hospital_api_nationwide.json').read_text(encoding='utf-8'))
        plan=build_approval_plan(hospitals)
        if args.plan:
            print(json.dumps(plan,ensure_ascii=False,indent=2))
            return 0
        if args.live and args.approved_plan!=plan['fingerprint']:
            print(json.dumps({'status':'approval_required','plan_fingerprint':plan['fingerprint'],'limits':plan['limits']}))
            return 2
        nmc_key=kakao_key=None
        if args.live:
            from dotenv import load_dotenv
            load_dotenv(BASE_DIR/'.env',override=False,verbose=False)
            nmc_key,kakao_key=os.getenv('NMC_API_KEY'),os.getenv('KAKAO_REST_API_KEY')
            if not nmc_key or not kakao_key:
                print(json.dumps({'status':'missing_credentials','actual_http_requests':0}))
                return 2
        report=execute_validation(hospitals,simulation=not args.live,approved_plan=args.approved_plan,
                                  nmc_key=nmc_key,kakao_key=kakao_key)
        output=BASE_DIR/'output'/f"nationwide_{report['data_mode']}_{utc_now():%Y%m%dT%H%M%SZ}_{uuid4().hex[:8]}.json"
        output.parent.mkdir(exist_ok=True)
        save_report(report,output,secrets=(nmc_key,kakao_key))
        summary={'data_mode':report['data_mode'],'verification_status':report['verification_status'],'actual_http_requests':report['actual_http_requests'],
                 'http_counts':report['http_counts'],'output':output.name,
                 'regions':{name:{label:len(case['recommendations']) for label,case in row['cases'].items()} for name,row in report['regions'].items()}}
        print(safe_report_text(summary,(nmc_key,kakao_key)))
        return 0 if report['verification_status'] in ('offline_mock_verified','live_api_exchanges_verified') else 2
    except Exception as error:
        print(json.dumps({'status':'validation_failed','reason':type(error).__name__}))
        return 1


if __name__=='__main__':
    raise SystemExit(main())
