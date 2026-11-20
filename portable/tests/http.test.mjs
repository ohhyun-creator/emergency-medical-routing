import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,writeFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createServer} from '../server/index.mjs';
test('HTTP server serves SPA, rejects traversal and large bodies, and forwards errors',async()=>{
 const dir=await mkdtemp(join(tmpdir(),'goldentime-http-'));await writeFile(join(dir,'index.html'),'<h1>test app</h1>');
 const server=createServer({staticRoot:dir,origin:'http://localhost:3000',mode:'demo',handle:async r=>Response.json({path:new URL(r.url).pathname,method:r.method,ip:r.headers.get('cf-connecting-ip')},{status:418})});
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const base='http://127.0.0.1:'+server.address().port;
 try{
  const page=await fetch(base+'/navigate?name=test');assert.equal(page.headers.get('Permissions-Policy'),'geolocation=()');assert.match(await page.text(),/test app/);
  assert.equal((await fetch(base+'/%2e%2e%2fpackage.json')).status,403);
  assert.equal((await fetch(base+'/missing.js')).status,404);
  assert.equal((await fetch(base+'/api/test',{method:'POST',body:'x'.repeat(16001)})).status,413);
  const r=await fetch(base+'/api/test',{headers:{'cf-connecting-ip':'spoofed'}});assert.equal(r.status,418);const data=await r.json();assert.equal(data.method,'GET');assert.notEqual(data.ip,'spoofed');assert.ok(data.ip.includes('127.0.0.1'));
 }finally{await new Promise(r=>server.close(r));await rm(dir,{recursive:true});}
});
