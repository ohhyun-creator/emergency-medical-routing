'use client';
import { useEffect, useState } from 'react';
import type { Facility } from './facility-dashboard';
export default function PharmacyHours({facility}:{facility:Facility}){
 const [open,setOpen]=useState(false),[detail,setDetail]=useState<Facility>(),[error,setError]=useState(''),[loading,setLoading]=useState(false),[attempt,setAttempt]=useState(0);
 useEffect(()=>{if(!open||detail)return;const controller=new AbortController();setLoading(true);setError('');
  fetch('/api/facilities?'+new URLSearchParams({kind:'pharmacy',detail:'1',hpid:facility.id}),{signal:controller.signal}).then(async r=>{const data=await r.json() as {facility?:Facility;error?:string};if(!r.ok||!data.facility)throw Error(data.error||'상세 운영시간을 불러오지 못했습니다.');if(!controller.signal.aborted)setDetail(data.facility)}).catch(e=>{if(!controller.signal.aborted)setError(e.message)}).finally(()=>{if(!controller.signal.aborted)setLoading(false)});
  return()=>controller.abort();
 },[open,facility.id,detail,attempt]);
 const hours=facility.hours.map((h,i)=>({day:h.day,start:detail?.hours[i]?.start??h.start,end:detail?.hours[i]?.end??h.end}));
 return <details className="hospital-details" onToggle={e=>setOpen(e.currentTarget.open)}><summary>운영시간 · 추가 정보</summary>
  {open&&<>{loading&&<p role="status">약국 상세 운영시간을 확인하고 있습니다.</p>}{error&&<p role="status">{error} <button className="outline" onClick={()=>setAttempt(v=>v+1)}>다시 확인</button></p>}
  <dl className="facility-hours">{hours.map(h=><div key={h.day}><dt>{h.day}</dt><dd>{h.start&&h.end?h.start+' ~ '+h.end:h.start?'시작 '+h.start+' · 종료 미확인':h.end?'시작 미확인 · 종료 '+h.end:loading?'조회 중':'미확인'}</dd></div>)}</dl>
  {(detail?.note??facility.note)&&<p>{detail?.note??facility.note}</p>}
  <p>공공데이터의 신고 운영시간입니다. 시간 미제공은 휴무를 뜻하지 않습니다. 공휴일·임시 휴무는 방문 전 전화로 확인하세요.</p></>}
 </details>;
}
