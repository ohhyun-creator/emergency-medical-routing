import test from 'node:test';
import assert from 'node:assert/strict';
import {build} from 'esbuild';
import {mkdir,rm} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import React,{act} from 'react';
import TestRenderer from 'react-test-renderer';
test('failed automatic refresh clears previously positive hospital cards',async()=>{
 const dir=new URL('../.test-build/',import.meta.url);await mkdir(dir,{recursive:true});
 await build({entryPoints:[fileURLToPath(new URL('../../app/dashboard.tsx',import.meta.url))],outfile:fileURLToPath(new URL('dashboard.mjs',dir)),bundle:true,platform:'node',format:'esm',banner:{js:"import {createRequire} from 'node:module'; const require=createRequire(import.meta.url);"},external:['react','react-dom','react/jsx-runtime'],logLevel:'silent'});
 const Dashboard=(await import(new URL('dashboard.mjs',dir))).default;
 const original={fetch:globalThis.fetch,setInterval:globalThis.setInterval,clearInterval:globalThis.clearInterval,document:globalThis.document};
 globalThis.IS_REACT_ACT_ENVIRONMENT=true;globalThis.document={hidden:false};const timers=new Map();let id=0;globalThis.setInterval=(f,ms)=>{timers.set(++id,{f,ms});return id;};globalThis.clearInterval=id=>timers.delete(id);
 let failed=false;globalThis.fetch=async path=>String(path).startsWith('/api/assistant')?Response.json({available:false}):failed?Response.json({error:'조회 실패'},{status:502}):Response.json({hospitals:[{id:'TEST',name:'Positive Hospital',type:null,address:null,phone:null,mainPhone:null,lat:null,lon:null,er:2,standard:null,icu:null,or:null,updated:'20261120190000'}],total:1});
 let tree;
 try{
  await act(async()=>{tree=TestRenderer.create(React.createElement(Dashboard));});assert.match(JSON.stringify(tree.toJSON()),/Positive Hospital/);
  const toggle=tree.root.findAllByType('input').find(x=>x.props.type==='checkbox');await act(async()=>toggle.props.onChange({target:{checked:true}}));
  failed=true;await act(async()=>{[...timers.values()].find(x=>x.ms===60000).f();});assert.doesNotMatch(JSON.stringify(tree.toJSON()),/Positive Hospital/);
 }finally{if(tree)await act(async()=>tree.unmount());Object.assign(globalThis,original);await rm(dir,{recursive:true,force:true});}
});
