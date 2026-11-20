import test from 'node:test';
import assert from 'node:assert/strict';
import {conversationSearch} from '../lib/assistant-actions.mjs';
import {navigationGuidance} from '../lib/assistant-guidance.mjs';
const guide=text=>navigationGuidance(conversationSearch([{role:'user',content:text}]));
test('symptom guidance gives manual search steps and a navigation-only action',()=>{
 const r=guide('배가 좀 아픈데 병원좀찾아줘');
 assert.match(r.text,/내과/);assert.match(r.text,/시·도/);assert.match(r.text,/조회하기/);
 assert.equal(r.actions[0].context.target,'internal');assert.equal(r.actions[0].context.guideOnly,true);
 assert.equal(r.actions[0].context.point,undefined);assert.equal(r.actions[0].context.region,'all');
});
test('named region preselects valid filters but never starts searching; ambiguous region is left for the page',()=>{
 const named=guide('부산 해운대구 내과 찾아줘').actions[0].context;
 assert.equal(named.region,'부산광역시');assert.equal(named.district,'해운대구');assert.equal(named.guideOnly,true);
 const unknown=guide('런던 치과 찾아줘');assert.equal(unknown.actions[0].context.region,'all');assert.match(unknown.text,/직접/);
});
test('urgent guidance keeps 119 first; pharmacy and AED open their existing pages',()=>{
 const urgent=guide('가슴이 답답해');assert.equal(urgent.urgent,true);assert.match(urgent.text,/119/);assert.equal(urgent.actions[0].context.target,'er');
 for(const target of ['약국','AED']){const r=guide('근처 '+target+' 찾아줘');assert.equal(r.actions.length,1);assert.equal(r.actions[0].context.point,undefined);assert.match(r.text,/시·도/);}
});
test('unclear symptoms offer department pages and explanations do not trigger navigation',()=>{
 const r=guide('몸이 아파');assert.ok(r.actions.length>1);assert.ok(r.actions.every(x=>x.context.guideOnly));
 assert.equal(guide('내과가 뭐야'),null);
});
