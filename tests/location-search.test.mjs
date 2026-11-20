import test from 'node:test';
import assert from 'node:assert/strict';
import {createLocationSearch} from '../lib/location-search.mjs';
const flush=()=>new Promise(r=>setImmediate(r));
test('a dashboard handoff cancels pending GPS and late completion cannot replace named region',async()=>{
 let resolve,signal;const task=createLocationSearch(s=>{signal=s;return new Promise(r=>resolve=r)});
 let query={region:'all'},finished=0;
 const pending=task.run(point=>{query={point}},()=>assert.fail('cancellation is not an error'),()=>finished++);
 await flush();task.cancel();query={region:'부산광역시',district:'해운대구'};
 assert.equal(signal.aborted,true);resolve({lat:37.5,lon:127});await pending;
 assert.deepEqual(query,{region:'부산광역시',district:'해운대구'});assert.equal(finished,0);
});
test('only latest location request may update errors, point and loading state',async()=>{
 const resolvers=[];const task=createLocationSearch(()=>new Promise((resolve,reject)=>resolvers.push({resolve,reject})));
 const points=[],errors=[],finished=[];
 const a=task.run(p=>points.push(p),e=>errors.push(e),()=>finished.push('old'));
 const b=task.run(p=>points.push(p),e=>errors.push(e),()=>finished.push('new'));
 await flush();resolvers[0].reject(Error('old failure'));resolvers[1].resolve({lat:35,lon:129});await Promise.all([a,b]);
 assert.deepEqual(points,[{lat:35,lon:129}]);assert.deepEqual(errors,[]);assert.deepEqual(finished,['new']);
});
