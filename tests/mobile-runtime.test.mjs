import { test } from 'node:test';
import assert from 'node:assert/strict';
import { nativeApiFetch, apiUrl, navigationUrl, API_ORIGIN } from '../mobile/src/api.mjs';
import { createNativeLocation } from '../mobile/src/location.mjs';
import { assistantResponse } from '../lib/assistant.mjs';
const flush = () => new Promise(resolve => setImmediate(resolve));
test('native assistant availability and conversation reach the actual hosted handler', async () => {
 const calls=[];
 const request=nativeApiFetch({request:async args=>{
  calls.push(args);
  const response=await assistantResponse(new Request(args.url,{
   method:args.method,headers:args.headers,...(args.data?{body:JSON.stringify(args.data)}:{}),
  }),{OPENAI_API_KEY:'test-only-server-key'},async(url,init)=>{
   assert.equal(url,'https://api.openai.com/v1/responses');
   assert.deepEqual(JSON.parse(init.body).input,[{role:'user',content:'약국 시간은 어디서 확인해요?'}]);
   return Response.json({status:'completed',output:[{type:'message',content:[{type:'output_text',text:'약국 운영시간을 펼쳐 확인하세요.'}]}]});
  });
  return {status:response.status,data:await response.json(),headers:Object.fromEntries(response.headers)};
 }},()=>assert.fail('Assistant must not reach the local WebView server'));
 assert.deepEqual(await (await request('/api/assistant')).json(),{available:true});
 const result=await request('/api/assistant',{method:'POST',headers:{Origin:'https://untrusted.example',Authorization:'untrusted'},body:JSON.stringify({messages:[{role:'user',content:'약국 시간은 어디서 확인해요?'}]})});
 assert.equal(result.status,200);
 assert.deepEqual(await result.json(),{answer:'약국 운영시간을 펼쳐 확인하세요.'});
 assert.equal(result.headers.get('Cache-Control'),'no-store');
 assert.equal(result.headers.get('X-Content-Type-Options'),'nosniff');
 for(const call of calls){
  assert.equal(call.url,API_ORIGIN+'/api/assistant');
  assert.equal(call.headers.Origin,'https://localhost');
  assert.equal(call.headers.Authorization,undefined);
  assert.ok(call.readTimeout>25000,'Native deadline must cover the backend model deadline');
 }
 assert.deepEqual(calls.map(x=>x.method),['GET','POST']);
});
test('native assistant preserves server failures and does not retry transport errors or timeouts',async()=>{
 const request=nativeApiFetch({request:async args=>{
  const response=await assistantResponse(new Request(args.url,{method:args.method,headers:args.headers,body:JSON.stringify(args.data)}),{});
  return {status:response.status,data:await response.json(),headers:Object.fromEntries(response.headers)};
 }},()=>assert.fail('Unexpected fallback'));
 const result=await request('/api/assistant',{method:'POST',body:JSON.stringify({messages:[{role:'user',content:'사용법'}]})});
 assert.equal(result.status,503);assert.equal((await result.json()).code,'NOT_CONFIGURED');
 for(const error of [new Error('Native network error'),new DOMException('Native request timed out','TimeoutError')]){
  let attempts=0;
  const failing=nativeApiFetch({request:async()=>{attempts++;throw error;}},()=>assert.fail('Unexpected fallback'));
  await assert.rejects(failing('/api/assistant'),e=>e===error);assert.equal(attempts,1);
 }
});
test('assistant cancellation rejects immediately and ignores a late native response',async()=>{
 let resolve;
 const controller=new AbortController();
 const request=nativeApiFetch({request:()=>new Promise(r=>resolve=r)},()=>assert.fail('Unexpected fallback'));
 const pending=request('/api/assistant',{signal:controller.signal});await flush();controller.abort();
 await assert.rejects(pending,{name:'AbortError'});resolve({status:200,data:{answer:'late'}});await flush();
 await assert.rejects(request('/api/assistant',{signal:controller.signal}),{name:'AbortError'});
});
test('facility lists, nearby searches and pharmacy hours reach the hosted API from the native app', async () => {
 const queries = [
  '/api/facilities?kind=aed&region=all&page=1',
  '/api/facilities?kind=pharmacy&lat=37.5&lon=127&page=1',
  '/api/facilities?kind=pharmacy&detail=1&hpid=C1100001',
 ];
 for (const query of queries) {
  const request = nativeApiFetch({ request: async args => {
   assert.equal(args.url, 'https://goldentime119-emergency-woh.topbull1.chatgpt.site' + query);
   assert.equal(args.method, 'GET');
   assert.equal(args.headers.Origin,undefined);
   assert.equal(args.readTimeout,20000);
   return {status: 200, data: {facilities: [{id: 'sample', name: '시설'}]}};
  }}, () => { throw new Error('Facility request incorrectly reached the local WebView server'); });
  const response = await request(query);
  assert.deepEqual(await response.json(), {facilities: [{id: 'sample', name: '시설'}]});
 }
});
test('native API transport uses only the existing HTTPS API and preserves route JSON and status', async () => {
 let call;
 const request = nativeApiFetch({ request: async args => {call=args;return {status:503,data:{error:'unavailable'}};} }, () => {throw new Error('unexpected fallback');});
 const result=await request('/api/routes',{method:'POST',body:JSON.stringify({origin:{lat:37.5,lon:127},targets:[]})});
 assert.equal(call.url,API_ORIGIN+'/api/routes');assert.deepEqual(call.data,{origin:{lat:37.5,lon:127},targets:[]});
 assert.equal(result.status,503);assert.deepEqual(await result.json(),{error:'unavailable'});
 assert.equal(apiUrl('https://another.example/api/routes'),null);assert.equal(apiUrl('/admin'),null);
});
test('aborted native API request never resolves with a late response', async () => {
 let resolve;
 const controller=new AbortController();
 const request=nativeApiFetch({request:()=>new Promise(r=>resolve=r)},()=>{});
 const response=request('/api/hospitals',{signal:controller.signal});await flush();controller.abort();
 await assert.rejects(response,{name:'AbortError'});resolve({status:200,data:{hospitals:[]}});await flush();
 await assert.rejects(request('/api/hospitals',{signal:controller.signal}),{name:'AbortError'});
});
test('navigation uses registered web domain with exact encoded destination and rejects malformed coordinates',()=>{
 const u=new URL(navigationUrl({name:'병원 & 응급실',lat:37.5,lon:127}));
 assert.equal(u.origin,API_ORIGIN);assert.equal(u.pathname,'/navigate');assert.equal(u.searchParams.get('name'),'병원 & 응급실');
 assert.equal(u.searchParams.get('lat'),'37.5');assert.equal(u.searchParams.get('lon'),'127');
 assert.throws(()=>navigationUrl({name:'병원',lat:null,lon:127}));assert.throws(()=>navigationUrl({name:'병원',lat:127,lon:37.5}));
});
test('stopping before native watcher registration removes the late watcher and ignores callbacks',async()=>{
 let resolve,callback;const removed=[],positions=[];
 const plugin={addWatcher:async(options,cb)=>{assert.ok(options.backgroundMessage);callback=cb;return new Promise(r=>resolve=r);},removeWatcher:async({id})=>removed.push(id)};
 const location=createNativeLocation(plugin);const stop=location.watchCrew(p=>positions.push(p),()=>{});await flush();stop();
 callback({latitude:37.5,longitude:127,accuracy:10,time:Date.now()});resolve('late');await flush();
 assert.deepEqual(removed,['late']);assert.deepEqual(positions,[]);
});
test('permission denial stops watcher and stale native coordinates never reach the UI',async()=>{
 let callback;const errors=[],positions=[],removed=[];
 const location=createNativeLocation({addWatcher:async(options,cb)=>{callback=cb;return 'watch';},removeWatcher:async({id})=>removed.push(id)});
 location.watchCrew(p=>positions.push(p),error=>errors.push(error));await flush();
 callback({latitude:37.5,longitude:127,accuracy:10,time:Date.now()-60000});assert.equal(positions.length,0);
 callback({latitude:37.5,longitude:127,accuracy:10,time:Date.now()});assert.equal(positions.length,1);
 callback(null,{code:'NOT_AUTHORIZED',message:'위치 권한 필요'});await flush();
 assert.equal(errors.at(-1).code,1);assert.deepEqual(removed,['watch']);
});
test('cancel during permission request never starts GPS; notification denial is surfaced',async()=>{
 let grant;let starts=0;
 const location=createNativeLocation({addWatcher:async()=>{starts++;return 'id';},removeWatcher:async()=>{}},()=>new Promise(r=>grant=r));
 const stop=location.watchCrew(()=>{},()=>{});await flush();stop();grant();await flush();assert.equal(starts,0);
 const errors=[];
 const denied=createNativeLocation({addWatcher:async()=>{starts++;},removeWatcher:async()=>{}},async()=>{throw {code:'NOT_AUTHORIZED',message:'알림 권한 필요'};});
 denied.watchCrew(()=>{},e=>errors.push(e));await flush();assert.equal(errors[0].code,1);assert.equal(starts,0);
});
test('foreground single fix removes its native watcher and returns standard position',async()=>{
 let callback;const removed=[];
 const location=createNativeLocation({addWatcher:async(options,cb)=>{assert.equal(options.backgroundMessage,undefined);callback=cb;return 'foreground';},removeWatcher:async({id})=>removed.push(id)});
 let position;location.geolocation.getCurrentPosition(p=>position=p,()=>{});await flush();
 callback({latitude:37.5,longitude:127,accuracy:10,time:Date.now()});await flush();
 assert.equal(position.coords.longitude,127);assert.deepEqual(removed,['foreground']);
});

test('failed native stop keeps the handle for retry and reports independently of stale callbacks',async()=>{
 let callback,attempts=0;const warnings=[],positions=[];
 const location=createNativeLocation({addWatcher:async(options,cb)=>{callback=cb;return 'retryable';},removeWatcher:async({id})=>{assert.equal(id,'retryable');if(++attempts===1)throw new Error('native removal failed');}},async()=>{},message=>warnings.push(message));
 const stop=location.watchCrew(p=>positions.push(p),()=>{});await flush();await stop();
 assert.equal(warnings.length,1);
 callback({latitude:37.5,longitude:127,accuracy:10,time:Date.now()});assert.equal(positions.length,0);
 assert.equal(await location.stopAll(),true);assert.equal(attempts,2);
});

test('retrying an old failed stop leaves a restarted active watcher alive',async()=>{
 let counter=0,failed=false;const callbacks=new Map(),removed=[],positions=[];
 const location=createNativeLocation({addWatcher:async(options,cb)=>{const id=String(++counter);callbacks.set(id,cb);return id;},removeWatcher:async({id})=>{removed.push(id);if(id==='1'&&!failed){failed=true;throw new Error('stop failed');}}});
 const stop=location.watchCrew(()=>{},()=>{});await flush();await stop();
 location.watchCrew(p=>positions.push(p),()=>{});await flush();
 assert.equal(await location.retryPendingStops(),true);
 callbacks.get('2')({latitude:37.5,longitude:127,accuracy:10,time:Date.now()});
 assert.equal(positions.length,1);assert.deepEqual(removed,['1','1']);
 await location.stopAll();assert.deepEqual(removed,['1','1','2']);
});
