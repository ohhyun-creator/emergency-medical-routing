import http from 'node:http';
import {readFile,stat} from 'node:fs/promises';
import {resolve,extname,sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {Store} from './store.mjs';
import {createHandler} from './handler.mjs';
import {installCapture} from './capture.mjs';
export function createServer({handle,staticRoot,origin,mode='live'}){
 return http.createServer(async(req,res)=>{
  try{
   if(!req.url?.startsWith('/')||req.url.startsWith('//')){res.writeHead(400).end();return;}
   const url=new URL(req.url,origin);let response;
   if(url.pathname.startsWith('/api/')){
    let size=0;const chunks=[];
    for await(const chunk of req){size+=chunk.length;if(size>16000){res.writeHead(413,{'Content-Type':'application/json'}).end('{"error":"요청이 너무 큽니다."}');return;}chunks.push(chunk);}
    const method=req.method||'GET';
    const headers=new Headers();for(const [key,value] of Object.entries(req.headers)){if(value!==undefined&&!['cf-connecting-ip','x-forwarded-for','x-real-ip'].includes(key))headers.set(key,Array.isArray(value)?value.join(','):value);}
    headers.set('cf-connecting-ip',req.socket.remoteAddress??'unknown');
    const request=new Request(url,{method,headers,...(!['GET','HEAD'].includes(method)?{body:Buffer.concat(chunks)}:{})});
    response=await handle(request);
   }else{
    if(!['GET','HEAD'].includes(req.method)){res.writeHead(405).end();return;}
    let pathname;try{pathname=decodeURIComponent(url.pathname);}catch{res.writeHead(400).end();return;}
    const root=resolve(staticRoot),file=resolve(root,'.'+pathname);
    if(file!==root&&!file.startsWith(root+sep)){res.writeHead(403).end();return;}
    const target=['/','/navigate'].includes(pathname)?resolve(root,'index.html'):file;
    try{if(!(await stat(target)).isFile())throw Error();const type={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.svg':'image/svg+xml','.png':'image/png','.woff2':'font/woff2','.ico':'image/x-icon'}[extname(target)]||'application/octet-stream';
     response=new Response(await readFile(target),{headers:{'Content-Type':type,'Cache-Control':pathname.startsWith('/assets/')?'public, max-age=31536000, immutable':'no-cache'}});
    }catch{response=new Response('Not found',{status:404});}
   }
   res.writeHead(response.status,{...Object.fromEntries(response.headers),'X-Content-Type-Options':'nosniff','Referrer-Policy':'same-origin','X-Frame-Options':'SAMEORIGIN',...(mode==='demo'?{'Permissions-Policy':'geolocation=()'}:{})});
   res.end(req.method==='HEAD'?undefined:Buffer.from(await response.arrayBuffer()));
  }catch{if(!res.headersSent)res.writeHead(500,{'Content-Type':'application/json'});res.end('{"error":"서버 요청 처리에 실패했습니다."}');}
 });
}
async function main(){
 const mode=process.env.DATA_MODE??'demo';
 if(!process.env.DATABASE_URL)throw Error('DATABASE_URL is required');
 const origin=process.env.PUBLIC_ORIGIN??'http://localhost:3000';const u=new URL(origin);
 if(!['http:','https:'].includes(u.protocol)||u.origin!==origin)throw Error('PUBLIC_ORIGIN must be an origin without trailing slash');
 const store=new Store(process.env.DATABASE_URL);await store.migrate();
 const retention=Number(process.env.RETENTION_DAYS??7);await store.prune(retention);
 installCapture();
 const handle=createHandler({store,mode,env:process.env});
 // Seed one query through exactly the same persistence path used by the UI.
 if(mode==='demo')for(const path of ['/api/hospitals?region=all','/api/facilities?kind=pharmacy&region=all','/api/facilities?kind=aed&region=all']){const r=await handle(new Request(origin+path));if(!r.ok)throw Error('Demo initialization failed');}
 const timer=setInterval(()=>store.prune(retention).catch(()=>console.error('Retention cleanup failed')),3600000);timer.unref();
 const server=createServer({handle,origin,mode,staticRoot:fileURLToPath(new URL('../dist/',import.meta.url))});
 server.requestTimeout=120000;server.headersTimeout=15000;server.listen(Number(process.env.PORT??3000),'0.0.0.0',()=>console.log('GoldenTime119 running; mode='+mode));
 let stopping=false;async function stop(){if(stopping)return;stopping=true;clearInterval(timer);server.close(async()=>{await store.close();process.exit(0);});setTimeout(()=>process.exit(1),10000).unref();}
 process.on('SIGTERM',stop);process.on('SIGINT',stop);
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url))main().catch(()=>{console.error('Startup failed. Check database connectivity, DATA_MODE, PUBLIC_ORIGIN and RETENTION_DAYS.');process.exit(1);});
