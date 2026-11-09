"""Bounded, provider-local medical cache. Never stores patient positions or ETA."""
import copy
import math
import threading
import time
from collections import OrderedDict

from regional_medical_api import MedicalApiClient, MedicalApiError, validate_region

SAFE_ERRORS = {'transport_error', 'invalid_xml', 'invalid_response', 'api_error',
               'incomplete_response', 'page_limit', 'pagination_mismatch',
               'invalid_total_count', 'changing_total_count', 'missing_credentials',
               'missing_total_count', 'missing_page_number', 'duplicate_xml_fields',
               'sm_type_required'}


class RegionalQueryCache:
    def __init__(self, client, *, ttl_seconds=60, max_entries=128, monotonic=None, region_mapping=None):
        if type(ttl_seconds) not in (int,float) or not math.isfinite(ttl_seconds) or ttl_seconds < 0:
            raise ValueError('Cache TTL must be finite and nonnegative')
        if type(max_entries) is not int or max_entries < 1:
            raise ValueError('Cache size must be a positive integer')
        if getattr(client,'max_pages',1) != 1:
            raise ValueError('Bounded medical providers must use one page and no retries')
        if isinstance(client,MedicalApiClient) and getattr(client._transport,'single_http_no_redirect',False) is not True:
            raise ValueError('MedicalApiClient requires an explicitly audited single-HTTP no-redirect transport')
        self.client, self.ttl_seconds, self.max_entries = client, ttl_seconds, max_entries
        self.monotonic = monotonic or time.monotonic
        self.mapping = {}
        for source,target in (region_mapping or {}).items():
            if not isinstance(source,tuple) or not isinstance(target,tuple) or len(source)!=2 or len(target)!=2:
                raise ValueError('Region mappings require explicit (stage1, stage2) tuples')
            for pair in (source,target):
                validate_region(dict(zip(('stage1','stage2'),pair)))
            self.mapping[source]=target
        self._entries, self._lock = OrderedDict(), threading.RLock()

    def new_session(self, max_requests, *, refresh=False):
        if type(max_requests) is not int or max_requests < 0 or type(refresh) is not bool:
            raise ValueError('Invalid request/cache configuration')
        return MedicalQuerySession(self,max_requests,refresh)


class MedicalQuerySession:
    def __init__(self, cache, max_requests, refresh):
        self.cache, self.max_requests, self.refresh = cache,max_requests,refresh
        self.mode=getattr(cache.client,'mode','injected_medical_provider')
        self.severe_sm_type=getattr(cache.client,'severe_sm_type',None)
        self.requests=0
        self.cache_hits=0
        self.memo_hits=0
        self.limit_reached=False
        self.events=[]
        self._memo={}

    def _fetch(self, kind, region):
        region=validate_region(region)
        canonical=(region['stage1'],region['stage2'])
        requested=self.cache.mapping.get(canonical,canonical)
        key=(kind,canonical,requested,self.severe_sm_type if kind=='severe' else None)
        if key in self._memo:
            self.memo_hits+=1
            return self._return(self._memo[key])
        event={'source':kind,'region':region,'request_region':dict(zip(('stage1','stage2'),requested)),
               'sm_type':self.severe_sm_type if kind=='severe' else None,'status':'failed',
               'cache_status':'miss','cache_age_seconds':None,'row_count':0,'elapsed_ms':0.0}
        started=self.cache.monotonic()
        # The lock also prevents concurrent callers from fetching the same cache
        # miss twice. Per-provider serialization is deliberate for this small test.
        with self.cache._lock:
            cached=self.cache._entries.get(key)
            # A concurrent fetch may have completed while this caller waited.
            # Measure age only after acquiring the lock, not at request entry.
            age=self.cache.monotonic()-cached[0] if cached else None
            if cached:
                event['cache_age_seconds']=round(age,3)
                event['cache_status']='bypassed' if self.refresh else 'expired'
            if cached and not self.refresh and 0 <= age < self.cache.ttl_seconds:
                rows=copy.deepcopy(cached[1])
                self.cache._entries.move_to_end(key)
                self.cache_hits+=1
                outcome={'rows':rows,'reason':None}
                event.update(status='success',cache_status='hit',row_count=len(rows))
            elif self.requests >= self.max_requests:
                self.limit_reached=True
                outcome={'rows':[],'reason':'medical_request_limit'}
                event['reason']='medical_request_limit'
            else:
                self.cache._entries.pop(key,None)
                self.requests+=1
                try:
                    method=self.cache.client.fetch_resources if kind=='resources' else self.cache.client.fetch_severe
                    rows=method(event['request_region'].copy())
                    if not isinstance(rows,list):
                        raise MedicalApiError('invalid_response')
                    outcome={'rows':copy.deepcopy(rows),'reason':None}
                    event.update(status='success',row_count=len(rows))
                    self.cache._entries[key]=(self.cache.monotonic(),copy.deepcopy(rows))
                    while len(self.cache._entries)>self.cache.max_entries:
                        self.cache._entries.popitem(last=False)
                except Exception as error:
                    code=error.code if isinstance(error,MedicalApiError) and error.code in SAFE_ERRORS else 'transport_error'
                    # Partial pages are diagnostic only, never a successful cache entry.
                    rows=error.partial_records if isinstance(error,MedicalApiError) and isinstance(error.partial_records,list) else []
                    outcome={'rows':copy.deepcopy(rows),'reason':code}
                    event.update(reason=code,row_count=len(rows))
        event['elapsed_ms']=round(max(0,self.cache.monotonic()-started)*1000,3)
        self.events.append(event)
        self._memo[key]=outcome
        return self._return(outcome)

    @staticmethod
    def _return(outcome):
        if outcome['reason']:
            raise MedicalApiError(outcome['reason'],copy.deepcopy(outcome['rows']))
        return copy.deepcopy(outcome['rows'])

    def fetch_resources(self, region):
        return self._fetch('resources',region)

    def fetch_severe(self, region):
        return self._fetch('severe',region)
