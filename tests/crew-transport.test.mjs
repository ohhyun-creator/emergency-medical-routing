import assert from 'node:assert/strict';
import {test} from 'node:test';
const d=await import('../lib/crew-transport.mjs').catch(e=>{if(e.code==='ERR_MODULE_NOT_FOUND')return {};throw e;});
const now=Date.parse('2026-11-09T03:00:00+09:00');
const origin={lat:37.57,lon:127};
const hospital=(id,lon,er=2,updated='20261109025900')=>({id,name:id,lat:37.57,lon,er,icu:null,or:null,updated,address:'서울특별시 종로구',phone:'02-123-4567',mainPhone:'02-123-4567'});

test('resource criteria use fresh input and preserve unknown or stale as unconfirmed',()=>{
 assert.equal(d.resourceCondition?.(hospital('a',127),['hvec'],now),'met');
 assert.equal(d.resourceCondition?.(hospital('a',127,0),['hvec'],now),'not-met');
 assert.equal(d.resourceCondition?.(hospital('a',127,2,'20261108010000'),['hvec'],now),'unknown');
 assert.equal(d.resourceCondition?.(hospital('a',127),['hvec','hvicc'],now),'unknown');
});

test('candidate selection evaluates criteria before the eight-candidate bound and deduplicates IDs',()=>{
 const rows=[...Array.from({length:8},(_,i)=>hospital('zero'+i,127+i*.001,0)),hospital('met',127.02),hospital('met',127.02),hospital('far',130)];
 const result=d.selectCandidates?.(rows,origin,['hvec'],now);
 assert.equal(result?.length,8);assert.equal(result?.[0].id,'met');assert.equal(new Set(result?.map(x=>x.id)).size,8);
});

test('road ETA reorders candidates independently of straight-line proximity',()=>{
 const candidates=[{...hospital('near',127.001),distanceKm:.1,condition:'met'},{...hospital('fast',127.02),distanceKm:2,condition:'met'}];
 assert.deepEqual(d.rankCandidates?.(candidates,[{id:'near',seconds:900},{id:'fast',seconds:300}])?.map(x=>x.id),['fast','near']);
});

test('eight targets are routed in batches of three with partial failures disclosed',async()=>{
 const targets=Array.from({length:8},(_,i)=>hospital(String(i),127+i*.001));
 const calls=[];const request=async(url,init)=>{const body=JSON.parse(init.body);calls.push(body.targets.length);if(body.targets.some(x=>x.id==='3'))return new Response('{}',{status:502});return Response.json({routes:body.targets.map((x,i)=>({id:x.id,name:x.name,seconds:100+i,meters:1000,line:[[37.57,127],[37.58,127.01]]})),checked:new Date(now).toISOString()});};
 const result=await d.requestRoutes?.(origin,targets,request);
 assert.deepEqual(calls,[3,3,2]);assert.equal(result?.routes.length,5);assert.deepEqual(result?.failedIds,['3','4','5']);
});

test('an aborted route refresh cannot become a successful empty result',async()=>{
 const controller=new AbortController();controller.abort();
 await assert.rejects(async()=>{if(!d.requestRoutes)throw new Error('missing route implementation');await d.requestRoutes(origin,[hospital('a',127)],async()=>Response.json({routes:[]}),controller.signal);},{name:'AbortError'});
});

test('transfer requires acceptance tied to the selected hospital, resource criteria and data mode',()=>{
 const target=hospital('a',127);const route={id:'a'};const record={hospitalId:'a',status:'accepted',requirements:'hvec',demo:false,at:now};
 assert.equal(d.canStartTransfer?.(target,route,record,'hvec',false),true);
 for(const change of [{status:'contacting'},{hospitalId:'b'},{requirements:'hv28'},{demo:true}])assert.equal(d.canStartTransfer?.(target,route,{...record,...change},'hvec',false),false);
 assert.equal(d.canStartTransfer?.(target,{id:'b'},record,'hvec',false),false);
});

test('reroutes are throttled and detect meaningful motion and deviation',()=>{
 const line=[[37.57,127],[37.57,127.02]];
 assert.equal(d.shouldReroute?.(origin,{lat:37.57,lon:127.004},now-11000,now,line),true);
 assert.equal(d.shouldReroute?.(origin,{lat:37.57,lon:127.004},now-5000,now,line),false);
 assert.equal(d.shouldReroute?.(origin,{lat:37.5715,lon:127},now-11000,now,line),true);
 assert.equal(d.shouldReroute?.(origin,{lat:37.57001,lon:127},now-11000,now,line),false);
});

test('route freshness expires with age, position changes or invalid timestamps',()=>{
 assert.equal(d.routeIsCurrent?.(origin,origin,new Date(now-10000).toISOString(),now),true);
 assert.equal(d.routeIsCurrent?.(origin,origin,new Date(now-121000).toISOString(),now),false);
 assert.equal(d.routeIsCurrent?.(origin,{lat:37.57,lon:127.005},new Date(now).toISOString(),now),false);
 assert.equal(d.routeIsCurrent?.(origin,origin,'not a timestamp',now),false);
});
