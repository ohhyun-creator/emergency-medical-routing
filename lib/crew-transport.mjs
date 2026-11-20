import {isRecentBedUpdate} from './bed-resources.mjs';
import {kmBetween,koreaPoint} from './geo.mjs';

export const resourceOptions=[['hvec','일반 응급실'],['hv28','소아 응급실'],['hvicc','일반 중환자실'],['hvoc','수술실']];
export function resourceValue(h,key){
 const fallback={hvec:h.er,hvicc:h.icu,hvoc:h.or};
 return h.resources?.[key]?.value ?? fallback[key] ?? null;
}
/** @returns {'met'|'not-met'|'unknown'} */
export function resourceCondition(h,needs,now=Date.now()){
 if(!needs.length)return 'unknown';
 if(!isRecentBedUpdate(h.updated,now))return 'unknown';
 const values=needs.map(key=>resourceValue(h,key));
 if(values.some(value=>typeof value==='number'&&value<=0 || value===false))return 'not-met';
 return values.every(value=>typeof value==='number'&&value>0 || value===true)?'met':'unknown';
}
export function selectCandidates(hospitals,origin,needs,now=Date.now()){
 if(!origin||!koreaPoint(origin.lat,origin.lon))return [];
 const rows=[...new Map(hospitals.filter(h=>koreaPoint(h.lat,h.lon)).map(h=>[h.id,h])).values()]
  .map(h=>({...h,distanceKm:kmBetween(origin,h),condition:resourceCondition(h,needs,now)})).filter(h=>h.distanceKm<=50);
 const priority={met:0,unknown:1,'not-met':2};
 return rows.sort((a,b)=>priority[a.condition]-priority[b.condition]||a.distanceKm-b.distanceKm).slice(0,8);
}
export function rankCandidates(candidates,routes){
 const times=new Map(routes.map(route=>[route.id,route.seconds]));const priority={met:0,unknown:1,'not-met':2};
 return [...candidates].sort((a,b)=>priority[a.condition]-priority[b.condition]||
  (times.get(a.id)??Infinity)-(times.get(b.id)??Infinity)||a.distanceKm-b.distanceKm);
}
export async function requestRoutes(origin,targets,request=fetch,signal){
 signal?.throwIfAborted();
 const unique=[...new Map(targets.map(target=>[target.id,target])).values()].slice(0,8);
 const batches=[];for(let i=0;i<unique.length;i+=3)batches.push(unique.slice(i,i+3));
 const results=await Promise.allSettled(batches.map(async batch=>{
  const response=await request('/api/routes',{method:'POST',headers:{'Content-Type':'application/json'},signal,
   body:JSON.stringify({origin,targets:batch.map(({id,name,lat,lon})=>({id,name,lat,lon}))})});
  const data=await response.json();if(!response.ok)throw new Error(data.error??'경로 조회에 실패했습니다.');
  if(!Array.isArray(data.routes))throw new Error('경로 응답을 확인할 수 없습니다.');
  return data.routes.filter(route=>batch.some(target=>target.id===route.id)&&Number.isFinite(route.seconds)&&route.seconds>=0&&
   Number.isFinite(route.meters)&&route.meters>=0&&Array.isArray(route.line)&&route.line.length>=2&&route.line.every(p=>Array.isArray(p)&&koreaPoint(p[0],p[1])));
 }));
 signal?.throwIfAborted();
 const routes=[...new Map(results.flatMap(result=>result.status==='fulfilled'?result.value:[]).map(route=>[route.id,route])).values()].sort((a,b)=>a.seconds-b.seconds);
 const found=new Set(routes.map(route=>route.id));
 return {routes,failedIds:unique.filter(target=>!found.has(target.id)).map(target=>target.id),checked:new Date().toISOString()};
}
export function canStartTransfer(target,route,record,requirements,demo){
 return Boolean(target&&route&&route.id===target.id&&record?.status==='accepted'&&record.hospitalId===target.id&&
  record.requirements===requirements&&record.demo===demo&&Number.isFinite(record.at));
}
export function routeDeviationKm(point,line){
 if(!line?.length)return 0;
 const scale=Math.cos(point.lat*Math.PI/180);let best=Infinity;
 for(let i=0;i<line.length-1;i++){
  const a={x:(line[i][1]-point.lon)*111.32*scale,y:(line[i][0]-point.lat)*111.32};
  const b={x:(line[i+1][1]-point.lon)*111.32*scale,y:(line[i+1][0]-point.lat)*111.32};
  const dx=b.x-a.x,dy=b.y-a.y;const t=Math.max(0,Math.min(1,-(a.x*dx+a.y*dy)/(dx*dx+dy*dy||1)));
  best=Math.min(best,Math.hypot(a.x+t*dx,a.y+t*dy));
 }
 return best;
}
export function shouldReroute(lastOrigin,current,lastAt,now,line){
 if(!lastOrigin||now-lastAt<10000)return false;
 return kmBetween(lastOrigin,current)>=.2||routeDeviationKm(current,line)>=.15;
}
export function routeIsCurrent(lastOrigin,current,checked,now=Date.now()){
 if(!lastOrigin||!current||!checked)return false;
 const age=now-Date.parse(checked);
 return Number.isFinite(age)&&age>=-120000&&age<=120000&&kmBetween(lastOrigin,current)<.2;
}
