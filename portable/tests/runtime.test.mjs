import test,{before,after} from 'node:test';
import assert from 'node:assert/strict';
import {Store,queryKey} from '../server/store.mjs';
import {createHandler} from '../server/handler.mjs';
const url=process.env.TEST_DATABASE_URL;
if(!url)throw Error('TEST_DATABASE_URL is required; use the disposable test database.');
let db;
before(async()=>{db=new Store(url);await db.migrate();await db.pool.query('TRUNCATE query_snapshots, collection_runs, institutions RESTART IDENTITY CASCADE');});
after(async()=>db?.close());
const req=(path,options)=>new Request('http://localhost:3000'+path,options);
const hospital={id:'TEST001',name:'[시연] 검증기관',address:null,phone:null,lat:37.5,lon:127,er:null,updated:null};
test('SQL roundtrip preserves unknown and separates modes and expired results',async()=>{
 const key=queryKey(req('/api/hospitals?region=all'));const data={hospitals:[hospital],checked:'2026-01-01T00:00:00Z'};
 await db.write({mode:'demo',key,kind:'er',data,ttl:30,raw:[]});
 assert.equal((await db.read('demo',key)).data.hospitals[0].er,null);assert.equal(await db.read('live',key),null);
 const other=new Store(url);assert.equal((await other.read('demo',key)).data.hospitals[0].name,hospital.name);await other.close();
 await db.pool.query("UPDATE query_snapshots SET expires_at=now()-interval '1 second'");assert.equal(await db.read('demo',key),null);
});
test('shared hospital ID merges metadata but preserves separate observation histories',async()=>{
 await db.write({mode:'demo',key:'merge1',kind:'er',data:{hospitals:[{...hospital,address:'서울특별시 시연구'}]},ttl:30,raw:[]});
 await db.write({mode:'demo',key:'merge2',kind:'clinic',data:{hospitals:[hospital]},ttl:30,raw:[]});
 const {rows}=await db.pool.query("SELECT address FROM institutions WHERE mode='demo' AND kind='hospital' AND external_id='TEST001'");assert.equal(rows.length,1);assert.equal(rows[0].address,'서울특별시 시연구');
});
test('transaction rollback leaves neither partial records nor snapshot',async()=>{
 await assert.rejects(db.write({mode:'demo',key:'broken',kind:'er',data:{hospitals:[hospital,{id:'X',name:null}]},ttl:30,raw:[]}));
 assert.equal(await db.read('demo','broken'),null);
});
test('demo needs no keys, queries SQL, labels synthetic records and disables navigation',async()=>{
 const handle=createHandler({store:db,mode:'demo',env:{}});
 let r=await handle(req('/api/hospitals?region=all'));assert.equal(r.status,200);let data=await r.json();assert.ok(data.hospitals.every(h=>h.name.includes('[시연]')&&!h.phone&&!h.mainPhone));assert.equal(data.storage.mode,'demo');
 r=await handle(req('/api/hospitals?region=all'));assert.equal((await r.json()).storage.source,'postgres');
 assert.equal((await handle(req('/api/routes',{method:'POST',body:'{}'}))).status,503);
 assert.equal((await (await handle(req('/api/kakao-navi-config'))).json()).javascriptKey,null);
 for(const kind of ['aed','pharmacy'])assert.ok((await (await handle(req('/api/facilities?kind='+kind+'&region=all'))).json()).facilities[0].name.includes('[시연]'));
});
test('unsupported methods, inputs and missing live credentials fail explicitly',async()=>{
 const demo=createHandler({store:db,mode:'demo',env:{}});
 assert.equal((await demo(req('/api/hospitals?region=all',{method:'POST'}))).status,405);
 assert.equal((await demo(req('/api/facilities?kind=other'))).status,400);
 const live=createHandler({store:db,mode:'live',env:{}});
 assert.equal((await live(req('/api/hospitals?region=all'))).status,503);
 assert.equal((await live(req('/api/not-real'))).status,404);
 assert.throws(()=>createHandler({store:db,mode:'typo',env:{}}));
});
test('live result stored and reused; expired result never masks failure',async()=>{
 const key=queryKey(req('/api/hospitals?region=서울특별시'));let calls=0;
 const upstream=async()=>{calls++;return Response.json({hospitals:[hospital],checked:'2026-01-01T00:00:00Z'});};
 let handle=createHandler({store:db,mode:'live',env:{NEMC_SERVICE_KEY:'test'},upstream});
 assert.equal((await handle(req('/api/hospitals?region=서울특별시'))).status,200);
 let r=await handle(req('/api/hospitals?region=서울특별시'));assert.equal((await r.json()).storage.source,'postgres');assert.equal(calls,1);
 await db.pool.query('UPDATE query_snapshots SET expires_at=now()-interval \'1 second\' WHERE query_key=$1',[key]);
 handle=createHandler({store:db,mode:'live',env:{NEMC_SERVICE_KEY:'test'},upstream:async()=>Response.json({error:'upstream failed'},{status:502})});
 assert.equal((await handle(req('/api/hospitals?region=서울특별시'))).status,502);
});
test('facility and hospital query kinds cannot cross their endpoint boundary',async()=>{
 const handle=createHandler({store:db,mode:'live',env:{NEMC_SERVICE_KEY:'test'},upstream:async()=>Response.json({hospitals:[]})});
 assert.equal((await handle(req('/api/facilities?kind=er&region=all'))).status,400);
 assert.equal((await handle(req('/api/hospitals?mode=pharmacy&region=all'))).status,400);
});
test('simultaneous identical queries collect once and partial data is not fresh-cached',async()=>{
 let calls=0;const handle=createHandler({store:db,mode:'live',env:{NEMC_SERVICE_KEY:'test'},upstream:async()=>{calls++;await new Promise(r=>setTimeout(r,25));return Response.json({hospitals:[],partial:true});}});
 const path='/api/hospitals?region=부산광역시';const rs=await Promise.all([handle(req(path)),handle(req(path))]);assert.ok(rs.every(r=>r.status===200));assert.equal(calls,1);await handle(req(path));assert.equal(calls,2);
});
test('GPS and free-text queries never persist raw, results or location-derived distances',async()=>{
 const before=Number((await db.pool.query('SELECT count(*) FROM collection_runs')).rows[0].count);
 const h=createHandler({store:db,mode:'live',env:{NEMC_SERVICE_KEY:'test'},upstream:async()=>Response.json({hospitals:[{...hospital,id:'PRIVATE_QUERY',distanceKm:1.23456789}]})});
 for(const q of ['lat=37.123456&lon=127.123456','keyword=private-text']){
  const r=await h(req('/api/hospitals?mode=clinic&region=all&'+q));assert.equal(r.status,200);assert.equal((await r.json()).storage.source,'transient');
 }
 assert.equal(Number((await db.pool.query('SELECT count(*) FROM collection_runs')).rows[0].count),before);
 assert.equal((await db.pool.query("SELECT * FROM institutions WHERE external_id='PRIVATE_QUERY'")).rowCount,0);
});
test('sparse list cannot erase known weekly hours and main/emergency phones stay distinct',async()=>{
 const known={id:'DEEP1',name:'test pharmacy',phone:'02-123-4567',hours:[{day:'월요일',start:'09:00',end:'18:00'}],today:{start:'09:00',end:'18:00'}};
 await db.write({mode:'demo',key:'hours1',kind:'pharmacy',data:{facilities:[known]},ttl:30});
 await db.write({mode:'demo',key:'hours2',kind:'pharmacy',data:{facilities:[{...known,hours:[{day:'월요일',start:null,end:null}],today:{start:null,end:null}}]},ttl:30});
 const m=(await db.pool.query("SELECT metadata FROM institutions WHERE external_id='DEEP1'")).rows[0].metadata;
 assert.equal(m.hours[0].start,'09:00');assert.equal(m.today.end,'18:00');
 await db.write({mode:'demo',key:'phones',kind:'er',data:{hospitals:[{...hospital,id:'PHONE1',phone:'02-111-1111',mainPhone:'02-222-2222'}]},ttl:30});
 const row=(await db.pool.query("SELECT phone,metadata FROM institutions WHERE external_id='PHONE1'")).rows[0];assert.equal(row.phone,'02-222-2222');assert.equal(row.metadata.emergencyPhone,'02-111-1111');
});
test('synthetic fixtures cannot create map destination links',async()=>{
 const {hospitalMapLink}=await import('../../lib/geo.mjs');const h=createHandler({store:db,mode:'demo',env:{}});
 for(const path of ['/api/hospitals?region=서울특별시','/api/facilities?kind=pharmacy&region=서울특별시']){
  const d=await (await h(req(path))).json();assert.ok((d.hospitals??d.facilities).every(r=>hospitalMapLink(r)===null));
 }
});
test('overlapping collections with opposite institution order both commit',async()=>{
 const rows=Array.from({length:12},(_,i)=>({...hospital,id:'LOCK'+i}));
 await Promise.all([db.write({mode:'demo',key:'locks-a',kind:'er',data:{hospitals:rows},ttl:30}),db.write({mode:'demo',key:'locks-b',kind:'er',data:{hospitals:[...rows].reverse()},ttl:30})]);
 assert.ok(await db.read('demo','locks-a'));assert.ok(await db.read('demo','locks-b'));
});
