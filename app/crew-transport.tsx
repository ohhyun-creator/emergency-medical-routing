'use client';
import {useEffect,useMemo,useRef,useState} from 'react';
import {ArrowUpRight,CheckCircle2,Clock3,LocateFixed,MapPin,Navigation,PhoneCall,RefreshCw,Route as RouteIcon,ShieldCheck} from 'lucide-react';
import RoadMap,{type Route,type Target} from './road-map';
import PhoneNumber from './phone-number';
import KakaoNaviButton from './kakao-navi-button';
import HospitalDetails from './hospital-details';
import CrewCareEvidence from './crew-care-evidence';
import {careOptions,additionalResourceGroups,allResourceOptions,resourceText,requirementKey} from '../lib/crew-care.mjs';
import {formatUpdated,type Hospital,type Point,type Result} from './dashboard-data';
import {isRecentBedUpdate} from '../lib/bed-resources.mjs';
import {kmBetween,koreaPoint} from '../lib/geo.mjs';
import {resourceOptions,resourceValue,resourceCondition,selectCandidates,rankCandidates,requestRoutes,canStartTransfer,shouldReroute,routeIsCurrent} from '../lib/crew-transport.mjs';
import {demoOrigin,demoHospitals,demoRoadRoutes} from '../lib/crew-demo.mjs';
import useCrewLocation from './use-crew-location';
import {nativeRuntime} from '../lib/native-runtime';

type Candidate=Hospital&{distanceKm:number;condition:'met'|'unknown'|'not-met'};
type Contact={hospitalId:string;status:'contacting'|'accepted'|'declined';at:number;requirements:string;demo:boolean;person:string};
type RoadResult={routes:Route[];failedIds:string[];checked:string};
const conditionLabels={met:'병상·장비 공공 수치상 조건 충족',unknown:'병상·장비 정보 재확인 필요','not-met':'병상·장비 공공 수치상 조건 미충족'};
const contactLabels={contacting:'연락 중',accepted:'수용 확인 기록',declined:'수용 불가 기록'};
const time=(value?:string|number)=>value?new Date(value).toLocaleTimeString('ko-KR',{timeZone:'Asia/Seoul',hour12:false}):'미조회';

export default function CrewTransport(){
 const [origin,setOrigin]=useState<Point>();
 const [needs,setNeeds]=useState<string[]>(['hvec']);
 const [careNeeds,setCareNeeds]=useState<string[]>([]);
 const [hospitals,setHospitals]=useState<Hospital[]>([]);
 const [roads,setRoads]=useState<RoadResult>();
 const [selectedId,setSelectedId]=useState('');
 const [snapshot,setSnapshot]=useState<Hospital>();
 const [locked,setLocked]=useState<Hospital>();
 const [lockedRoute,setLockedRoute]=useState<Route>();
 const [contacts,setContacts]=useState<Record<string,Contact>>({});
 const [contactStatus,setContactStatus]=useState<Contact['status']>('contacting');
 const [person,setPerson]=useState('');
 const [demo,setDemo]=useState(false);
 const [busy,setBusy]=useState(false);
 const [bedError,setBedError]=useState('');
 const [routeError,setRouteError]=useState('');
 const [sourceChecked,setSourceChecked]=useState('');
 const [partial,setPartial]=useState(false);
 const [notice,setNotice]=useState('');
 const [picking,setPicking]=useState(false);
 const [automatic,setAutomatic]=useState(true);
 const [follow,setFollow]=useState(true);
 const [now,setNow]=useState(0);
 const pending=useRef<AbortController|null>(null);
 const lastRouting=useRef<{origin:Point;at:number}|undefined>(undefined);
 const lastAttempt=useRef(0);
 const latest=useRef({origin,needs,hospitals,demo,locked,selectedId});
 latest.current={origin,needs,hospitals,demo,locked,selectedId};
 const actions=useRef<{refresh:(beds?:boolean,background?:boolean,point?:Point)=>Promise<void>}>({refresh:async()=>{}});
 const gps=useCrewLocation(point=>{
  latest.current.origin=point;setOrigin(point);
  if(latest.current.locked&&lastRouting.current&&shouldReroute(lastRouting.current.origin,point,lastAttempt.current,Date.now(),lockedRoute?.line)){
   setNotice('위치 변화를 감지해 경로를 다시 조회합니다.');
   void actions.current.refresh(false,true,point);
  }
 });

 useEffect(()=>{setNow(Date.now());const timer=setInterval(()=>setNow(Date.now()),15000);return()=>{clearInterval(timer);pending.current?.abort();};},[]);
 const requirements=requirementKey(needs,careNeeds);
 const displayedResources=allResourceOptions.filter(([key])=>resourceOptions.some(([basic])=>basic===key)||needs.includes(key));
 const selectedCareLabels=careOptions.filter(option=>careNeeds.includes(option.key)).map(option=>option.label);
 const currentRoad=Boolean(routeIsCurrent(lastRouting.current?.origin,origin,roads?.checked,now)&&!routeError);
 const candidates=useMemo(()=>{
  const rows=selectCandidates(hospitals,origin,needs,now) as Candidate[];
  return rankCandidates(rows,currentRoad?roads?.routes??[]:[]) as Candidate[];
 },[hospitals,origin,needs,now,roads,currentRoad]);
 const selected=hospitals.find(h=>h.id===selectedId)??snapshot;
 const preview=locked?lockedRoute:selectedId?roads?.routes.find(route=>route.id===selectedId):undefined;
 const contact=selected?contacts[selected.id]:undefined;
 const canStart=canStartTransfer(selected,preview,contact,requirements,demo)&&currentRoad&&!busy;
 const toTarget=(h:Hospital):Target=>({...h,lat:h.lat!,lon:h.lon!,distanceKm:origin?kmBetween(origin,{lat:h.lat!,lon:h.lon!}):undefined,
  info:{address:h.address,phone:h.phone??h.mainPhone,er:h.er,icu:h.icu,or:h.or,updated:h.updated,recent:isRecentBedUpdate(h.updated,now)}});
 const targets=(locked?[locked]:selected&&!candidates.some(h=>h.id===selected.id)?[...candidates,selected]:candidates).map(toTarget);

 function cancel(){pending.current?.abort();pending.current=null;setBusy(false);}
 async function refresh(beds=true,background=false,point?:Point){
  const context=latest.current;const start=point??context.origin;if(!start)return;
  if(background&&pending.current)return;
  pending.current?.abort();const controller=new AbortController();pending.current=controller;setBusy(true);
  let rows=context.hospitals;
  try{
   if(beds||!rows.length){
    try{
     if(context.demo){rows=demoHospitals() as Hospital[];setSourceChecked(new Date().toISOString());setPartial(false);}
     else{
      const response=await fetch('/api/hospitals?region=all',{signal:controller.signal});const data=await response.json() as Result;
      if(!response.ok||!Array.isArray(data.hospitals))throw new Error('기관 정보를 불러오지 못했습니다.');
      controller.signal.throwIfAborted();rows=data.hospitals;setSourceChecked(data.checked??'');setPartial(Boolean(data.partial));
     }
     controller.signal.throwIfAborted();setHospitals(rows);setBedError('');
    }catch(error){
     if(controller.signal.aborted)return;
     setBedError('병상 정보 갱신에 실패했습니다. 마지막 조회 정보를 유지합니다.');
     if(!rows.length)return;
    }
   }
   let comparisons=context.locked?[context.locked]:selectCandidates(rows,start,context.needs,Date.now()) as Hospital[];
   const selectedRow=rows.find(h=>h.id===context.selectedId);
   if(!context.locked&&selectedRow&&!comparisons.some(h=>h.id===selectedRow.id))comparisons=[...comparisons.slice(0,7),selectedRow];
   if(!comparisons.length){setRoads(undefined);setRouteError('50km 이내에서 좌표가 있는 응급기관을 찾지 못했습니다.');return;}
   lastAttempt.current=Date.now();
   const result=context.demo?demoRoadRoutes(start,comparisons):await requestRoutes(start,comparisons,fetch,controller.signal);
   controller.signal.throwIfAborted();
   if(!result.routes.length){setRouteError('경로 갱신에 실패했습니다. 이전 경로가 있으면 유지합니다. 다시 조회해 주세요.');return;}
   setRoads(result);setRouteError('');lastRouting.current={origin:start,at:Date.now()};
   if(context.locked){const next=result.routes.find((route:Route)=>route.id===context.locked?.id);if(next)setLockedRoute(next);}
  }catch(error){if(!controller.signal.aborted)setRouteError('경로 갱신에 실패했습니다. 마지막 성공 경로를 유지합니다.');}
  finally{if(pending.current===controller){pending.current=null;setBusy(false);}}
 }
 actions.current.refresh=refresh;
 useEffect(()=>{
  if(!automatic||!origin||!hospitals.length)return;
  const beds=setInterval(()=>{if(!document.hidden)void actions.current.refresh(true,true);},60000);
  const route=setInterval(()=>{if(!document.hidden&&latest.current.locked)void actions.current.refresh(false,true);},30000);
  return()=>{clearInterval(beds);clearInterval(route);};
 },[automatic,Boolean(origin),Boolean(hospitals.length)]);

 function resetSession(nextDemo=false){
  cancel();gps.stop();setOrigin(undefined);setHospitals([]);setRoads(undefined);setSelectedId('');setSnapshot(undefined);setLocked(undefined);setLockedRoute(undefined);setContacts({});setPerson('');setContactStatus('contacting');setNotice('');setBedError('');setRouteError('');setSourceChecked('');setPartial(false);setPicking(false);setDemo(nextDemo);lastRouting.current=undefined;lastAttempt.current=0;
 }
 function beginDemo(){
  resetSession(true);const rows=demoHospitals() as Hospital[];const choices=selectCandidates(rows,demoOrigin,needs,Date.now());
  setOrigin(demoOrigin);setHospitals(rows);setRoads(demoRoadRoutes(demoOrigin,choices));setSourceChecked(new Date().toISOString());lastRouting.current={origin:demoOrigin,at:Date.now()};lastAttempt.current=Date.now();
 }
 function pick(point:Point){
  if(!picking||locked)return;if(!koreaPoint(point.lat,point.lon)){setNotice('대한민국 내 출발지를 선택해 주세요.');return;}
  cancel();gps.stop();setOrigin(point);latest.current.origin=point;setRoads(undefined);setRouteError('');setPicking(false);lastRouting.current=undefined;setNotice('출발지를 지정했습니다. 병원 후보·경로 조회를 눌러 주세요.');
 }
 function changeNeeds(key:string){
  cancel();setNeeds(current=>current.includes(key)?current.filter(value=>value!==key):[...current,key]);setContacts({});setSelectedId('');setSnapshot(undefined);setRoads(undefined);setPerson('');setNotice('필요 자원이 바뀌었습니다. 후보를 다시 조회하고 병원 수용 여부를 재확인해 주세요.');
 }
 function changeCare(key:string){
  if(locked)return;
  cancel();setCareNeeds(current=>current.includes(key)?current.filter(value=>value!==key):[...current,key]);setContacts({});setSelectedId('');setSnapshot(undefined);setRoads(undefined);setPerson('');setContactStatus('contacting');setNotice('필요 진료가 바뀌었습니다. 후보를 다시 조회하고 선택한 진료의 수용 여부를 병원에 확인해 주세요.');
 }
 function choose(h:Hospital){setSelectedId(h.id);setSnapshot(h);setPerson('');setContactStatus('contacting');setNotice('병원과 연락해 확인한 결과를 직접 기록해 주세요.');}
 function recordContact(){
  if(!selected)return;
  const record:Contact={hospitalId:selected.id,status:contactStatus,at:Date.now(),requirements,demo,person:person.trim()};setContacts(previous=>({...previous,[selected.id]:record}));
  setNotice(contactStatus==='accepted'?'수용 확인을 직접 기록했습니다. 경로를 확인한 뒤 이송을 시작할 수 있습니다.':'연락 결과를 기록했습니다.');
 }
 function startTransfer(){
  if(!canStart||!selected||!preview)return;
  cancel();setLocked(selected);setLockedRoute(preview);setPicking(false);setNotice('목적지를 고정했습니다. 정보가 바뀌어도 목적지는 자동 변경되지 않습니다.');
 }
 function demoMove(){
  if(!origin)return;const point={lat:origin.lat,lon:origin.lon+.003};setOrigin(point);latest.current.origin=point;void refresh(false,false,point);setNotice('가상 차량 위치를 이동했습니다. 선택한 병원을 유지하며 경로를 갱신합니다.');
 }
 const destination=locked??selected;
 const external=origin&&destination&&'https://map.kakao.com/link/from/'+encodeURIComponent('출발지')+','+origin.lat+','+origin.lon+'/to/'+encodeURIComponent(destination.name)+','+destination.lat+','+destination.lon;
 return <section className="crew-workspace">
  <div className="crew-banner"><div><div className="crew-eyebrow"><ShieldCheck size={16}/> 구급대원 이송 지원</div><h2>{locked?'선택한 병원으로 이송 중':'병원 비교부터 수용 확인까지'}</h2><p>공공데이터·일반 차량 경로를 활용합니다. 병원·119 시스템 자동 연동은 없습니다.</p></div></div>
  {demo&&<div className="crew-demo-note" role="status">가상 시연 모드 · 병원, 병상, 시간과 경로가 모두 시연 데이터입니다. 실제 수용 확인과 무관합니다.</div>}
  <ol className="crew-steps" aria-label="이송 단계"><li className={!locked?'active':''}>1. 후보 비교</li><li className={selected&&!locked?'active':''}>2. 연락·수용 기록</li><li className={locked?'active':''}>3. 이송 추적</li></ol>
  <div className="crew-layout"><div className="crew-side">
   <div className="hospital crew-origin"><h3><MapPin size={18}/> 출발지·위치 추적</h3><p>{origin?origin.lat.toFixed(5)+', '+origin.lon.toFixed(5):'GPS 또는 지도에서 출발지를 지정하세요.'}</p>
    <div className="crew-button-row"><button className="outline" disabled={demo} onClick={()=>gps.enabled?gps.stop():gps.start()}><LocateFixed size={16}/>{gps.enabled?'GPS 추적 중지':'GPS 추적 시작'}</button><button className="outline" disabled={Boolean(locked)||demo} aria-pressed={picking} onClick={()=>setPicking(value=>!value)}>지도에서 출발지 지정</button></div>
    <p className="quiet">{gps.enabled?(nativeRuntime()?'네이티브 GPS 추적 켜짐 · 기기 권한·배터리 설정에 따라 제한될 수 있음':'GPS 추적 켜짐 · 화면을 열어 둔 동안 갱신'):'GPS 추적 꺼짐'}{gps.fix&&` · 마지막 오차 약 ${Math.ceil(gps.fix.accuracy)}m · ${time(gps.fix.at)}`}</p>
    {gps.error&&<p className="inline-alert" role="status">{gps.error}</p>}
    <fieldset className="crew-needs crew-care-choices" disabled={Boolean(locked)}><legend>필요한 진료 · 대원 판단으로 선택</legend>{careOptions.map(option=><label key={option.key}><input type="checkbox" checked={careNeeds.includes(option.key)} onChange={()=>changeCare(option.key)}/>{option.label}</label>)}</fieldset>
    <p className="quiet">복수 선택 가능 · 선택한 진료의 관련 공개 정보를 후보별로 확인합니다. 진료 가능 여부 미확인 기관도 후보에 남깁니다.</p>
    <fieldset className="crew-needs" disabled={Boolean(locked)}><legend>기본 병상·시설</legend>{resourceOptions.map(([key,label])=><label key={key}><input type="checkbox" checked={needs.includes(key)} onChange={()=>changeNeeds(key)}/>{label}</label>)}</fieldset>
    <details className="crew-extra-needs"><summary>추가 조건 · 병상·장비 {needs.filter(key=>!resourceOptions.some(([basic])=>basic===key)).length}개 선택</summary>{additionalResourceGroups.map(([group,items])=><fieldset className="crew-needs" key={group} disabled={Boolean(locked)}><legend>{group}</legend>{items.map(([key,label])=><label key={key}><input type="checkbox" checked={needs.includes(key)} onChange={()=>changeNeeds(key)}/>{label}</label>)}</fieldset>)}</details>
    <div className="crew-selected-needs"><strong>선택한 조건</strong><p>진료: {selectedCareLabels.join(' · ')||'미선택'}</p><p>병상·장비: {allResourceOptions.filter(([key])=>needs.includes(key)).map(([,label])=>label).join(' · ')||'미선택'}</p></div>
    <p className="quiet">장비 등록·보유와 현재 사용 가능 여부는 다릅니다. 미확인·이전 입력 정보는 전화 확인이 필요하며 후보에서 자동 제외하지 않습니다.</p>
    <p className="quiet">진료 적합성·환자 수용 여부는 병원에 별도 확인해야 합니다.</p>
    <button className="primary" disabled={!origin||busy} onClick={()=>void refresh(true)}><RefreshCw size={16}/>{busy?'정보·경로 조회 중':locked?'병상·선택 경로 새로고침':'병원 후보·경로 조회'}</button>
    <label className="refresh-switch"><input type="checkbox" checked={automatic} onChange={event=>setAutomatic(event.target.checked)}/>병상 1분 · 이송 경로 30초 자동 갱신</label>
    <div className="crew-timestamps"><span>병상 조회 {time(sourceChecked)}</span><span>{demo?'가상 경로':'교통 경로'} 조회 {time(roads?.checked)}</span></div>
   </div>
   {selected&&<div className="hospital crew-contact" aria-label="선택 병원 연락과 수용 기록"><h3><PhoneCall size={18}/>{locked?'확정 목적지':'선택 병원'} · {selected.name}</h3><p className="quiet">{selected.address}</p><PhoneNumber value={selected.phone??selected.mainPhone}/>
    {preview&&<div className="crew-eta">{demo?'가상 ':''}{Math.max(1,Math.ceil(preview.seconds/60))}분 <small>· {(preview.meters/1000).toFixed(1)}km</small>{!currentRoad&&<span> 이전 조회 경로 · 현재 위치·시간 기준 재조회 필요</span>}</div>}
    <p className="quiet">일반 응급실 {selected.er??'미확인'} · 중환자실 {selected.icu??'미확인'} · 입력 {formatUpdated(selected.updated)}</p>
    {contact&&<div className={'crew-contact-status '+contact.status}><CheckCircle2 size={16}/>{demo?'시연 ':''}{contactLabels[contact.status]} · {time(contact.at)}{contact.person&&' · '+contact.person}</div>}
    <div className="crew-selected-needs"><strong>수용 확인할 조건</strong><p>진료: {selectedCareLabels.join(' · ')||'미선택'}</p><p>병상·장비: {allResourceOptions.filter(([key])=>needs.includes(key)).map(([,label])=>label).join(' · ')||'미선택'}</p></div>{locked&&careNeeds.length>0&&<CrewCareEvidence hospital={selected} needs={careNeeds} revision={sourceChecked}/>}
    <label className="crew-field">병원과 연락한 결과<select aria-label="병원 연락 결과" value={contactStatus} onChange={event=>setContactStatus(event.target.value as Contact['status'])}><option value="contacting">연락 중</option><option value="accepted">수용 확인됨</option><option value="declined">수용 불가</option></select></label><label className="crew-field">확인 상대·담당자 (선택)<input maxLength={40} value={person} onChange={event=>setPerson(event.target.value)}/></label><button className="outline" onClick={recordContact}>{demo?'시연 연락 결과 저장':'연락 결과 직접 기록'}</button>
    <p className="quiet">대원이 직접 입력한 기록입니다. 수용 상태는 자동 갱신되지 않습니다. 이송 전 병원에 재확인하고 결과를 기록해 주세요. 이 화면에서만 유지되며 다른 대원에게 공유되지 않습니다.</p>
    {!locked?<><button className="primary" disabled={!canStart} onClick={startTransfer}><Navigation size={17}/>{demo?'가상 이송 시작':'수용 확인 후 이송 시작'}</button>{!canStart&&<p className="quiet">선택 병원의 수용 확인 기록과 현재 위치 기준 경로 조회가 필요합니다.</p>}</>:<><p className="crew-lock-note">목적지 고정 · 경로가 바뀌어도 병원은 유지합니다.</p>{demo&&<button className="outline" onClick={demoMove} disabled={busy}>가상 차량 200m 이상 이동</button>}<button className="outline" onClick={()=>{cancel();gps.stop();setLocked(undefined);setLockedRoute(undefined);setContacts({});setNotice('이송을 종료했습니다. 다음 이송은 새로 수용 확인을 기록해 주세요.');}}>이송 종료</button></>}
    {destination&&!demo&&<KakaoNaviButton destination={destination}/>}
    {external&&!demo&&<a className="route-external" href={external} target="_blank" rel="noreferrer">보조: 카카오맵에서 경로 확인 <ArrowUpRight size={15}/></a>}
   </div>}
  </div><div className="crew-main">
   <div className="crew-messages" aria-live="polite">{notice&&<p>{notice}</p>}{bedError&&<p className="inline-alert">{bedError}</p>}{routeError&&<p className="inline-alert">{routeError}</p>}{roads&&!currentRoad&&!busy&&!routeError&&<p className="inline-alert">이전 조회 경로입니다. 현재 위치·시간 기준으로 다시 조회해 주세요.</p>}{roads&&roads.failedIds.length>0&&<p className="inline-alert">후보 {roads.failedIds.length}곳의 도로 경로를 확인하지 못했습니다. 해당 병원의 예상시간은 미확인입니다.</p>}{partial&&<p className="inline-alert">병상 API 일부 응답이 없어 해당 수치는 미확인입니다.</p>}{locked&&selected&&resourceCondition(selected,needs,now)!=='met'&&<p className="inline-alert">선택 병원의 공공 수치가 선택 조건을 충족하지 않거나 이전 입력 정보입니다. 병원에 재확인해 주세요. 목적지는 유지합니다.</p>}{locked&&contact?.status!=='accepted'&&<p className="inline-alert">선택 병원의 수용 확인 기록이 변경되었습니다. 병원·상황실과 다시 확인해 주세요. 목적지는 자동 변경되지 않습니다.</p>}</div>
   <div className="crew-map"><div className="map-instructions"><MapPin size={15}/>{picking?'지도를 클릭해 출발지를 지정하세요.':locked?'선택한 병원으로 이송 중입니다.':'후보를 선택하면 해당 경로를 지도에서 확인할 수 있습니다.'}{locked&&<button className="outline" aria-pressed={follow} onClick={()=>setFollow(value=>!value)}>차량 따라가기 {follow?'켜짐':'꺼짐'}</button>}</div><RoadMap origin={origin} targets={targets} route={preview} onPick={pick} onChoose={target=>{if(!locked){const row=hospitals.find(h=>h.id===target.id);if(row)choose(row);}}} selectedId={locked?.id??selectedId} followOrigin={Boolean(locked)&&follow}/></div>
   {!locked&&<><div className="crew-list-title"><h3>주변 응급기관 후보 {candidates.length>0&&<span>{candidates.length}곳</span>}</h3><p>병상·장비 공공 수치 조건, 조회된 도로 시간순으로 비교합니다. 진료 선택은 관련 정보·전화 확인용이며 진료 가능 순위를 뜻하지 않습니다. 최대 8곳 · 50km 이내</p></div>
    {!candidates.length&&<div className="empty"><RouteIcon size={24}/><h3>출발지를 지정하고 후보를 조회하세요.</h3><p>GPS 추적 시작 또는 지도에서 출발지 지정 후 병원 후보·경로 조회를 눌러 주세요.</p></div>}
    <div className="crew-candidates">{candidates.map(h=>{const road=roads?.routes.find(route=>route.id===h.id);const record=contacts[h.id];return <article className={'hospital crew-candidate '+(selectedId===h.id?'selected':'')} key={h.id}>
     <div className="crew-candidate-head"><span className={'crew-condition '+h.condition}>{conditionLabels[h.condition]}</span><strong>{road?(!currentRoad?'이전 ':demo?'가상 ':'')+Math.max(1,Math.ceil(road.seconds/60))+'분':'경로 미확인'}</strong></div><h3>{h.name}</h3><p className="quiet">{h.address}</p><p className="quiet">직선 {h.distanceKm.toFixed(1)}km{road&&' · 도로 '+(road.meters/1000).toFixed(1)+'km'}</p>
     <div className="crew-resource-values">{displayedResources.map(([key,label])=><span key={key}>{label} <b>{resourceText(resourceValue(h,key))}</b></span>)}</div><p className="quiet">병상 입력 {formatUpdated(h.updated)}{!isRecentBedUpdate(h.updated,now)&&' · 이전 입력 또는 시각 미확인'}</p>
     <PhoneNumber value={h.phone??h.mainPhone}/>{!demo&&careNeeds.length>0&&<CrewCareEvidence hospital={h} needs={careNeeds} revision={sourceChecked}/>}{!demo&&<HospitalDetails hospital={h}/>}{record&&<p className={'crew-contact-status '+record.status}>{contactLabels[record.status]} · {time(record.at)}</p>}<button className="outline" disabled={busy} aria-pressed={selectedId===h.id} onClick={()=>choose(h)}>{selectedId===h.id?'선택됨':'이 병원 선택·연락'}</button>
    </article>;})}</div></>}
   {locked&&<div className="hospital crew-enroute" aria-label="이송 중 상태"><h3><Navigation size={18}/> 목적지 · {locked.name}</h3><p>{preview?(!currentRoad?'이전 조회 예상시간 ':demo?'가상 도착 예상 ':'일반 차량 기준 도착 예상 ')+Math.max(1,Math.ceil(preview.seconds/60))+'분':'마지막 경로를 확인해 주세요.'}</p>{origin&&locked.lat!==null&&locked.lon!==null&&kmBetween(origin,{lat:locked.lat,lon:locked.lon})<.1&&<p>목적지 인근입니다. 실제 도착·인계 후 이송 종료를 눌러 주세요.</p>}<p className="quiet">GPS와 교통 경로는 각각의 마지막 갱신 시각을 확인하세요. 통신 실패 시 마지막 경로를 유지합니다.</p></div>}
  </div></div>
 </section>;
}
