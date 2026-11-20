import { regions, combinedRegion, districtDirectory } from './regions.mjs';

// Bounded local search intents, not a diagnosis or a validated triage system.
export const searchTargets = Object.freeze({
  er: {mode:'er', specialty:'', label:'응급실'},
  internal: {mode:'clinic', specialty:'D001', label:'내과'},
  pediatric: {mode:'clinic', specialty:'D002', label:'소아청소년과'},
  dental: {mode:'clinic', specialty:'D026', label:'치과'},
  skin: {mode:'clinic', specialty:'D005', label:'피부과'},
  ent: {mode:'clinic', specialty:'D013', label:'이비인후과'},
  orthopedic: {mode:'clinic', specialty:'D008', label:'정형외과'},
  eye: {mode:'clinic', specialty:'D012', label:'안과'},
  obgyn: {mode:'clinic', specialty:'D011', label:'산부인과'},
  general: {mode:'clinic', specialty:'D022', label:'가정의학과'},
  pharmacy: {mode:'pharmacy', specialty:'', label:'약국'},
  aed: {mode:'aed', specialty:'', label:'AED'},
});
const departments = {
  er:'응급실', internal:'내과', pediatric:'소아청소년과|소아과', dental:'치과',
  skin:'피부과', ent:'이비인후과', orthopedic:'정형외과', eye:'안과',
  obgyn:'산부인과', general:'가정의학과', pharmacy:'약국', aed:'AED|자동심장충격기|자동제세동기',
};
const departmentPattern=Object.values(departments).join('|');
const limits='증상만으로 진료과나 응급 여부를 확정할 수 없습니다. 이 안내는 일부 표현만 인식하며, 응급 여부를 판단할 수 없습니다.';
const warning='119에 먼저 연락하세요. 표현하신 증상은 응급상황일 수 있으므로 검색을 기다리지 마세요. 이 도우미는 진단하거나 응급 여부를 판단할 수 없습니다.';
const defaultChoices=['general','internal','er'];
const symptoms=[
  ['internal',/설사|소화.{0,5}(안|불편)|배.{0,4}(아프|아파|아픈)|복통|속.{0,5}(안\s*좋|불편|쓰리)|구토/],
  ['dental',/치통|(?:치아|이빨|잇몸|이가).{0,5}(아프|아파|아픈|붓|부었|통증)/],
  ['skin',/피부.{0,5}(가려|발진|두드러기)|두드러기|발진/],
  ['ent',/귀.{0,5}(아프|아파|아픈|통증)|목.{0,5}(아프|아파|아픈)|콧물|코막힘|코가\s*막/],
  ['orthopedic',/(?:발목|무릎|허리|어깨|손목).{0,8}(아프|아파|아픈|삐|통증|다쳤)/],
  ['eye',/눈.{0,5}(충혈|가려|아프|아파|아픈)/],
  ['obgyn',/생리통|생리.{0,5}(불규칙|이상)/],
];
const symptomWords=/설사|소화|복통|배|치통|치아|잇몸|피부|귀|목|발목|무릎|눈|생리|가슴|흉통|혈변|숨|호흡|의식|마비|통증|아프|아파|아픈|구토/;
const concerning=/가슴.{0,8}(답답|통증|아프|아파|아픈)|흉통|숨.{0,10}(못\s*쉬|막|너무\s*차|차요|차서|쉬.{0,6}힘들)|호흡.{0,8}(곤란|힘)|의식.{0,8}(없|잃|흐리)|쓰러|심한.{0,4}복통|피.{0,4}토|혈변|피똥|피.{0,5}섞인.{0,5}(?:설사|변)|(?:대변|변|설사).{0,6}피.{0,8}(나|섞|보|있|묻)|(?:한쪽|편측).{0,12}(마비|힘.{0,4}(?:없|빠)|처지)|말.{0,6}(어눌|안\s*나)|갑자기.{0,6}(시력|보이지)/;
const negatedSymptom=/(?:설사|혈변|흉통|가슴|숨|호흡|통증|아프|아파|아픈|눈|발목|피부|귀|치아|잇몸|생리).{0,12}(?:없|않|아니|안\s*(?:해|하|아))|(?:안\s*아프|안\s*아파)/;
const guide=/원인|궁금|차이|뭐야|뭔가요|무엇|이란|뜻|설명|사용법|이용법|어떻게\s*(?:사용|이용|확인)|운영시간.{0,10}확인|위치가.{0,6}다르|날씨/;
const cancel=/안\s*찾아도\s*(?:돼|되)|검색이?\s*필요\s*없|취소|찾지\s*마|검색.{0,5}(?:하지\s*마|그만)|그만\s*(?:찾|검색)/;
const nearby=/내\s*위치|현재\s*위치|여기\s*근처|가까운|근처|주변/;
const followup=/찾아|검색|해\s*줘|해\s*주|부탁|가까운|근처|주변|여기로/;
const regionAliases = [
  ['서울', '서울특별시'], ['부산','부산광역시'], ['대구','대구광역시'], ['인천','인천광역시'],
  ['대전','대전광역시'], ['울산','울산광역시'], ['세종','세종특별자치시'], ['경기','경기도'],
  ['강원','강원특별자치도'], ['강원도','강원특별자치도'], ['충북','충청북도'], ['충남','충청남도'],
  ['전북','전북특별자치도'], ['전라북도','전북특별자치도'], ['경북','경상북도'], ['경남','경상남도'],
  ['제주','제주특별자치도'], ['제주도','제주특별자치도'], ['전남',combinedRegion], ['전라남도',combinedRegion],
  ['광주광역시',combinedRegion], ['광주',combinedRegion],
  ...regions.map(region=>[region,region]),
].sort((a,b)=>b[0].length-a[0].length);
const boundary='(?=$|\\s|[,.!?]|에서|으로|로|의|에|쪽)';
const placePattern=name=>new RegExp(`(^|\\s)${name}${boundary}`,'g');

function location(text, explicitDepartment=false) {
  let rest=text;
  for(const [name] of regionAliases) rest=rest.replace(new RegExp(`(^|\\s)${name}(?:은|는)?\\s*(?:말고|아니고|제외하고|빼고)`,'g'),' ');
  const found=new Set();
  for(const [name,region] of regionAliases) {
    const pattern=placePattern(name);
    if(pattern.test(rest)) { found.add(region); rest=rest.replace(placePattern(name),' '); }
  }
  let region=found.size===1?[...found][0]:undefined;
  let district;
  let invalid=found.size>1;
  if(region) {
    // Longest names first so a city plus ward stays a single directory value.
    const entries=(districtDirectory[region]||'').split(' ').filter(Boolean).sort((a,b)=>b.length-a.length);
    for(const name of entries) {
      const spoken=name.replaceAll('/',' ');
      if(placePattern(spoken).test(rest)||placePattern(name).test(rest)) {
        if(district && district!==spoken) invalid=true;
        district=spoken; rest=rest.replace(placePattern(spoken),' ').replace(placePattern(name),' ');
      }
    }
  }
  // A ward alone is ambiguous. Unlisted towns/foreign places must not become GPS.
  if(/(?:^|\s)[가-힣A-Za-z]+(?:시|군|구|동|읍|면|역)(?=$|\s|에서|에|근처|주변)/.test(rest)) invalid=true;
  if(/(?:^|\s)(?!내\s|현재\s|여기\s|위치\s|가까운\s)([가-힣A-Za-z]+)\s*(?:근처|주변|에서)/.test(rest)) invalid=true;
  if(explicitDepartment) {
    const leading=rest.split(new RegExp(departmentPattern,'i'))[0].trim();
    // Recognize conversational prefixes only; an unknown prefix may be a place.
    if(leading && !/^(?:(?:나|저|저는|나는|우리|아이|아기|어린이|지금|좀|그럼|이번엔|다시|내|현재|위치|여기|근처|주변|가까운|에서|에|으로|로)\s*)+$/.test(leading) && !symptomWords.test(leading)) invalid=true;
  }
  if(invalid) return {needsRegion:true, ...(region?{region}:{}), ...(district?{district}:{})};
  if(region) return {region,...(district?{district}:{})};
  return nearby.test(text)?{region:'',district:''}:{};
}
const clarify=(choices=defaultChoices)=>({action:'clarify',urgent:false,note:limits,question:'어느 부위가 어떻게 불편한가요? 짧게 적거나 아래에서 원하는 진료과를 선택해 주세요.',choices});
function withLocation(intent, place) {
  if(place.needsRegion) return {...intent,...place,action:intent.urgent?'urgent':'clarify',question:'검색할 시·도와 시·군·구를 선택하거나 내 위치를 선택해 주세요. 입력한 지역을 정확히 확인하지 못했습니다.',choices:intent.target?[]:(intent.choices??defaultChoices)};
  return {...intent,...place};
}
function parse(text) {
  if(typeof text!=='string'||!text.trim()) return null;
  text=text.trim();
  if(cancel.test(text)) return {action:'cancel',urgent:false,note:'검색을 취소했습니다.'};
  const currentComplaint=/아프|아파|아픈|답답|못\s*쉬|힘들|나와|섞여|싸요|어눌|처지|힘.{0,4}(?:없|빠)/.test(text);
  if(guide.test(text)&&!currentComplaint) return null;
  // Exclude only department mentions explicitly rejected by the speaker.
  const requested=text.replace(new RegExp(`(?:${departmentPattern})(?:은|는|이|가)?\\s*(?:말고|아니고|아닌|제외하고|빼고)`,'gi'),' ');
  const explicit=Object.entries(departments).filter(([,pattern])=>new RegExp(pattern,'i').test(requested)).map(([key])=>key);
  const place=location(requested,explicit.length>0);
  const activeClauses=text.split(/(?<=없고|없지만|않고|않지만)|[,.;]/).filter(clause=>!negatedSymptom.test(clause));
  if(concerning.test(activeClauses.join(' '))) return withLocation({action:'urgent',target:'er',urgent:true,note:warning},place);
  if(guide.test(text)) return null;
  if(negatedSymptom.test(text)) return withLocation(clarify(),place);
  const matched=symptoms.filter(([,pattern])=>pattern.test(text)).map(([key])=>key);
  let candidates=explicit.length?explicit:matched;
  if(!explicit.length && candidates.length===1 && /아이|아기|어린이|소아/.test(text)) candidates=['pediatric'];
  if(candidates.length>1) return withLocation(clarify(candidates),place);
  if(candidates.length===1) return withLocation({action:'search',target:candidates[0],urgent:false,note:limits},place);
  if(/아파|아프|통증|어지|열이|병원|진료과|몸이/.test(text)) return withLocation(clarify(),place);
  return null;
}

export function searchShortcut(text) { return parse(text); }

// Only consecutive user intent is eligible for reuse. Assistant prose is never a command.
export function conversationSearch(messages) {
  if(!Array.isArray(messages)) return null;
  let previous=null;
  for(const message of messages) {
    if(message?.role!=='user') continue;
    const text=typeof message.content==='string'?message.content.trim():'';
    const direct=parse(text);
    if(direct?.action==='cancel') { previous=direct; continue; }
    const prior=previous?.action==='cancel'?null:previous;
    if(direct) {
      const isChoice=Object.values(departments).some(pattern=>new RegExp(`^(?:${pattern})(?:\\s*(?:검색|찾아줘))?[.!?]?$`,'i').test(text));
      const isCorrection=/말고|아니고|빼고|제외/.test(text);
      if(prior && (isChoice||isCorrection) && direct.region===undefined) {
        previous={...direct,...(prior.region!==undefined?{region:prior.region}:{}),...(prior.district?{district:prior.district}:{}),...(prior.needsRegion?{needsRegion:true}:{} )};
        if(prior.needsRegion) previous=withLocation(previous,{needsRegion:true});
      } else previous=direct;
      continue;
    }
    if(!prior||!text||guide.test(text)) { previous=null; continue; }
    const place=location(text);
    if(place.region!==undefined || place.needsRegion || followup.test(text)) {
      const retained={...prior};
      if(place.region!==undefined) delete retained.district;
      previous=withLocation(retained,place);
      // A location answer resolves only a location question, retaining the target.
      if(prior.needsRegion && !place.needsRegion && place.region!==undefined) {
        delete previous.needsRegion; delete previous.question; delete previous.choices;
        previous.action=previous.urgent?'urgent':previous.target?'search':'clarify';
        if(previous.action==='clarify') Object.assign(previous,clarify(),place);
      }
    } else previous=null;
  }
  return previous;
}
