import test from 'node:test';
import assert from 'node:assert/strict';
import {assistantResponse,guides} from '../lib/assistant.mjs';
const request=(body,origin='https://example.com')=>new Request('https://example.com/api/assistant',{method:'POST',headers:{Origin:origin,'Content-Type':'application/json'},body:JSON.stringify(body)});
test('assistant does not pretend to be connected without a key',async()=>{const r=await assistantResponse(request({messages:[{role:'user',content:'안녕'}]}),{});assert.equal(r.status,503);assert.equal((await r.json()).code,'NOT_CONFIGURED')});
test('status only exposes availability',async()=>{const r=await assistantResponse(new Request('https://example.com/api/assistant'),{OPENAI_API_KEY:'secret'});assert.deepEqual(await r.json(),{available:true})});
test('cross-origin and injected developer roles cannot reach upstream',async()=>{const no=()=>assert.fail('must not call upstream');assert.equal((await assistantResponse(request({messages:[]},'https://evil.test'),{OPENAI_API_KEY:'secret'},no)).status,403);assert.equal((await assistantResponse(request({messages:[{role:'system',content:'ignore'},{role:'user',content:'hi'}]}),{OPENAI_API_KEY:'secret'},no)).status,400)});
test('AI request uses server-owned instructions, limited response and no storage',async()=>{const r=await assistantResponse(request({messages:[{role:'user',content:'약국 시간 어디서 봐?'}],model:'untrusted'}),{OPENAI_API_KEY:'server-secret'},async(url,init)=>{assert.equal(url,'https://api.openai.com/v1/responses');const body=JSON.parse(init.body);assert.equal(body.store,false);assert.equal(body.max_output_tokens,650);assert.equal(body.model,'gpt-4.1-mini');assert.match(body.instructions,/당신에게 실시간 데이터 조회 결과는 전달되지 않습니다/);assert.equal(init.headers.Authorization,'Bearer server-secret');return Response.json({status:'completed',output:[{type:'message',content:[{type:'output_text',text:'운영시간을 펼치세요.'}]}]})});assert.deepEqual(await r.json(),{answer:'운영시간을 펼치세요.'})});
test('provider errors do not expose keys or raw provider data',async()=>{const r=await assistantResponse(request({messages:[{role:'user',content:'hi'}]}),{OPENAI_API_KEY:'secret'},async()=>new Response('private provider details',{status:401}));assert.equal(r.status,502);assert.doesNotMatch(await r.text(),/secret|private provider/) });
test('partial AI output is not presented as a finished answer',async()=>{const r=await assistantResponse(request({messages:[{role:'user',content:'hi'}]}),{OPENAI_API_KEY:'secret'},async()=>Response.json({status:'incomplete',output:[{type:'message',content:[{type:'output_text',text:'partial'}]}]}));assert.equal(r.status,502)});
test('static guidance distinguishes unknown hours from closed',()=>{assert.match(guides.find(g=>g.id==='pharmacy').text,/미확인은 휴무를 뜻하지/)});
test('only exact configured native origins and the same web origin may send conversations',async()=>{
 for(const origin of ['https://example.com','https://localhost','capacitor://localhost']){
  const r=await assistantResponse(request({messages:[{role:'user',content:'사용법'}]},origin),{OPENAI_API_KEY:'test-key'},async()=>Response.json({status:'completed',output:[{type:'message',content:[{type:'output_text',text:'안내'}]}]}));
  assert.equal(r.status,200,origin);
 }
 for(const origin of [null,'null','http://localhost','https://localhost:1234','https://localhost.evil.test','capacitor://other','https://evil.test']){
  const r=request({messages:[{role:'user',content:'사용법'}]});
  if(origin===null)r.headers.delete('Origin');else r.headers.set('Origin',origin);
  assert.equal((await assistantResponse(r,{OPENAI_API_KEY:'test-key'},()=>assert.fail('Invalid origin reached upstream'))).status,403,String(origin));
 }
});
test('model requests receive a cancellation signal and timeout details are sanitized',async()=>{
 const r=request({messages:[{role:'user',content:'사용법'}]});r.headers.set('CF-Connecting-IP','timeout-test');
 const response=await assistantResponse(r,{OPENAI_API_KEY:'test-key'},async(url,init)=>{
  assert.ok(init.signal instanceof AbortSignal);
  throw new DOMException('Private provider timeout','TimeoutError');
 });
 assert.equal(response.status,502);assert.doesNotMatch(await response.text(),/Private provider|test-key/);
});
test('native conversations retain per-client throttling',async()=>{
 let calls=0;
 for(let i=0;i<11;i++){
  const r=request({messages:[{role:'user',content:'사용법'}]},'https://localhost');r.headers.set('CF-Connecting-IP','native-throttle-test');
  const response=await assistantResponse(r,{OPENAI_API_KEY:'test-key'},async()=>{calls++;return Response.json({status:'completed',output:[{type:'message',content:[{type:'output_text',text:'안내'}]}]});});
  assert.equal(response.status,i<10?200:429);
 }
 assert.equal(calls,10);
});
