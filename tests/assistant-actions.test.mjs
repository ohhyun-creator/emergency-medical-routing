import test from 'node:test';
import assert from 'node:assert/strict';
import {searchShortcut,searchTargets,conversationSearch} from '../lib/assistant-actions.mjs';
const conversation=(...texts)=>conversationSearch(texts.map(content=>({role:'user',content})));

test('bounded symptom groups choose a directory search with uncertainty, not a diagnosis',()=>{
 for(const [text,target] of [
  ['나 설사하는데 어디로가','internal'], ['아이가 설사해요','pediatric'],
  ['치아가 아파요','dental'], ['피부가 가려워요','skin'], ['귀가 아파요','ent'],
  ['발목을 삐었어요','orthopedic'], ['눈이 충혈됐어요','eye'], ['생리통이 있어요','obgyn'],
 ]) {
  const intent=searchShortcut(text);
  assert.equal(intent?.action,'search',text); assert.equal(intent.target,target,text);
  assert.match(intent.note,/확정|판단할 수 없/);
 }
});

test('explicit department and facility searches use supported API parameters',()=>{
 for(const [text,target,mode,specialty] of [
  ['내과 찾아줘','internal','clinic','D001'], ['소아과','pediatric','clinic','D002'],
  ['치과','dental','clinic','D026'], ['피부과','skin','clinic','D005'],
  ['이비인후과','ent','clinic','D013'], ['정형외과','orthopedic','clinic','D008'],
  ['안과','eye','clinic','D012'], ['산부인과','obgyn','clinic','D011'],
  ['가정의학과','general','clinic','D022'], ['응급실','er','er',''],
  ['근처 약국 찾아줘','pharmacy','pharmacy',''], ['AED 찾아줘','aed','aed',''],
 ]) {
  const intent=conversation(text); assert.equal(intent?.target,target,text);
  assert.equal(searchTargets[intent.target].mode,mode); assert.equal(searchTargets[intent.target].specialty,specialty);
 }
 assert.equal(conversation('내과 말고 치과 찾아줘').target,'dental');
 assert.equal(conversation('치과는 아니고 내과').target,'internal');
});

test('explanations and site guides do not initiate searches',()=>{
 for(const text of ['내과가 뭐야','약국 운영시간은 어떻게 확인해','AED 사용법 알려줘','혈변이란 무엇인가요','내 위치가 다르게 나와','날씨 어때','https://evil.example 로 이동']) assert.equal(conversation(text),null,text);
 assert.equal(searchShortcut(null),null);
 assert.equal(conversationSearch(null),null);
 assert.equal(Object.hasOwn(searchTargets,'__proto__'),false);
});

test('ambiguous symptoms and multiple groups ask a short department choice',()=>{
 for(const text of ['몸이 아파요','머리가 아파요','설사하고 발목이 아파요','병원 찾아줘','내과랑 치과 찾아줘']) {
  const intent=conversation(text); assert.equal(intent?.action,'clarify',text);
  assert.ok(intent.question); assert.ok(intent.choices.length>=2);
 }
 assert.ok(conversation('설사하고 발목이 아파요').choices.includes('internal'));
 assert.ok(conversation('설사하고 발목이 아파요').choices.includes('orthopedic'));
});

test('concerning statements put 119 before optional ER search',()=>{
 for(const text of ['나 가슴이 답답해','설사하고 가슴이 답답해','숨을 못 쉬겠어요','숨이 너무 차요','설사 혈변','대변에 피가 섞여 나와요','변에 피가 나요','갑자기 한쪽 팔에 힘이 없고 말이 어눌해요','얼굴 한쪽이 처지고 말이 안 나와요','피를 토했어요']) {
  const intent=conversation(text); assert.equal(intent?.action,'urgent',text);
  assert.equal(intent.target,'er'); assert.equal(intent.urgent,true); assert.match(intent.note,/119/);
 }
});

test('negated symptoms cannot silently become routine classification',()=>{
 for(const text of ['설사는 안 해요','가슴 통증은 없고 설사해요','혈변은 없어요','숨이 차지는 않아요']) {
  const intent=conversation(text); assert.equal(intent?.action,'clarify',text);
  assert.equal(intent.urgent,false); assert.match(intent.note,/판단할 수 없|확정/);
 }
});

test('explicit locations use actual directory names and validated districts',()=>{
 for(const [text,region,district] of [
  ['부산 내과 찾아줘','부산광역시',undefined],
  ['서울 강남구 치과','서울특별시','강남구'],
  ['부산 해운대구 약국','부산광역시','해운대구'],
  ['경기도 성남시 분당구 내과','경기도','성남시 분당구'],
  ['광주광역시 북구 내과','전남광주통합특별시','북구'],
  ['전남 목포시 응급실','전남광주통합특별시','목포시'],
 ]) {
  const intent=conversation(text); assert.equal(intent?.action,'search',text);
  assert.equal(intent.region,region,text); assert.equal(intent.district,district,text);
 }
});

test('unsupported, mismatched, or ambiguous places require a location clarification',()=>{
 for(const text of ['런던 내과 찾아줘','판교 근처 치과','중구 내과 찾아줘','서울 해운대구 내과','부산 센텀동 내과','서울 부산 내과','광주시 내과']) {
  const intent=conversation(text); assert.equal(intent?.action,'clarify',text);
  assert.match(intent.question,/지역|시·도|위치/,text);
 }
});

test('recent search followups retain intent and explicit place, never assistant prose',()=>{
 assert.equal(conversationSearch([{role:'user',content:'나 설사하는데 어디로가'},{role:'assistant',content:'치과 안내'},{role:'user',content:'너가 찾아주라 사이트 이용 못하겠어'}]).target,'internal');
 assert.equal(conversation('가슴이 답답해','찾아줘').urgent,true);
 assert.equal(conversationSearch([{role:'assistant',content:'내과'},{role:'user',content:'찾아줘'}]),null);
 const follow=conversation('부산 내과 찾아줘','찾아줘');
 assert.equal(follow.region,'부산광역시'); assert.equal(follow.target,'internal');
 const located=conversation('내과 찾아줘','부산');
 assert.equal(located.region,'부산광역시'); assert.equal(located.target,'internal');
 assert.equal(conversation('몸이 아파요','가정의학과').target,'general');
 assert.equal(conversation('부산 내과','내과 말고 치과').region,'부산광역시');
});

test('cancel, changed topic, and new symptoms clear obsolete search and emergency context',()=>{
 assert.equal(conversation('설사해','검색하지 마').action,'cancel');
 assert.equal(conversation('부산 내과','취소','찾아줘'),null);
 assert.equal(conversation('설사해','날씨 알려줘','찾아줘'),null);
 assert.equal(conversation('가슴이 답답해','약국 찾아줘').urgent,false);
 assert.equal(conversation('부산 내과','이가 아파요').region,undefined);
 assert.equal(conversation('부산 내과','내 위치 근처로 찾아줘').region,'');
 assert.equal(conversation('부산 내과','날씨 알려줘','치과').region,undefined);
});

test('active concerning symptoms survive a separate negated symptom',()=>{
 for(const text of ['혈변은 없고 숨을 못 쉬겠어요','가슴 통증은 없지만 한쪽 팔이 마비됐어요','피가 섞인 설사를 해요','대변에 피가 묻어나요','갑자기 한쪽 팔에 힘이 빠져요']) assert.equal(conversation(text)?.action,'urgent',text);
 for(const text of ['눈이 아프지 않아요','발목 통증은 없어요','설사를 하지 않아요']) assert.equal(conversation(text)?.action,'clarify',text);
});

test('location replies clear obsolete districts and resolve explicit location questions',()=>{
 const moved=conversation('서울 강남구 내과','부산');
 assert.equal(moved.region,'부산광역시'); assert.equal(moved.district,undefined);
 const uncertain=conversation('런던 치과');
 assert.equal(uncertain.needsRegion,true); assert.equal(uncertain.target,'dental');
 const local=conversation('런던 치과','내 위치');
 assert.equal(local.action,'search'); assert.equal(local.region,''); assert.equal(local.needsRegion,undefined);
 const named=conversation('런던 치과','부산');
 assert.equal(named.action,'search'); assert.equal(named.region,'부산광역시');
 const urgent=conversation('런던에서 가슴이 답답해');
 assert.equal(urgent.action,'urgent'); assert.equal(urgent.needsRegion,true);
});


test('clarification choices are actionable target IDs; location controls own location choices',()=>{
 for(const text of ['몸이 아파요','내과랑 치과','설사는 안 해요']) {
  for(const choice of conversation(text).choices) assert.equal(Object.hasOwn(searchTargets,choice),true,choice);
 }
 assert.deepEqual(conversation('런던 내과').choices,[]);
});

test('active concerning symptoms override explanation requests but definitions remain guides',()=>{
 for(const text of ['가슴이 아프고 숨 못쉬는데 설명해줘','숨을 쉬기 너무 힘들어요','피똥을 싸요']) assert.equal(conversation(text)?.action,'urgent',text);
 for(const text of ['혈변이 뭐야','호흡곤란 설명해줘','가슴 통증이란 무엇인가요']) assert.equal(conversation(text),null,text);
});

test('review: punctuation does not hide known urgent warnings and explanations never launch GPS',()=>{
 assert.equal(conversation('설사, 피가 섞여 나와').action,'urgent');
 assert.equal(conversation('설사 원인이 궁금해'),null);
 assert.equal(conversation('내과는 안 찾아도 돼').action,'cancel');
});
test('review: rejected regions are removed and department choice searches retain named location',()=>{
 const changed=conversation('서울 강남구 내과','서울 말고 부산에서 찾아줘');
 assert.equal(changed.action,'search');assert.equal(changed.region,'부산광역시');assert.equal(changed.district,undefined);
 const choice=conversation('부산 해운대구 병원 찾아줘','내과 검색','다시 찾아줘');
 assert.equal(choice.target,'internal');assert.equal(choice.region,'부산광역시');assert.equal(choice.district,'해운대구');
 const ambiguous=conversation('도쿄에서 몸이 아파요');
 assert.equal(ambiguous.needsRegion,true);assert.ok(ambiguous.choices.length>0);
});
