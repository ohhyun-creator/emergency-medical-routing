'use client';

import useLocationSearch from './use-location-search';
import type {AssistantRequest} from './assistant-context';
import {searchTargets} from '../lib/assistant-actions.mjs';
import DistrictSelect from "./district-select";
import { useEffect, useState } from 'react';
import { ArrowLeft, ArrowRight, ArrowUpRight, LocateFixed, MapPin, Search } from 'lucide-react';
import PhoneNumber from './phone-number';
import { hospitalMapLink } from '../lib/geo.mjs';
import { combinedRegion } from '../lib/regions.mjs';
import { getNearbyLocation, regions, type Hospital, type LocatedPoint, type Point } from './dashboard-data';

const departments = [
  ['', '전체 진료과'], ['D001', '내과'], ['D013', '이비인후과'], ['D026', '치과'], ['D005', '피부과'],
  ['D002', '소아청소년과'], ['D008', '정형외과'], ['D012', '안과'], ['D011', '산부인과'],
  ['D014', '비뇨의학과'], ['D022', '가정의학과'], ['D016', '재활의학과'], ['D004', '정신건강의학과'],
  ['D003', '신경과'], ['D006', '외과'], ['D009', '신경외과'], ['D010', '성형외과'],
];
type Query = { region: string; district: string; keyword: string; specialty: string; page: number; point?: Point };
type Result = { hospitals: Hospital[]; total: number; scope?: string; partial?: boolean; error?: string };

export default function ClinicDashboard({assistantRequest}:{assistantRequest?:AssistantRequest}) {
  const locationSearch=useLocationSearch();
  const [region, setRegion] = useState('all');
  const [district, setDistrict] = useState('');
  const [specialty, setSpecialty] = useState('');
  const [keyword, setKeyword] = useState('');
  const [point, setPoint] = useState<LocatedPoint>();
  const [query, setQuery] = useState<Query>();
  const [result, setResult] = useState<Result>();
  const [error, setError] = useState('');
  const [locating, setLocating] = useState(false);
  const [locationError, setLocationError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(()=>{
    if(!assistantRequest||!Object.hasOwn(searchTargets,assistantRequest.target))return;
    const selected=searchTargets[assistantRequest.target as keyof typeof searchTargets].specialty;
    locationSearch.cancel();
    const {region,district,point}=assistantRequest;
    setSpecialty(selected);setKeyword('');setPoint(point);setRegion(region);setDistrict(district);
    setLocating(false);setLocationError('');
    if(assistantRequest.guideOnly){setQuery(undefined);setResult(undefined);setError('');setLoading(false);return;}
    load({region:point?'all':region,district:point?'':district,keyword:'',specialty:selected,page:1,point});
  },[assistantRequest?.id]);

  function load(next: Query) {
    setError(''); setResult(undefined); setLoading(true); setQuery(next);
  }
  function search(currentPoint = point, currentSpecialty = specialty) {
    load({ region, district: district.trim(), keyword: keyword.trim(), specialty: currentSpecialty, page: 1, point: currentPoint });
  }
  async function locate() {
    setLocationError(''); setLocating(true);
    await locationSearch.run((found:LocatedPoint)=>{
      setPoint(found);search(found);
    },(failure:Error)=>setLocationError(failure.message),()=>setLocating(false));
  }
  useEffect(() => {
    if (!query) return;
    const controller = new AbortController();
    const params = new URLSearchParams({
      mode: 'clinic', region: query.region, district: query.district, keyword: query.keyword,
      specialty: query.specialty, page: String(query.page),
    });
    if (query.point) {
      params.set('lat', query.point.lat.toFixed(5));
      params.set('lon', query.point.lon.toFixed(5));
    }
    fetch('/api/hospitals?' + params, { signal: controller.signal }).then(async response => {
      const data = await response.json() as Result;
      if (!response.ok) throw new Error(data.error);
      if (!controller.signal.aborted) setResult(data);
    }).catch(failure => {
      if (!controller.signal.aborted) setError(failure.message || '병·의원 정보를 불러오지 못했습니다.');
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [query]);

  return <>
    <form className="search-panel clinic-search" onSubmit={e => { e.preventDefault(); search(); }}>
      <label><span>시·도</span><select disabled={!!point || locating} value={region} onChange={e => { setRegion(e.target.value); setDistrict(''); }}><option value="all">전국</option>{regions.map(r => <option key={r}>{r}</option>)}</select></label>
      <DistrictSelect region={region} value={district} onChange={setDistrict} disabled={!!point || locating} />
      <label><span>진료과</span><select disabled={locating} value={specialty} onChange={e => {
        setSpecialty(e.target.value);
        if (point) search(point, e.target.value);
      }}>{departments.map(([code, label]) => <option key={code} value={code}>{label}</option>)}</select></label>
      <label><span>기관명</span><input disabled={locating} value={keyword} maxLength={50} placeholder="선택 입력" onChange={e => setKeyword(e.target.value)}/></label>
      <button className="primary" type="submit" disabled={locating}><Search size={17}/> 조회하기</button>
      <button className="outline locate" type="button" onClick={locate} disabled={locating}><LocateFixed size={17}/> {locating ? '위치 확인 중' : '내 위치'}</button>
    </form>
    {!point && region === combinedRegion && <p className="inline-alert">광주·전남은 공공데이터가 제공하는 통합 지역명으로 조회합니다. 시·군·구를 선택하면 세부 지역을 확인할 수 있습니다.</p>}
    {point && <div className="location-note"><MapPin size={16}/> 내 위치 기준 반경 5km · 직선거리 가까운 순 · 위치 오차 약 {Math.ceil(point.accuracy)}m <button className="outline" disabled={locating} onClick={() => { setLocationError(''); setPoint(undefined); setQuery(undefined); setResult(undefined); setError(''); setLoading(false); }}>지역 검색으로 전환</button></div>}
    {locationError && <p className="inline-alert" role="status">{locationError}</p>}
    <section className="results" aria-busy={loading}>
      <div className="results-title"><div><h2>병·의원 목록 {result && <span>{result.partial ? '확인된 ' : ''}{result.total}곳</span>}</h2>
        <p><MapPin size={14}/>{query?.point ? '내 위치 주변' : query ? [query.region === 'all' ? '전국' : query.region, query.district].filter(Boolean).join(' ') : '내 위치 또는 지역으로 찾기'}{query?.specialty && ' · ' + departments.find(([code]) => code === query.specialty)?.[1]}</p>
      </div></div>
      {loading && <div className="empty" role="status">병·의원 정보를 불러오는 중입니다.</div>}
      {error && <div className="empty" role="status"><h3>병·의원 조회에 실패했습니다</h3><p>{error}</p>{query && <button className="outline" onClick={() => load({ ...query })}>다시 조회</button>}</div>}
      {result?.scope && <p className="inline-alert">진료과·기관명 적용 지역 {result.scope}</p>}
      {result?.partial && <p className="inline-alert" role="status">주변 검색 결과의 일부만 확인했습니다. 공공데이터 응답 지연 또는 조회 범위 제한으로 다른 병·의원이 누락될 수 있습니다. 지역을 선택해 조회하거나 다시 시도해 주세요.</p>}
      {assistantRequest?.guideOnly&&!query&&<p className="inline-alert">진료과가 선택되어 있습니다. 시·도와 시·군·구를 선택한 뒤 ‘조회하기’를 눌러 주세요.</p>}
      {!loading && !error && !result?.hospitals.length && <div className="empty"><Search size={24}/><h3>{query ? '조건에 맞는 병·의원이 없습니다' : assistantRequest?.guideOnly ? '지역을 선택해 병원을 찾아보세요' : '내 위치로 주변 병원을 찾아보세요'}</h3><p>{query ? '진료과, 기관명 또는 지역을 바꿔 다시 조회해 보세요.' : '위치 사용이 어려우면 지역이나 진료과를 선택해 조회할 수 있습니다.'}</p></div>}
      <div className="cards">{result?.hospitals.map(hospital => {
        const mapLink = hospitalMapLink(hospital, query?.point);
        const phone = hospital.mainPhone;
        return <article key={hospital.id} className="hospital">
          <div className="hospital-head"><div><div className="hospital-type">{hospital.type ?? '병·의원'}</div><h3>{hospital.name}</h3>{hospital.address && <p><MapPin size={15}/>{hospital.address}</p>}</div>
            {hospital.distanceKm !== undefined && <span className="status available">{hospital.distanceKm < 1 ? Math.round(hospital.distanceKm * 1000) + ' m' : hospital.distanceKm.toFixed(1) + ' km'}</span>}</div>
          <div className="hospital-foot"><div><PhoneNumber value={phone}/>
            {mapLink && <a href={mapLink.href} target="_blank" rel="noreferrer"><ArrowUpRight size={16}/> {mapLink.label}</a>}</div></div>
        </article>;
      })}</div>
      {result && query && !query.point && result.total > 20 && <div className="pagination"><button className="outline" disabled={query.page <= 1} onClick={() => load({ ...query, page: query.page - 1 })}><ArrowLeft size={16}/> 이전</button><span>{query.page} / {Math.ceil(result.total / 20)}</span><button className="outline" disabled={query.page * 20 >= result.total} onClick={() => load({ ...query, page: query.page + 1 })}>다음 <ArrowRight size={16}/></button></div>}
    </section>
  </>;
}
