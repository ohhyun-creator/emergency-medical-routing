import test from 'node:test';
import assert from 'node:assert/strict';
import {findChatHospitals} from '../lib/assistant-search.mjs';
test('chat calls actual clinic endpoint with specialty and coordinates and sorts close results',async()=>{
 const result=await findChatHospitals({target:'internal',point:{lat:37.5,lon:127},signal:undefined},async(url)=>{
  const p=new URL(url,'https://example.com').searchParams;
  assert.equal(p.get('mode'),'clinic');assert.equal(p.get('specialty'),'D001');assert.equal(p.get('lat'),'37.50000');
  return Response.json({hospitals:[{id:'far',name:'먼 병원',lat:36,lon:127},{id:'near',name:'가까운 병원',lat:37.501,lon:127},{id:'missing',name:'좌표 미확인',lat:null,lon:null}]});
 });
 assert.deepEqual(result.hospitals.map(h=>h.id),['near']);
});
test('regional fallback needs no location and reports partial data',async()=>{
 const r=await findChatHospitals({target:'internal',region:'서울특별시'},async url=>{
 assert.equal(new URL(url,'https://example.com').searchParams.get('lat'),null);
 return Response.json({hospitals:[{id:'one',name:'fixture'}],partial:true,total:50});
 });
 assert.equal(r.partial,true);assert.equal(r.scope,'서울특별시');
});
test('unknown target, invalid location, and failed API never fabricate hospitals',async()=>{
 await assert.rejects(findChatHospitals({target:'__proto__',region:'서울특별시'}));
 await assert.rejects(findChatHospitals({target:'internal',point:{lat:0,lon:0}}));
 await assert.rejects(findChatHospitals({target:'internal',region:'서울특별시'},async()=>Response.json({error:'조회 실패'},{status:503})),/조회 실패/);
});
test('explicit district is retained and result count discloses omitted cards',async()=>{
 const r=await findChatHospitals({target:'internal',region:'부산광역시',district:'해운대구'},async url=>{
  const p=new URL(url,'https://example.com').searchParams;
  assert.equal(p.get('region'),'부산광역시');assert.equal(p.get('district'),'해운대구');
  return Response.json({hospitals:Array.from({length:8},(_,i)=>({id:String(i),name:'병원'})),total:30});
 });
 assert.equal(r.hospitals.length,5);assert.equal(r.total,30);assert.equal(r.hasMore,true);
 assert.equal(r.region,'부산광역시');assert.equal(r.district,'해운대구');assert.match(r.scope,/해운대구/);
});
test('pharmacy and AED use the facilities API and preserve real detail fields',async()=>{
 for(const target of ['pharmacy','aed']){
  const r=await findChatHospitals({target,region:'서울특별시'},async url=>{
   const u=new URL(url,'https://example.com');assert.equal(u.pathname,'/api/facilities');assert.equal(u.searchParams.get('kind'),target);
   return Response.json({facilities:[{id:'one',name:'시설',place:'1층',phone:'02-123-4567',lat:null,lon:null}],total:1});
  });
  assert.equal(r.hospitals[0].place,'1층');assert.equal(r.hospitals[0].phone,'02-123-4567');
 }
});
test('aborted search cannot return a late response and invalid districts are rejected',async()=>{
 const c=new AbortController();c.abort();let called=false;
 await assert.rejects(findChatHospitals({target:'internal',region:'서울특별시',signal:c.signal},async()=>{called=true;return Response.json({hospitals:[]})}),{name:'AbortError'});
 assert.equal(called,false);
 await assert.rejects(findChatHospitals({target:'internal',region:'서울특별시',district:'x'.repeat(40)}));
});

import {locateNearby} from '../lib/geo.mjs';
test('canceling assistant location search releases GPS watcher and ignores late fixes',async()=>{
 const c=new AbortController();let callback;const stopped=[];
 const result=locateNearby({watchPosition:cb=>{callback=cb;return 42},clearWatch:id=>stopped.push(id)},15000,c.signal);
 c.abort();await assert.rejects(result,{name:'AbortError'});assert.deepEqual(stopped,[42]);
 callback({coords:{latitude:37.5,longitude:127,accuracy:10}});
 const early=new AbortController();early.abort();
 await assert.rejects(locateNearby({watchPosition:()=>assert.fail('GPS should not start')},15000,early.signal),{name:'AbortError'});
});
