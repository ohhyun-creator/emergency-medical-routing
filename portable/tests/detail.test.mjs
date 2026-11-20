import test from 'node:test';
import assert from 'node:assert/strict';
import {nemcResponse} from '../../lib/nemc.mjs';
const originalFetch=globalThis.fetch;
test('a failed capability subrequest is exposed as partial, not complete detail',async()=>{
 globalThis.fetch=async url=>String(url).includes('getEgytBassInfoInqire')?new Response('<response><resultCode>00</resultCode><totalCount>1</totalCount><items><item><dgidIdName>내과</dgidIdName></item></items></response>'):new Response('unavailable',{status:503});
 try{const r=await nemcResponse(new Request('http://localhost/api/hospitals?mode=detail&region=서울특별시&hpid=A1234567'),'test');assert.equal(r.status,200);const d=await r.json();assert.equal(d.partial,true);assert.deepEqual(d.departments,['내과']);}finally{globalThis.fetch=originalFetch;}
});
test('failed basic detail without a requested regional capability is an error',async()=>{
 globalThis.fetch=async()=>new Response('unavailable',{status:503});
 try{const r=await nemcResponse(new Request('http://localhost/api/hospitals?mode=detail&region=all&hpid=A7654321'),'test');assert.equal(r.status,502);}finally{globalThis.fetch=originalFetch;}
});
