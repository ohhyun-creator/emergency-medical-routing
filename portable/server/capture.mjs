import {AsyncLocalStorage} from 'node:async_hooks';
const context=new AsyncLocalStorage();
const originalFetch=globalThis.fetch;let installed=false;
function utf8Prefix(text,max){const bytes=Buffer.from(text);if(bytes.length<=max)return text;let end=max;while(end>0&&(bytes[end]&0xc0)===0x80)end--;return bytes.subarray(0,end).toString('utf8');}
async function record(state,url,response){
 if(state.raw.length>=20||state.bytes>=1048576){state.omitted++;return;}
 const limit=Math.min(262144,1048576-state.bytes),reader=response.clone().body?.getReader();let bytes=0,parts=[],truncated=false;
 if(reader)while(true){const {done,value}=await reader.read();if(done)break;const take=Math.min(value.byteLength,limit-bytes);if(take){parts.push(Buffer.from(value.subarray(0,take)));bytes+=take;}if(take<value.byteLength||bytes===limit){truncated=true;void reader.cancel().catch(()=>{});break;}}
 let body=Buffer.concat(parts).toString('utf8');for(const secret of state.secrets)for(const variant of [secret,encodeURIComponent(secret)])body=body.split(variant).join('[REDACTED]');
 if(Buffer.byteLength(body)>limit){body=utf8Prefix(body,limit);truncated=true;}
 state.bytes+=Buffer.byteLength(body);state.raw.push({endpoint:url.pathname,status:response.status,body,truncated});
}
export function installCapture(){
 if(installed)return;installed=true;
 globalThis.fetch=async(input,options)=>{
  const response=await originalFetch(input,options),state=context.getStore();const url=new URL(input instanceof Request?input.url:String(input));
  if(state&&url.origin==='https://apis.data.go.kr'){
   // Serialize capture bookkeeping only; network requests still run concurrently.
   // Never persist URLs with queries, headers or request bodies.
   state.tail=state.tail.then(()=>record(state,url,response)).catch(()=>{state.omitted++;});await state.tail;
  }
  return response;
 };
}
export async function capturePublic(load,secrets=[]){const state={raw:[],bytes:0,omitted:0,tail:Promise.resolve(),secrets:secrets.filter(x=>typeof x==='string'&&x.trim()).map(x=>x.trim())};const response=await context.run(state,load);await state.tail;if(state.omitted)state.raw.push({omitted:state.omitted});return {response,raw:state.raw};}
