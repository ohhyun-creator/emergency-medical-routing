import {searchTargets} from './assistant-actions.mjs';
import {koreaPoint,kmBetween} from './geo.mjs';
import {regions,districtDirectory} from './regions.mjs';
// Coordinates and public results stay in the client; no model-generated institutions.
export async function findChatHospitals({target,point,region='',district='',signal},fetcher=fetch){
 signal?.throwIfAborted();
 if(!Object.hasOwn(searchTargets,target))throw new Error('검색할 진료과 또는 시설을 선택해 주세요.');
 if(!point&&!regions.includes(region))throw new Error('지역을 선택해 주세요.');
 if(point&&!koreaPoint(point.lat,point.lon))throw new Error('대한민국 내 위치에서 검색해 주세요.');
 if(district && !(districtDirectory[region]??'').split(' ').map(name=>name.replaceAll('/',' ')).includes(district))throw new Error('선택한 지역의 시·군·구를 확인해 주세요.');
 const selected=searchTargets[target],facility=['pharmacy','aed'].includes(selected.mode);
 const params=new URLSearchParams({region:point?'all':region,district:point?'':district});
 if(selected.mode==='clinic'){
  params.set('mode','clinic');params.set('specialty',selected.specialty);params.set('page','1');params.set('keyword','');
 }
 if(facility){params.set('kind',selected.mode);params.set('page','1');}
 if(point && selected.mode!=='er'){params.set('lat',point.lat.toFixed(5));params.set('lon',point.lon.toFixed(5));}
 const response=await fetcher((facility?'/api/facilities?':'/api/hospitals?')+params,{signal});
 const data=await response.json();signal?.throwIfAborted();
 const records=facility?data.facilities:data.hospitals;
 if(!response.ok||!Array.isArray(records))throw new Error(typeof data.error==='string'?data.error:'공공데이터 조회에 실패했습니다. 다시 검색해 주세요.');
 const seen=new Set();
 let rows=records.filter(h=>h&&typeof h.id==='string'&&typeof h.name==='string'&&!seen.has(h.id)&&seen.add(h.id));
 if(point)rows=rows.filter(h=>koreaPoint(h.lat,h.lon)).map(h=>({...h,distanceKm:kmBetween(point,h)})).filter(h=>h.distanceKm<=(selected.mode==='er'?20:5)).sort((a,b)=>a.distanceKm-b.distanceKm);
 const total=point?rows.length:Math.max(rows.length,Number(data.total)||0);
 return {hospitals:rows.slice(0,5),partial:!!data.partial,total,hasMore:total>5,checked:new Date().toISOString(),
  scope:point?`내 위치 반경 ${selected.mode==='er'?20:5}km · 직선거리순`:[region,district].filter(Boolean).join(' '),region:point?'all':region,district:point?'':district,point};
}
