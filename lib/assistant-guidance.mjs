import {searchTargets} from './assistant-actions.mjs';
import {regions,districtDirectory} from './regions.mjs';
// Pure page guidance: never requests GPS or hospital/facility data.
export function navigationGuidance(intent){
 if(!intent)return null;
 if(intent.action==='cancel')return {text:'안내를 취소했습니다. 다른 증상이나 원하는 진료과를 알려 주세요.',actions:[],urgent:false};
 const ids=intent.target?[intent.target]:(intent.choices??['general','internal','er']);
 const actions=ids.filter(id=>Object.hasOwn(searchTargets,id)).map(target=>{
  const region=!intent.needsRegion&&regions.includes(intent.region)?intent.region:'all';
  const validDistrict=(districtDirectory[region]??'').split(' ').map(x=>x.replaceAll('/',' ')).includes(intent.district);
  return {label:searchTargets[target].label+' 검색 화면 열기',context:{target,region,district:validDistrict?intent.district:'',guideOnly:true}};
 });
 if(!intent.target)return {text:'어느 부위가 어떻게 불편한지 조금 더 알려 주세요. 원하는 진료과가 있으면 아래 버튼으로 해당 화면을 열 수 있어요. 증상만으로 진료과나 응급 여부를 확정하지 않습니다.',actions,urgent:false};
 const selected=searchTargets[intent.target];if(!selected)return null;
 const steps=selected.mode==='clinic'
  ? `1. 아래 버튼으로 ‘주변 병·의원’ 화면을 여세요.\n2. 시·도와 시·군·구를 선택하거나 미리 선택된 지역을 확인하세요.\n3. 진료과 ‘${selected.label}’가 선택되어 있는지 확인하고 ‘조회하기’를 누르세요.\n4. 목록의 전화번호로 진료 가능 여부를 확인하고 지도·길찾기를 이용하세요.`
  :selected.mode==='er'
  ? '1. 아래 버튼으로 ‘응급실 병상’ 화면을 여세요.\n2. 시·도와 시·군·구를 선택하고 ‘조회하기’를 누르세요.\n3. 표시된 병상 수는 수용 확정이 아니므로 병원에 직접 확인하세요.'
  :`1. 아래 버튼으로 ‘전국 ${selected.label}’ 화면을 여세요.\n2. 시·도와 시·군·구를 선택하고 ‘조회하기’를 누르세요.\n3. ${selected.mode==='aed'?'설치 위치·이용시간을 확인하세요. 현장 접근과 장비 상태를 보장하지 않습니다.':'운영시간을 펼쳐 확인하고, 방문 전 전화로 실제 영업 여부를 확인하세요.'}`;
 const intro=intent.urgent?intent.note:selected.mode==='clinic'?`${selected.label}에서 상담해 볼 수 있어요. 증상만으로 적합한 진료과를 확정할 수는 없어요.`:`${selected.label} 정보는 해당 검색 화면에서 확인할 수 있어요.`;
 return {text:intro+'\n\n'+steps+(intent.needsRegion?'\n\n입력한 지역은 확인하지 못했어요. 이동한 화면에서 지역을 직접 선택해 주세요.':''),actions,urgent:!!intent.urgent};
}
