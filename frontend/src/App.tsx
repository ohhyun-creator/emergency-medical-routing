import {useEffect,useMemo,useRef,useState,useCallback} from 'react';
import type {Catalog,Criteria,Hospital,Position,Result} from './types';
import {locate} from './location';import {LatestRequest,getJson} from './requests';
import {countText,timeText,resourceKeys,resourceLabels,stopText} from './format';
import HospitalMap from './HospitalMap';import HospitalDetail from './HospitalDetail';

const initial:Criteria={needs_icu:true,needs_general_inpatient:true,needs_surgery_resources:false,selected_procedures:[],traffic_delay:false};
export default function App(){
 const [catalog,setCatalog]=useState<Catalog|null>(null),[region,setRegion]=useState('bundang');
 const [position,setPosition]=useState<Position|null>(null),[criteria,setCriteria]=useState<Criteria>(initial);
 const [result,setResult]=useState<Result|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[gpsBusy,setGpsBusy]=useState(false);
 const [selected,setSelected]=useState<Hospital|null>(null);
 const gate=useRef(new LatestRequest()),gpsGeneration=useRef(0),receivedAt=useRef(0);
 const selectHospital=useCallback((h:Hospital)=>setSelected(h),[]);
 useEffect(()=>{const controller=new AbortController();getJson<Catalog>('/v1/medical-fields',controller.signal).then(setCatalog).catch(e=>{if(!controller.signal.aborted)setError(e.message);});return()=>{controller.abort();gate.current.cancel();gpsGeneration.current++;};},[]);
 useEffect(()=>{
  gate.current.cancel();setResult(null);setSelected(null);if(!position)return;
  setBusy(true);setError('');
  const timer=setTimeout(()=>{
   const context=position.location_context?.source==='browser_geolocation'?{...position.location_context,position_age_seconds:Math.max(0,(Date.now()-receivedAt.current)/1000)}:position.location_context;
   gate.current.run(signal=>getJson<Result>('/v1/recommendations',signal,{...position,location_context:context,...criteria}),
    value=>{setResult(value);setSelected(value.recommendations[0]??null);},
    e=>setError(e instanceof Error?e.message:'검색에 실패했습니다.'),()=>setBusy(false));
  },250);
  return()=>{clearTimeout(timer);gate.current.cancel();};
 },[position,criteria]);
 const searchRegion=()=>{const p=catalog?.presets.find(p=>p.id===region);if(!p)return;gpsGeneration.current++;setGpsBusy(false);setPosition({latitude:p.latitude,longitude:p.longitude,location_context:{source:'region',position_age_seconds:0}});};
 const searchGps=async()=>{const id=++gpsGeneration.current;gate.current.cancel();setResult(null);setSelected(null);setPosition(null);setBusy(false);setGpsBusy(true);setError('');
  try{const p=await locate();if(id!==gpsGeneration.current)return;receivedAt.current=Date.now()-p.location_context.position_age_seconds*1000;setPosition(p);}
  catch(e){if(id===gpsGeneration.current)setError(e instanceof Error?e.message:'위치 수신 실패');}
  finally{if(id===gpsGeneration.current)setGpsBusy(false);}
 };
 const hospitals=useMemo(()=>result?[...result.recommendations,...result.unmet_conditions,...result.unknown_information,...result.eta_failures,...result.qualified_not_selected]:[],[result]);
 const groups: [string,Hospital[]][] =result?[['조건 미충족',result.unmet_conditions],['정보 미확인',result.unknown_information],['경로 실패',result.eta_failures],['TOP 5 외 확인 후보',result.qualified_not_selected]]:[];
 const update=(key:keyof Criteria,value:boolean|string[])=>setCriteria(c=>({...c,[key]:value}));
 return <div className="app-shell">
  <aside className="rail"><a className="brand" href="#"><span className="brand-mark">✚</span><span>GoldenTime<b>119</b><small>의료자원 모니터링</small></span></a>
   <div className="rail-label">대시보드</div><a className="nav-item active" href="#dashboard">◉ <span>주변 병원 · 추천</span></a><a className="nav-item" href="#resources">▦ <span>의료자원 비교</span></a><a className="nav-item" href="#exceptions">☷ <span>미확인 · 제외 사유</span></a>
   <div className="rail-bottom"><span className="status-dot"/> 로컬 시뮬레이션<small>실제 의료 API 연결 없음<br/>실제 환자 수용 여부 미판정</small></div>
  </aside>
  <main id="dashboard">
   <header className="topbar"><span>GoldenTime119 / 의료자원 상황판</span><span className="test-tag">가상 데이터 테스트</span></header>
   <section className="page-heading"><div><span className="eyebrow">GOLDENTIME MEDICAL DASHBOARD</span><h1>가까운 병원, 확인된 의료정보</h1><p>필요한 의료자원을 비교하고 자동차 예상 이동시간을 확인하세요.</p></div><div className="clock-card"><span className="status-dot"/> 시뮬레이션 모드<small>실시간 의료정보가 아닙니다</small></div></section>
   <div className="simulation-banner"><b>가상 데이터 테스트</b><span>병원·병상·교통 정보는 모두 가상입니다. ETA는 고정 시나리오이며 실제 도로·구급차 도착시간이 아닙니다.</span></div>
   <section className="search-panel">
    <div className="search-top"><div><h2>검색 기준 위치</h2><p>{position?.location_context?.source==='browser_geolocation'?'동의한 현재 위치 · 가상 병원 검색':position?'선택 지역 중심 기준 · 실제 GPS 아님':'현재 위치를 허용하거나 개발용 지역을 선택해주세요.'}</p></div>
     <button className="gps-button" onClick={searchGps} disabled={gpsBusy}>{gpsBusy?'위치 수신 중…':'◎ 현재 위치로 검색'}</button>
     <label className="region-select"><span>대체 지역 / 개발용 위치</span><select value={region} onChange={e=>{setRegion(e.target.value);gpsGeneration.current++;setGpsBusy(false);const p=catalog?.presets.find(p=>p.id===e.target.value);if(p){setPosition({latitude:p.latitude,longitude:p.longitude,location_context:{source:'region',position_age_seconds:0}});}}}>{catalog?.presets.map(p=><option key={p.id} value={p.id}>{p.label}</option>)}</select></label>
     <button className="primary-button" disabled={!catalog} onClick={searchRegion}>추천 검색 <span>→</span></button>
    </div>
    <div className="conditions"><span className="condition-label">필요 의료자원</span>{([['needs_icu','일반 ICU'],['needs_general_inpatient','일반 입원실'],['needs_surgery_resources','수술실 자원']] as const).map(([key,label])=><label className={'check-chip '+(criteria[key]?'checked':'')} key={key}><input type="checkbox" checked={criteria[key]} onChange={e=>update(key,e.target.checked)}/>{label}</label>)}<label className="traffic-check"><input type="checkbox" checked={criteria.traffic_delay} onChange={e=>update('traffic_delay',e.target.checked)}/>가상 교통 지연</label></div>
    <details className="procedure-picker"><summary>중증질환 진료·시술 선택 <span>{criteria.selected_procedures.length} / 28</span></summary><p>선택 항목은 함께 평가합니다. 이 모의 자료의 중증질환 원천 갱신 시각은 없어 선택 시 미확인으로 처리됩니다.</p><label>진료·시술 항목 (복수 선택)<select multiple aria-label="중증질환 28개 항목" value={criteria.selected_procedures} onChange={e=>update('selected_procedures',Array.from(e.target.selectedOptions,o=>o.value))}>{catalog?.procedures.map(p=><option key={p.code} value={p.code}>{p.label}</option>)}</select></label><button className="text-button" onClick={()=>update('selected_procedures',[])}>선택 해제</button></details>
   </section>
   {error&&<div role="alert" className="error-banner">{error}</div>}
   <div aria-live="polite" className="result-meta"><span>{busy?'의료조건과 가상 경로를 비교하고 있습니다…':result?<>평가 후보 <b>{result.counts.evaluated}곳</b> · {stopText[result.discovery.stop_reason]||result.discovery.stop_reason}</>:'위치를 선택하면 검색 결과가 여기에 표시됩니다.'}</span><small>{result?'모의 평가 시각 '+timeText(result.timing.final_evaluated_at_utc):'사용자 동의 전 위치 수집 없음'}</small></div>
   <section className="metrics" id="resources">{resourceKeys.map((key,i)=>{const count=hospitals.filter(h=>h.medical_resources.items[key]?.information_status==='reported').length;return <article className={'metric metric-'+i} key={key}><span>{resourceLabels[i]} 보고값 확인</span><strong>{result?count:'—'}<small> / {hospitals.length}곳</small></strong><p>0 포함 · 누락·오래된 정보 제외</p></article>;})}</section>
   <section className="map-results">
    <article className="map-card"><div className="section-title"><div><h2>주변 응급의료기관</h2><p>번호는 추천 순위 · 클릭하여 의료정보 확인</p></div><span className="pill">가상 병원 위치</span></div><div className="map-wrapper"><HospitalMap hospitals={hospitals} position={position} selected={selected?.hospital_id??null} onSelect={selectHospital}/><div className="map-label">좌표 기반 가상 배경 · 실제 도로 아님</div><div className="map-legend"><i/> 추천 후보 <i className="gray"/> 기타 후보 <i className="blue"/> 검색 위치</div></div></article>
    <article className="ranking-card"><div className="section-title"><div><span className="eyebrow">CAR ETA RANKING</span><h2>추천 병원 TOP 5</h2></div><span className="pill teal">{result?.recommendations.length??0}곳</span></div><p className="ranking-note">데이터상 조건 확인 후 자동차 ETA 순</p>
    {result?.recommendations.length?result.recommendations.map(h=><button key={h.hospital_id} className={'hospital-card '+(selected?.hospital_id===h.hospital_id?'selected':'')} onClick={()=>setSelected(h)}><span className="rank-number">{h.rank}</span><div className="hospital-card-body"><div className="hospital-name">{h.name}</div><small>직선 {h.straight_distance_km.toFixed(1)}km · 모의 도로 {h.eta?.distance_km.toFixed(1)}km</small><div className="bed-chips">{resourceKeys.map((key,i)=><span key={key}>{resourceLabels[i]} <b>{countText(h.medical_resources.items[key])}</b></span>)}</div></div><span className="eta-value">{h.eta?.duration_min}<small>분 · 가상</small></span></button>):<div className="empty-state"><span>⌖</span><h3>{busy?'검색 중입니다':result?'확인된 추천이 없습니다':'검색을 시작해주세요'}</h3><p>{result?'미확인·조건 미충족 사유를 아래에서 확인하세요.':'위치를 선택하면 지도와 추천 목록을 함께 확인할 수 있습니다.'}</p></div>}
    <div className="rank-footer">일반 자동차 ETA · 실제 수용 가능 여부 미판정</div></article>
   </section>
   {selected&&<HospitalDetail hospital={selected}/>}
   {result&&<section className="exception-panel" id="exceptions"><div className="section-title"><h2>조건 미충족 · 미확인 · 경로 실패</h2><span className="muted">누락값을 0으로 바꾸지 않습니다</span></div>{groups.map(([label,rows])=><details key={label}><summary>{label}<span className="pill">{rows.length}곳</span></summary>{rows.length?rows.map(h=><div className="exception-row" key={h.hospital_id}><button className="text-button" onClick={()=>setSelected(h)}>{h.name}</button><span>{label==='경로 실패'?'모의 경로 조회 실패 · '+(h.route_failure_reason||'route_unavailable'):h.reasons.filter(r=>r.status!=='confirmed').flatMap(r=>r.details.map(d=>d.message)).join(' / ')||'자동차 ETA 기준 TOP 5 외 후보'}</span></div>):<p className="muted">해당 병원이 없습니다.</p>}</details>)}</section>}
   <footer><b>실시간 병동 병상 현황 모니터링 앱 개발</b><span>GoldenTime119 · 로컬 통합 테스트</span><p>현재는 병원 단위 보고 자원의 가상 데이터입니다. 실제 진료·수술 시행 또는 환자 수용을 확정하지 않습니다.</p></footer>
  </main>
 </div>;
}
