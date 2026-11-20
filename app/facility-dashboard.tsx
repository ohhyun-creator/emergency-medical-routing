'use client';
import useLocationSearch from './use-location-search';
import type {AssistantRequest} from './assistant-context';
import { useEffect, useMemo, useState } from 'react';
import { LocateFixed, Search, RefreshCw, ArrowUpRight } from 'lucide-react';
import DistrictSelect from './district-select';
import PhoneNumber from './phone-number';
import FacilityMap from './facility-map';
import PharmacyHours from './pharmacy-hours';
import { getNearbyLocation, regions, type LocatedPoint } from './dashboard-data';
import { hospitalMapLink } from '../lib/geo.mjs';
export type Facility={id:string;name:string;address:string|null;place:string|null;phone:string|null;lat:number|null;lon:number|null;distanceKm?:number;note:string|null;model:string|null;hours:{day:string;start:string|null;end:string|null}[];today:{start:string|null;end:string|null}|null;sunday:string[]|null};
type Query={region:string;district:string;page:number;point?:LocatedPoint};
type Result={facilities:Facility[];total:number;page:number;pageSize:number;partial:boolean;nearby:boolean;checked:string};
export default function FacilityDashboard({kind,assistantRequest}:{kind:'aed'|'pharmacy';assistantRequest?:AssistantRequest}){
 const locationSearch=useLocationSearch();
 const name=kind==='aed'?'AED':'약국';
 const [region,setRegion]=useState('all'),[district,setDistrict]=useState(''),[keyword,setKeyword]=useState('');
 const [query,setQuery]=useState<Query>({region:'all',district:'',page:1}),[point,setPoint]=useState<LocatedPoint>();
 const [result,setResult]=useState<Result>(),[loading,setLoading]=useState(true),[locating,setLocating]=useState(false),[error,setError]=useState(''),[locationError,setLocationError]=useState(''),[selected,setSelected]=useState<string>();
 useEffect(()=>{
  if(!assistantRequest||assistantRequest.target!==kind)return;
  locationSearch.cancel();setLocating(false);
  const {region,district,point}=assistantRequest;
  setRegion(region);setDistrict(district);setPoint(point);setKeyword('');setLocationError('');
  if(!assistantRequest.guideOnly)setQuery({region:point?'all':region,district:point?'':district,page:1,point});
 },[assistantRequest?.id,kind]);
 useEffect(()=>{const controller=new AbortController();setLoading(true);setResult(undefined);setError('');setSelected(undefined);
  const params=new URLSearchParams({kind,region:query.region,district:query.district,page:String(query.page)});
  if(query.point){params.set('lat',String(query.point.lat));params.set('lon',String(query.point.lon))}
  fetch('/api/facilities?'+params,{signal:controller.signal}).then(async r=>{const data=await r.json() as Result & {error?:string};if(!r.ok)throw new Error(data.error||'조회에 실패했습니다.');if(!controller.signal.aborted)setResult(data)}).catch(e=>{if(!controller.signal.aborted)setError(e.message)}).finally(()=>{if(!controller.signal.aborted)setLoading(false)});
  return()=>controller.abort();
 },[kind,query]);
 async function locate(){
  setLocating(true);setLocationError('');
  await locationSearch.run((found:LocatedPoint)=>{
   setPoint(found);setKeyword('');setQuery({region:'all',district:'',page:1,point:found});
  },(failure:Error)=>setLocationError(failure.message),()=>setLocating(false));
 }

 const visible=useMemo(()=>result?.facilities.filter(f=>[f.name,f.address,f.place].some(v=>v?.toLocaleLowerCase().includes(keyword.trim().toLocaleLowerCase())))??[],[result,keyword]);
 const current=visible.find(f=>f.id===selected);
 return <div className="facility-dashboard">
  <form className="search-panel emergency-search" onSubmit={e=>{e.preventDefault();setKeyword('');setQuery({region:point?'all':region,district:point||region==='all'?'':district,page:1,point})}}>
   <label><span>시·도</span><select value={region} disabled={!!point||locating} onChange={e=>{setRegion(e.target.value);setDistrict('')}}><option value="all">전국</option>{regions.map(r=><option key={r}>{r}</option>)}</select></label>
   <DistrictSelect region={region} value={district} onChange={setDistrict} disabled={!!point||locating}/>
   <label><span>현재 목록에서 이름·주소 검색</span><input value={keyword} onChange={e=>setKeyword(e.target.value)} placeholder={name+' 이름 또는 주소'} maxLength={80}/></label>
   <button className="primary" type="submit" disabled={loading||locating}><Search size={16}/>조회하기</button>
   <button className="outline" type="button" onClick={locate} disabled={locating}><LocateFixed size={16}/>{locating?'위치 확인 중':'내 위치'}</button>
  </form>
  {point&&<div className="location-note">내 위치 기준 반경 5km · 직선거리 가까운 순 · 위치 오차 약 {Math.ceil(point.accuracy)}m<button className="outline" onClick={()=>{setPoint(undefined);setLocationError('');setKeyword('');setQuery({region,district:region==='all'?'':district,page:1})}}>지역 검색으로 전환</button></div>}
  {locationError&&<p className="inline-alert" role="status">{locationError}</p>}
  <p className="facility-note">{kind==='aed'?'자동심장충격기(AED)의 신고된 설치 위치입니다. 건물 내 상세 위치와 이용시간을 확인하세요. 현장 접근·장비 상태는 실시간 확인 정보가 아닙니다.':'공공데이터에 등록된 약국 정보입니다. 운영시간은 신고된 시간표로, 현재 영업을 보장하지 않습니다. 방문 전 전화로 확인하세요.'}</p>
  <section className="results" aria-busy={loading}>
   <div className="results-title"><div><h2>{name} 목록 {result&&<span>{result.partial?'확인된 ':''}{result.total.toLocaleString()}곳</span>}</h2><p>{query.point?'내 위치 주변':[query.region==='all'?'전국':query.region,query.district].filter(Boolean).join(' ')} · {result?.nearby?'조회된 주변 시설':'현재 페이지'} {visible.length}곳 표시</p></div><div className="actions">{result&&<span className="checked">조회 {new Date(result.checked).toLocaleTimeString('ko-KR',{timeZone:'Asia/Seoul',hour12:false})} KST</span>}<button className="outline" disabled={loading} onClick={()=>setQuery({...query})}><RefreshCw size={16}/>새로고침</button></div></div>
   {result?.partial&&<p className="inline-alert" role="status">주변 검색 결과의 일부만 확인했습니다. 조회 한도 또는 응답 지연으로 다른 시설이 누락될 수 있습니다. 지역 검색으로 범위를 좁혀 확인하세요.</p>}
   {loading?<div className="empty" role="status">{name} 공공데이터를 불러오는 중입니다.</div>:error?<div className="empty" role="alert"><h3>조회 연결을 확인해 주세요</h3><p>{error}</p><button className="outline" onClick={()=>setQuery({...query})}>다시 조회</button></div>:<>
    <div className="facility-map-heading"><span>지도는 현재 목록의 좌표가 있는 시설만 표시합니다.</span><span>{visible.filter(f=>f.lat!==null&&f.lon!==null).length}곳 · 번호를 누르면 상세 정보 표시</span></div>
    <FacilityMap items={visible} origin={query.point} selected={selected} onSelect={setSelected}/>
    {current&&<div className="facility-selection" role="status"><strong>{current.name}</strong><span>{current.address??'주소 미확인'} {current.place&&' · '+current.place}</span><PhoneNumber value={current.phone}/>{(()=>{const link=hospitalMapLink(current,query.point);return link&&<a className="outline" href={link.href} target="_blank" rel="noreferrer">{link.label}</a>})()}</div>}
    {!visible.length&&<div className="empty"><h3>조건에 맞는 {name}이 없습니다.</h3><p>검색어를 지우거나 다른 지역·페이지를 조회해 주세요.</p></div>}
    <div className="cards facility-cards">{visible.map((f,i)=>{const link=hospitalMapLink(f,query.point);return <article className={'hospital facility-card'+(selected===f.id?' selected':'')} key={f.id}>
     <div className="hospital-head"><div><div className="hospital-type">{kind==='aed'?'자동심장충격기 설치기관':'약국'} · 지도 {i+1}</div><h3><button className="facility-name" onClick={()=>setSelected(f.id)}>{f.name}</button></h3><p>{f.address??'주소 미확인'}</p>{kind==='aed'&&<p><strong>설치 위치: {f.place??'미확인'}</strong></p>}</div>{f.distanceKm!==undefined&&<span className="status">{f.distanceKm.toFixed(2)} km</span>}</div>
     {f.lat===null&&<p className="quiet">좌표 미확인 · 주소로 지도 검색</p>}
     {kind==='pharmacy'?<PharmacyHours facility={f}/>:<details className="hospital-details"><summary>{kind==='aed'?'이용시간 · 장비 정보':'운영시간 · 추가 정보'}</summary>
      <dl className="facility-hours">{f.hours.map(h=><div key={h.day}><dt>{h.day}</dt><dd>{h.start&&h.end?h.start+' ~ '+h.end:'미확인'}</dd></div>)}</dl>
      {f.today?.start&&f.today.end&&<p>위치조회 API 제공 시간: {f.today.start} ~ {f.today.end} (요일·휴일 적용 여부 확인 필요)</p>}
      {kind==='aed'&&<><p>모델: {f.model??'미확인'}</p><p>일요일 주차별 이용: {f.sunday?.map((v,i)=>(i+1)+'주 '+v).join(' · ')??'미확인'}</p></>}
      {f.note&&<p>{f.note}</p>}<p>누락된 시간은 휴무로 단정하지 않고 미확인으로 표시합니다.</p>
     </details>}
     <div className="hospital-foot"><PhoneNumber value={f.phone}/>{!f.phone&&<span>전화 미확인</span>}{link&&<a href={link.href} target="_blank" rel="noreferrer"><ArrowUpRight size={16}/>{link.label}</a>}</div>
    </article>})}</div>
    {result&&!result.nearby&&result.total>20&&<div className="pagination"><button className="outline" disabled={query.page<=1} onClick={()=>{setKeyword('');setQuery({...query,page:query.page-1})}}>이전</button><span>{query.page} / {Math.ceil(result.total/20)}</span><button className="outline" disabled={query.page*20>=result.total} onClick={()=>{setKeyword('');setQuery({...query,page:query.page+1})}}>다음</button></div>}
   </>}
   <p className="quiet">데이터 출처: 국립중앙의료원 · {kind==='aed'?'전국 자동심장충격기(AED) 정보 조회 서비스':'전국 약국 정보 조회 서비스'} · 조회 시각은 장비 점검·영업 확인 시각이 아닙니다.</p>
  </section>
 </div>;
}
