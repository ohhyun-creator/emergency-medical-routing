"""Bounded nationwide orchestration; all medical decisions stay in the existing engine.

Importing this module never loads credentials, performs I/O or constructs a live
transport. Medical providers must be single-page, no-retry providers. The live
probe additionally enforces limits on every HTTP exchange.
"""
import copy
import math
import time
from dataclasses import asdict, dataclass

from hospital_recommendation import PatientRequirements, recommend_from_nearby_data
from hospital_search import hospital_records
from kakao_eta import EtaError, parse_eta_response
from medical_data import FreshnessPolicy
from nearby_medical_data import build_nearby_medical_data, evaluation_clock
from regional_query_cache import RegionalQueryCache


@dataclass(frozen=True)
class SearchLimits:
    radii_km: tuple = (20,50,100)
    initial_candidates: int = 20
    candidate_step: int = 20
    max_candidates: int = 60
    recommendation_limit: int = 5
    max_medical_requests: int = 60
    max_eta_requests: int = 40

    def __post_init__(self):
        radii=tuple(self.radii_km)
        if not radii or any(type(r) not in (int,float) or not math.isfinite(r) or r<=0 or r>100 for r in radii):
            raise ValueError('Radii must be finite, positive and at most 100 km')
        if any(a>=b for a,b in zip(radii,radii[1:])):
            raise ValueError('Radii must strictly increase')
        for name in ('initial_candidates','candidate_step','max_candidates','recommendation_limit'):
            if type(getattr(self,name)) is not int or getattr(self,name)<1:
                raise ValueError('Candidate limits must be positive integers')
        if self.initial_candidates>self.max_candidates or self.max_candidates>100 or self.recommendation_limit>5:
            raise ValueError('Invalid candidate/recommendation bounds')
        for name in ('max_medical_requests','max_eta_requests'):
            if type(getattr(self,name)) is not int or not 0<=getattr(self,name)<=100:
                raise ValueError('Request limits must be integers from 0 to 100')
        object.__setattr__(self,'radii_km',radii)


class RequestEtaCache:
    """Short-lived route cache: destroyed with each recommendation request."""
    def __init__(self, client, max_requests):
        self.client,self.max_requests=client,max_requests
        self.mode=getattr(client,'mode','injected_eta_provider')
        self.requests=0
        self.limit_reached=False
        self.events=[]
        self._cache={}

    def get_eta(self, position, hospital):
        signature=(position['latitude'],position['longitude'],hospital['latitude'],hospital['longitude'])
        key=(hospital['hospital_id'],signature)
        if key not in self._cache:
            row={'hospital_id':hospital['hospital_id'],'status':'failed','reason':None,'elapsed_ms':0.0}
            eta=None
            if signature[:2]==signature[2:]:
                row['reason']='same_origin_destination'
            elif self.requests>=self.max_requests:
                self.limit_reached=True
                row['reason']='eta_request_limit'
            else:
                self.requests+=1
                started=time.perf_counter()
                try:
                    raw=self.client.get_eta(position,hospital)
                    eta=parse_eta_response({'routes':[{'result_code':0,'summary':{
                        'duration':raw.get('duration_seconds'),'distance':raw.get('distance_m')}}]})
                    eta['fetched_at_utc']=raw.get('fetched_at_utc')
                    row['status']='success'
                except Exception as error:
                    row['reason']=str(error) if isinstance(error,EtaError) and str(error) in ('transport_error','invalid_response','route_unavailable','invalid_summary') else 'eta_query_failed'
                row['elapsed_ms']=round((time.perf_counter()-started)*1000,3)
            self._cache[key]=(row,eta)
            self.events.append(row)
        row,eta=self._cache[key]
        if row['status']!='success':
            raise EtaError('route_unavailable')
        return copy.deepcopy(eta)


class NationwideRecommender:
    def __init__(self, hospitals, *, medical_client, eta_client, limits=None, cache=None,
                 clock=None, policy=None, simulation=False, region_overrides=None):
        if type(simulation) is not bool or (getattr(medical_client,'mode',None)=='synthetic') != simulation:
            raise ValueError('Medical provider provenance must match simulation mode')
        if cache is not None and cache.client is not medical_client:
            raise ValueError('Medical cache cannot be shared across providers')
        self.hospitals=hospital_records(hospitals)
        self.cache=cache if cache is not None else RegionalQueryCache(medical_client)
        self.eta_client=eta_client
        self.limits=limits or SearchLimits()
        self.clock=evaluation_clock(clock=clock)
        self.policy=policy or FreshnessPolicy()
        self.simulation=simulation
        self.region_overrides=copy.deepcopy(region_overrides)

    def recommend(self, patient, *, refresh=False):
        patient=patient if isinstance(patient,PatientRequirements) else PatientRequirements.from_dict(patient)
        started=self.clock()
        elapsed_start=time.perf_counter()
        limits=self.limits
        medical=self.cache.new_session(limits.max_medical_requests,refresh=refresh)
        routes=RequestEtaCache(self.eta_client,limits.max_eta_requests)
        cap=limits.initial_candidates
        radius_index=0
        rounds=[]
        reasons=[]
        while True:
            radius=limits.radii_km[radius_index]
            nearby=build_nearby_medical_data(self.hospitals,patient.latitude,patient.longitude,
                client=medical,search_radii_km=(radius,),candidate_limit=cap,
                final_limit=min(cap,limits.recommendation_limit),region_overrides=self.region_overrides,
                policy=self.policy,clock=self.clock)
            result=recommend_from_nearby_data(nearby,patient,eta_client=routes,
                recommendation_limit=limits.recommendation_limit,policy=self.policy,
                simulation=self.simulation,clock=self.clock)
            rounds.append({'radius_km':radius,'candidate_limit':cap,'candidate_count':nearby['candidate_count'],
                           'recommendation_count':len(result['recommendations'])})
            if len(result['recommendations'])>=limits.recommendation_limit:
                stop='target_reached'
                break
            if routes.requests>=limits.max_eta_requests:
                reasons.append('eta_request_limit')
                stop='eta_request_limit'
                break
            if medical.limit_reached:
                reasons.append('medical_request_limit')
                stop='medical_request_limit'
                break
            if nearby['candidate_count']>=cap:
                if cap>=limits.max_candidates:
                    reasons.append('candidate_limit')
                    stop='candidate_limit'
                    break
                cap=min(limits.max_candidates,cap+limits.candidate_step)
            elif radius_index+1<len(limits.radii_km):
                radius_index+=1
            else:
                reasons.append('radius_limit')
                stop='radius_limit'
                break
        if medical.limit_reached:
            reasons.append('medical_request_limit')
        if routes.limit_reached:
            reasons.append('eta_request_limit')
        reason_by_id={row['hospital_id']:row['reason'] for row in routes.events if row['status']=='failed'}
        for hospital in result['eta_failures']:
            hospital['route_failure_reason']=reason_by_id.get(hospital['hospital_id'],hospital.get('route_failure_reason'))
        result['timing']['request_started_at_utc']=started.isoformat()
        result['discovery']={'limits':asdict(limits),'rounds':rounds,'stop_reason':stop,
            'limit_reached':bool(reasons),'limit_reasons':list(dict.fromkeys(reasons)),
            'requests':{'medical':medical.requests,'eta':routes.requests,'total':medical.requests+routes.requests},
            'request_count_unit':'single_page_provider_calls; live transport enforces HTTP limits separately',
            'cache':{'ttl_seconds':self.cache.ttl_seconds,'hits':medical.cache_hits,'request_memo_hits':medical.memo_hits,
                     'source_timestamps_preserved':True,'eta_shared_across_requests':False},
            'medical_events':medical.events,'eta_events':routes.events,
            'elapsed_ms':round((time.perf_counter()-elapsed_start)*1000,3),
            'ranking_scope':'evaluated_candidates_with_successful_routes',
            'global_fastest_guaranteed':False,'location_persisted':False}
        return result


def recommend_for_location(latitude, longitude, *, service, needs_icu=False,
                           needs_surgery_resources=False, needs_general_inpatient=False,
                           selected_procedures=(), needs_emergency_bed=True, refresh=False):
    """Web-backend entry point. Coordinates can come from consented browser GPS.

    The caller owns HTTP input validation/authorization. This function does not
    log or persist the location; reuse a service instance for the medical cache.
    """
    patient=PatientRequirements(latitude,longitude,needs_icu=needs_icu,
        needs_surgery_resources=needs_surgery_resources,needs_general_inpatient=needs_general_inpatient,
        selected_procedures=selected_procedures,needs_emergency_bed=needs_emergency_bed)
    return service.recommend(patient,refresh=refresh)
