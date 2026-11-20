'use client';

/**
 * 화면 코드 읽는 순서
 * 1. Dashboard: 상단 메뉴와 화면 전환, 챗봇의 검색 화면 이동을 연결합니다.
 * 2. EmergencyDashboard: 응급실 지역 검색, 자동 갱신, 병상 카드 표시를 담당합니다.
 * 3. 다른 기능은 아래 파일에서 확인합니다.
 *    - clinic-dashboard.tsx: 병·의원 검색
 *    - facility-dashboard.tsx: 약국·AED 검색
 *    - transport-dashboard.tsx: 구급차 이송 보조
 *    - site-assistant.tsx: 챗봇 화면
 * 공공데이터 처리 로직은 ../lib/, 독립 서버와 SQL 처리는 ../portable/server/에 있습니다.
 */

import useLocationSearch from './use-location-search';
import SiteAssistant from './site-assistant';
import type {AssistantContext,AssistantRequest} from './assistant-context';
import { searchTargets } from '../lib/assistant-actions.mjs';
import DistrictSelect from "./district-select";
import { useEffect, useMemo, useState } from 'react';
import { Activity, ArrowDownUp, ArrowUpRight, BedDouble, Building2, CircleHelp, Clock3, HeartPulse, LocateFixed, MapPin, RefreshCw, Route, Search } from 'lucide-react';

import { hospitalMapLink, kmBetween } from '../lib/geo.mjs';
import { bedStatus } from '../lib/bed-resources.mjs';
import { combinedRegion } from '../lib/regions.mjs';
import BedResources from './bed-resources';
import HospitalDetails from './hospital-details';
import PhoneNumber from './phone-number';
import ClinicDashboard from './clinic-dashboard';
import FacilityDashboard from './facility-dashboard';
import TransportDashboard from './transport-dashboard';
import { formatUpdated, getNearbyLocation, regions, type Hospital, type LocatedPoint, type Result } from './dashboard-data';

type Query = { region: string; district: string };
type Mode = 'er' | 'clinic' | 'transport' | 'aed' | 'pharmacy';
const initial: Query = { region: 'all', district: '' };
const demo: Hospital[] = [
  { id: 'demo1', name: '가온 응급의료센터', type: '시연용 가상 기관', er: 8, standard: 24, icu: 2, or: 1 },
  { id: 'demo2', name: '늘봄 응급의료센터', type: '시연용 가상 기관', er: 3, standard: 16, icu: null, or: 0 },
  { id: 'demo3', name: '새길 응급의료기관', type: '시연용 가상 기관', er: 0, standard: 10, icu: 0, or: null },
  { id: 'demo4', name: '다온 응급의료기관', type: '시연용 가상 기관', er: null, standard: null, icu: null, or: null },
].map(row => ({ ...row, address: null, phone: null, mainPhone: null, updated: null, lat: null, lon: null }));

const institutionFilters = ['전체', '응급실운영신고기관', '지역응급의료기관', '권역응급의료센터'];
const institutionColors = new Map([
  ['응급실운영신고기관', 'reported'],
  ['지역응급의료기관', 'local'],
  ['지역응급의료센터', 'local-center'],
  ['권역응급의료센터', 'regional'],
]);

const count = (n: number | null) => n === null ? '미확인' : String(n);
const bedLabels = { unknown: '미확인', unverified: '입력 시각 미확인', stale: '이전 입력 · 재확인 필요', available: '일반 병상 있음', limited: '일반 병상 0 이하' };
export default function Dashboard({initialMode='er'}:{initialMode?:Mode}={}) {
  const [mode, setMode] = useState<Mode>(initialMode);
  const [assistantRequest,setAssistantRequest]=useState<AssistantRequest>();
  function openAssistantSearch(context:AssistantContext){
    const {target}=context;
    if(!Object.hasOwn(searchTargets,target))return;
    const destination=searchTargets[target as keyof typeof searchTargets];
    setMode(destination.mode as Mode);
    setAssistantRequest({...context,id:Date.now()});
    requestAnimationFrame(()=>{document.querySelector('h1')?.focus();window.scrollTo({top:0,behavior:'smooth'})});
  }
  const heading = { er: '전국 응급실 병상 현황', clinic: '내 주변 병·의원 찾기', transport: '구급차 이송 경로', aed: '전국 자동심장충격기(AED) 위치', pharmacy: '전국 약국 찾기' }[mode];
  const caption = {
    aed: '지역별 AED 설치 위치와 이용시간을 확인하세요.',
    pharmacy: '전국 약국 위치와 연락처를 확인하세요.',
    er: '전국과 지역별 응급실의 가용병상 정보를 한눈에 확인하세요.',
    clinic: '지역이나 내 위치에서 진료과별 병·의원과 연락처를 찾아보세요.',
    transport: '대한민국 도로 지도에서 목적지를 지정하고 교통 경로를 비교하세요.',
  }[mode];
  return <>
    <header className="topbar"><div className="frame bar-inner">
      <div className="brand"><span className="brand-mark"><Activity size={23}/></span><span>GoldenTime<span className="brand-number">119</span><small>응급의료 정보 대시보드</small></span></div>
      <nav aria-label="대시보드 메뉴">
        <button className={mode === 'er' ? 'active' : ''} aria-pressed={mode === 'er'} onClick={() => {setAssistantRequest(undefined);setMode('er')}}><HeartPulse size={17}/> 응급실 병상</button>
        <button className={mode === 'clinic' ? 'active' : ''} aria-pressed={mode === 'clinic'} onClick={() => {setAssistantRequest(undefined);setMode('clinic')}}><Building2 size={17}/> 주변 병·의원</button>
        <button className={mode === 'transport' ? 'active' : ''} aria-pressed={mode === 'transport'} onClick={() => {setAssistantRequest(undefined);setMode('transport')}}><Route size={17}/> 구급차 경로</button>
        <button className={mode === 'aed' ? 'active' : ''} aria-pressed={mode === 'aed'} onClick={() => {setAssistantRequest(undefined);setMode('aed')}}>전국 AED</button>
        <button className={mode === 'pharmacy' ? 'active' : ''} aria-pressed={mode === 'pharmacy'} onClick={() => {setAssistantRequest(undefined);setMode('pharmacy')}}>전국 약국</button>
      </nav>
      <span className="private"><i/> 캡스톤 데모</span>
    </div></header>
    <main className="frame">
      <section className="hero">
        <div className="hero-copy"><div className="eyebrow"><Activity size={15}/> EMERGENCY MEDICAL DASHBOARD</div>
          <h1 tabIndex={-1}>{heading}</h1><p>{caption}</p>
        </div>
        <svg className="pulse" viewBox="0 0 450 165" aria-hidden="true"><path d="M0 105h100l22-18 21 18h44l35-75 40 125 35-68 22 18h130" fill="none" stroke="currentColor" strokeWidth="3" strokeLinejoin="round"/><circle cx="222" cy="30" r="5" fill="currentColor"/></svg>
      </section>
      <aside className="notice"><CircleHelp size={19}/><div><strong>응급상황에서는 119에 연락하세요.</strong><span> 표시된 병상 수로 환자 수용을 확정하거나 진단할 수 없습니다.</span></div></aside>
      {mode === 'er' ? <EmergencyDashboard assistantRequest={assistantRequest?.target==='er'?assistantRequest:undefined} /> : mode === 'clinic' ? <ClinicDashboard assistantRequest={assistantRequest?.target!=='er'?assistantRequest:undefined} /> : mode === 'transport' ? <TransportDashboard /> : <FacilityDashboard key={mode} kind={mode} assistantRequest={assistantRequest} />}
    </main>
    <SiteAssistant onSearch={openAssistantSearch} />
    <footer><div className="frame footer-inner"><span><Activity size={17}/> GoldenTime119 · 한림대학교 SW캡스톤디자인</span><a href="https://www.data.go.kr/data/15000563/openapi.do" target="_blank" rel="noreferrer">데이터 출처 · 국립중앙의료원 <ArrowUpRight size={15}/></a></div></footer>
  </>;
}

function EmergencyDashboard({assistantRequest}:{assistantRequest?:AssistantRequest}) {
  const locationSearch=useLocationSearch();
  const [region, setRegion] = useState(initial.region);
  const [district, setDistrict] = useState('');
  const [keyword, setKeyword] = useState('');
  const [query, setQuery] = useState<Query>(initial);
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [refreshCount, setRefreshCount] = useState(0);
  const [result, setResult] = useState<Result | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [demoMode, setDemoMode] = useState(false);
  const [filter, setFilter] = useState('전체');
  const [sort, setSort] = useState('name');
  const [point, setPoint] = useState<LocatedPoint>();
  const [locating, setLocating] = useState(false);
  const [locationError, setLocationError] = useState('');
  const [now, setNow] = useState(0);

  useEffect(()=>{
    if(!assistantRequest)return;
    locationSearch.cancel();setLocating(false);
    const {region,district,point}=assistantRequest;
    setRegion(region);setDistrict(district);setPoint(point);setLocationError('');
    setKeyword('');setFilter('전체');setSort(point?'distance':'name');
    if(!assistantRequest.guideOnly)load({region:point?'all':region,district:point?'':district});
  },[assistantRequest?.id]);

  useEffect(() => {
    setNow(Date.now());
    const timer = setInterval(() => setNow(Date.now()), 30000);
    return () => clearInterval(timer);
  }, []);

  async function locate() {
    setLocationError(''); setLocating(true);
    await locationSearch.run((position:LocatedPoint)=>{
      setPoint(position);setFilter('전체');setSort('distance');setKeyword('');
      if(demoMode||query.region!=='all'||error)load(initial);
    },(failure:Error)=>setLocationError(failure.message),()=>setLocating(false));
  }

  useEffect(() => {
    if (demoMode) return;
    const controller = new AbortController();
    const params = new URLSearchParams(query);
    fetch('/api/hospitals?' + params, { signal: controller.signal })
      .then(async response => {
        const data = await response.json() as Result & { error?: string };
        if (!response.ok) throw new Error(data.error);
        return data;
      })
      .then(data => { if (!controller.signal.aborted) { setResult(data); setError(''); } })
      .catch(err => {
        if (!controller.signal.aborted) { setResult(null); setError(err instanceof Error && /[가-힣]/.test(err.message) ? err.message : '데이터 조회에 실패했습니다. 다시 시도해 주세요.'); }
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [query, demoMode, refreshCount]);

  useEffect(() => {
    if (!autoRefresh || demoMode) return;
    const timer = setInterval(() => { if (!document.hidden) setRefreshCount(value => value + 1); }, 60000);
    return () => clearInterval(timer);
  }, [autoRefresh, demoMode]);

  function load(next: Query) {
    setError(''); setResult(null); setLoading(true); setDemoMode(false); setQuery(next);
  }
  const baseRows = useMemo(() => {
    if (demoMode) return demo;
    if (!point) return result?.hospitals;
    return result?.hospitals.flatMap(hospital => {
      if (hospital.lat === null || hospital.lon === null) return [];
      const distanceKm = kmBetween(point, { lat: hospital.lat, lon: hospital.lon });
      return distanceKm <= 20 ? [{ ...hospital, distanceKm }] : [];
    });
  }, [demoMode, point, result]);
  const rows = useMemo(() => baseRows?.map(h => ({ ...h,
    bedStatus: demoMode ? h.er === null ? 'unknown' as const : h.er > 0 ? 'available' as const : 'limited' as const : bedStatus(h, now),
  })), [baseRows, demoMode, now]);
  const stats = { positive: rows?.filter(h => h.bedStatus === 'available').length, unknown: rows?.filter(h => ['unknown', 'unverified', 'stale'].includes(h.bedStatus)).length };
  const visible = useMemo(() => {
    const term = keyword.trim().toLocaleLowerCase('ko');
    return (rows ?? []).filter(h => (!term || (h.name + ' ' + (h.address ?? '')).toLocaleLowerCase('ko').includes(term)) &&
      (filter === '전체' || h.type === filter))
      .sort((a, b) => (sort === 'beds' ? (b.er ?? -Infinity) - (a.er ?? -Infinity) : sort === 'distance' ? (a.distanceKm ?? 0) - (b.distanceKm ?? 0) : 0) || a.name.localeCompare(b.name, 'ko'));
  }, [rows, keyword, filter, sort]);

  const checked = result?.checked ? new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Seoul', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false }).format(new Date(result.checked)) : '';
  return <>
      <form className="search-panel emergency-search" onSubmit={event => {
        event.preventDefault();
        setFilter('전체');
        load({ region, district: region === 'all' ? '' : district.trim() });
      }}>
        <label><span>시·도</span><select disabled={!!point || locating} value={region} onChange={e => { setRegion(e.target.value); setDistrict(''); }}><option value="all">전국</option>{regions.map(r => <option key={r}>{r}</option>)}</select></label>
        <DistrictSelect region={region} value={district} onChange={setDistrict} disabled={!!point || locating} />
        <label><span>기관명 또는 주소</span><div className="with-icon"><Search size={17}/><input value={keyword} maxLength={50} placeholder="조회 결과에서 검색" onChange={e => setKeyword(e.target.value)}/></div></label>
        <button className="primary" type="submit" disabled={!!point || locating}><Search size={17}/> 조회하기</button>
        <button className="outline locate" type="button" onClick={locate} disabled={locating}><LocateFixed size={17}/> {locating ? '위치 확인 중' : '내 위치'}</button>
      </form>
      {!point && region === combinedRegion && <p className="inline-alert">광주·전남은 공공데이터가 제공하는 통합 지역명으로 조회합니다. 시·군·구를 선택하면 세부 지역을 확인할 수 있습니다.</p>}
      {point && !demoMode && <div className="location-note"><MapPin size={16}/> 내 위치 기준 반경 20km · 직선거리 · 위치 오차 약 {Math.ceil(point.accuracy)}m <button className="outline" type="button" disabled={locating} onClick={() => {
        setPoint(undefined); setSort('name'); setLocationError('');
        load({ region, district: region === 'all' ? '' : district });
      }}>지역 검색으로 전환</button></div>}
      {locationError && <p className="inline-alert" role="status">{locationError}</p>}

      {<section className="stats" aria-label="병상 현황 요약">
        {([{ label: '응급의료기관', value: rows?.length, icon: Building2, className: '' },
          { label: '30분 이내 입력 · 일반 가용병상 1개 이상', value: stats.positive, icon: BedDouble, className: 'green' },
          { label: '일반 가용병상 미확인·이전 입력', value: stats.unknown, icon: CircleHelp, className: 'gold' }]).map(item =>
          <div className="stat" key={item.label}><div className={'stat-icon ' + item.className}><item.icon size={21}/></div><div><div className="stat-label">{item.label}</div><strong>{item.value ?? '—'}</strong>{item.value !== undefined && <small> 곳</small>}</div></div>)}
      </section>}

      <section className="results" aria-busy={loading}>
        <div className="results-title">
          <div><h2>응급실 목록 {rows && <span>{visible.length}곳</span>}</h2>
            <p><MapPin size={14}/>{demoMode ? '가상 기관 · 시연 데이터' : point ? '내 위치 주변 응급실' : [query.region === 'all' ? '전국' : query.region, query.district].filter(Boolean).join(' ')}</p>
          </div>
          <div className="actions">
            {!demoMode && <label className="refresh-switch"><input type="checkbox" checked={autoRefresh} onChange={e => setAutoRefresh(e.target.checked)}/> 1분 자동 갱신</label>}
            {checked && !demoMode && <span className="checked"><Clock3 size={14}/> 조회 {checked} KST</span>}
            <button className="outline" type="button" onClick={() => {
              if (demoMode) load({ region, district: region === 'all' ? '' : district.trim() });
              else load({ ...query });
            }} disabled={loading}><RefreshCw size={16}/> {demoMode ? '실제 데이터 조회' : '새로고침'}</button>
          </div>
        </div>
        {<div className="list-toolbar">
          <div className="filters" aria-label="응급의료기관 유형 필터">
            {institutionFilters.map(type => <button key={type} type="button" aria-pressed={filter === type} onClick={() => setFilter(type)}>{type}</button>)}
          </div>
          <label className="sort"><ArrowDownUp size={15}/><select aria-label="정렬" value={sort} onChange={e => setSort(e.target.value)}>{point && <option value="distance">가까운 순</option>}<option value="name">기관명순</option><option value="beds">일반 가용병상 많은 순</option></select></label>
        </div>}

        {demoMode && <div className="inline-alert">시연용 가상 데이터입니다. 실제 병상 현황과 무관합니다.</div>}
        {result?.partial && <div className="inline-alert" role="status">기관 목록을 불러왔습니다. 병상 API 조회에 실패해 병상 수를 미확인으로 표시합니다.</div>}
        {result && error && <p className="inline-alert">아래 목록은 직전 조회 결과입니다. 새 데이터 조회에 실패했습니다.</p>}
        {loading && <div className="empty" role="status"><RefreshCw className="spin" size={25}/><h3>공공데이터를 불러오는 중</h3><p>응급의료기관 정보를 확인하고 있습니다.</p></div>}
        {!loading && error && <div className="empty" role="status"><CircleHelp size={25}/><h3>조회 연결을 확인해 주세요</h3><p>{error}</p>{<button className="outline" onClick={() => { setError(''); setFilter('전체'); setKeyword(''); setAutoRefresh(false); setPoint(undefined); setSort('name'); setDemoMode(true); }}>시연 데이터 보기</button>}</div>}
        {!loading && !error && !visible.length && <div className="empty" role="status"><Search size={25}/><h3>{rows ? '조건에 맞는 기관이 없습니다' : '병·의원 이름을 입력해 주세요'}</h3><p>{rows ? '다른 검색어나 필터로 다시 확인해 보세요.' : '선택한 시·도 안에서 기관명을 검색합니다.'}</p></div>}
        <div className="cards">
          {visible.map(h => {
            const mapLink = demoMode ? null : hospitalMapLink(h);
            const tel = h.phone ?? h.mainPhone;
            return <article key={h.id} className="hospital">
              <div className="hospital-head"><div><div className="hospital-type" data-institution={institutionColors.get(h.type ?? '')}>{h.type ?? '응급의료기관'}</div><h3>{h.name}</h3>
                {h.address && <p><MapPin size={15}/>{h.address}</p>}{h.distanceKm !== undefined && <p>직선거리 {h.distanceKm.toFixed(1)}km</p>}</div>
                <span className={'status ' + (['stale', 'unverified'].includes(h.bedStatus) ? 'unknown' : h.bedStatus)}>{bedLabels[h.bedStatus]}</span>
              </div>
              {!demoMode && ['stale', 'unverified'].includes(h.bedStatus) && <p className="quiet">{h.bedStatus === 'stale' ? '입력 후 30분이 지난 정보입니다.' : '병상 정보의 입력 시각을 확인할 수 없습니다.'} 아래 수치는 이전 조회 값이며 현재 가용 여부는 재확인이 필요합니다.</p>}
              <div className="metrics">
                <div><small>일반 응급실</small><b>{count(h.er)}</b>{h.standard !== null && <span> / 기준 {h.standard}</span>}</div>
                <div><small>일반 중환자실</small><b>{count(h.icu)}</b></div>
                <div><small>수술실</small><b>{count(h.or)}</b></div>
              </div>
              {!demoMode && <BedResources hospital={h} />}
              {!demoMode && <HospitalDetails hospital={h} />}
              <div className="hospital-foot">{<span><Clock3 size={14}/> 데이터 입력 {formatUpdated(h.updated)}</span>}
                <div><PhoneNumber value={tel} label={h.phone ? '응급실 ' : ''}/>
                {mapLink && <a href={mapLink.href} target="_blank" rel="noreferrer"><ArrowUpRight size={16}/> {mapLink.label}</a>}</div>
              </div>
            </article>;
          })}
        </div>
      </section>
  </>;
}
