import { readPage } from './nemc.mjs';
import { koreaPoint, kmBetween } from './geo.mjs';

const services = {
  aed: ['AEDInfoInqireService', 'getEgytAedManageInfoInqire', 'getAedLcinfoInqire'],
  pharmacy: ['ErmctInsttInfoInqireService', 'getParmacyListInfoInqire', 'getParmacyLcinfoInqire'],
};
const days = ['월요일','화요일','수요일','목요일','금요일','토요일','일요일','공휴일'];
const prefixes = ['mon','tue','wed','thu','fri','sat','sun','hol'];
function field(xml, tag) {
  const raw = xml.match(new RegExp('<'+tag+'(?:\\s[^>]*)?>([\\s\\S]*?)</'+tag+'>','i'))?.[1]?.trim();
  if (!raw || /^(null|none|-)$/i.test(raw)) return null;
  if (raw.startsWith('<![CDATA[') && raw.endsWith(']]>')) return raw.slice(9,-3);
  return raw.replace(/&(#x[0-9a-f]+|#\d+|amp|lt|gt|quot|apos);/gi, (_,x) => {
    if(x.startsWith('#')) { const n=x[1].toLowerCase()==='x'?parseInt(x.slice(2),16):Number(x.slice(1)); return n>0&&n<=0x10ffff?String.fromCodePoint(n):''; }
    return {amp:'&',lt:'<',gt:'>',quot:'"',apos:"'"}[x.toLowerCase()];
  });
}
export function displayTime(value) {
  if (!value || !/^\d{3,4}$/.test(value)) return null;
  value=value.padStart(4,'0');
  const h=Number(value.slice(0,2)),m=Number(value.slice(2));
  return h<=24&&m<60&&(h!==24||m===0)?value.slice(0,2)+':'+value.slice(2):null;
}
export function parseFacility(row, kind) {
  const aed=kind==='aed';
  const lat=Number(field(row,'wgs84Lat')??field(row,'latitude'));
  const lon=Number(field(row,'wgs84Lon')??field(row,'longitude'));
  const located=koreaPoint(lat,lon);
  const name=field(row,aed?'org':'dutyName');
  const address=field(row,aed?'buildAddress':'dutyAddr');
  const place=aed?field(row,'buildPlace'):null;
  const id=field(row,aed?'serialSeq':'hpid')??(aed&&name?[name,address,place,lat,lon].join('|'):null);
  if(!name||!id) return null;
  return {id,name,address,place,lat:located?lat:null,lon:located?lon:null,
    phone:field(row,aed?'clerkTel':'dutyTel1'),note:aed?null:field(row,'dutyEtc'),
    model:aed?field(row,'model'):null,
    hours:days.map((day,i)=>({day,start:displayTime(field(row,aed?prefixes[i]+'SttTme':'dutyTime'+(i+1)+'s')),end:displayTime(field(row,aed?prefixes[i]+'EndTme':'dutyTime'+(i+1)+'c'))})),
    today:!aed?{start:displayTime(field(row,'startTime')),end:displayTime(field(row,'endTime'))}:null,
    sunday:aed?['Frt','Scd','Thi','Fur','Fif'].map(p=>{const v=field(row,'sun'+p+'Yon');return v==='Y'?'가능':v==='N'?'불가':'미확인';}):null,
  };
}
async function pageRequest(kind,key,params,page,size,nearby=false,detail=false) {
  const [service,list,near]=services[kind];
  const url=new URL('https://apis.data.go.kr/B552657/'+service+'/'+(detail?'getParmacyBassInfoInqire':nearby?near:list));
  url.search=new URLSearchParams({...params,serviceKey:key.trim(),pageNo:String(page),numOfRows:String(size)});
  let response;
  try { response=await fetch(url.href,{redirect:'manual',signal:AbortSignal.timeout(15000)}); } catch { throw new Error('UPSTREAM_NETWORK'); }
  const xml=await response.text();
  if(!response.ok){const code=field(xml,'returnReasonCode')??field(xml,'resultCode');throw new Error(code&&/^\d{1,3}$/.test(code)?'NEMC_CODE_'+code:'UPSTREAM_HTTP_'+response.status);}
  if(detail){
    const code=field(xml,'resultCode');
    if(!['00','0'].includes(code))throw new Error(code&&/^\d{1,3}$/.test(code)?'NEMC_CODE_'+code:'NEMC_RESPONSE');
    if(!/<\/response\s*>/i.test(xml))throw new Error('NEMC_RESPONSE');
    return {items:Array.from(xml.matchAll(/<item(?:\s[^>]*)?>([\s\S]*?)<\/item>/gi),m=>m[1])};
  }
  return readPage(xml);
}
export async function facilitiesResponse(request,key) {
  const json=(data,status=200)=>Response.json(data,{status,headers:{'Cache-Control':'no-store'}});
  if(request.method!=='GET')return json({error:'지원하지 않는 요청입니다.'},405);
  const p=new URL(request.url).searchParams,kind=p.get('kind');
  if(!Object.hasOwn(services,kind??''))return json({error:'시설 종류를 확인해 주세요.'},400);
  const region=(p.get('region')??'all').trim(),district=(p.get('district')??'').trim(),page=Number(p.get('page')??1);
  const nearby=p.has('lat')||p.has('lon');
  const point=nearby?{lat:Number(p.get('lat')),lon:Number(p.get('lon'))}:null;
  if(!Number.isInteger(page)||page<1||page>10000||(region!=='all'&&!/^[가-힣]{2,16}$/.test(region))||district.length>35||(region==='all'&&district)||(point&&(!p.get('lat')||!p.get('lon')||!koreaPoint(point.lat,point.lon))))return json({error:'지역, 페이지 또는 위치를 확인해 주세요.'},400);
  if(!key)return json({error:'서버에 공공데이터 인증키가 설정되지 않았습니다.'},503);
  try {
    if(p.get('detail')==='1'){
      const id=p.get('hpid')??'';
      if(kind!=='pharmacy'||!/^[A-Z][0-9]{7}$/.test(id))return json({error:'약국 식별자를 확인해 주세요.'},400);
      const detail=await pageRequest(kind,key,{HPID:id},1,10,false,true);
      const row=detail.items.find(row=>field(row,'hpid')===id);
      const facility=row?parseFacility(row,'pharmacy'):null;
      if(!facility)return json({error:'해당 약국의 상세 운영시간이 제공되지 않았습니다.'},404);
      return json({facility,checked:new Date().toISOString()});
    }
    const params=point?{WGS84_LAT:String(point.lat),WGS84_LON:String(point.lon)}:{...(region!=='all'?{Q0:region}:{}),...(district?{Q1:district}:{})};
    const first=await pageRequest(kind,key,params,point?1:page,point?100:20,!!point);
    if(first.total>0&&!first.items.length&&page===1)throw new Error('NEMC_RESPONSE');
    let rows=[...first.items],partial=false;
    if(point&&first.items.length){
      const needed=Math.ceil(first.total/first.items.length),limit=Math.min(needed,8);
      partial=needed>limit;
      for(let n=2;n<=limit;n+=2){
        const nums=[n,...(n+1<=limit?[n+1]:[])];
        const results=await Promise.allSettled(nums.map(i=>pageRequest(kind,key,params,i,100,true)));
        for(const r of results){if(r.status==='fulfilled'){rows.push(...r.value.items);if(!r.value.items.length)partial=true;}else partial=true;}
        if(results.some(r=>r.status==='rejected'))break;
      }
      if(rows.length<first.total)partial=true;
    }
    const seen=new Set();
    let facilities=rows.map(row=>parseFacility(row,kind)).filter(row=>row&&!seen.has(row.id)&&seen.add(row.id));
    if(point)facilities=facilities.filter(f=>koreaPoint(f.lat,f.lon)).map(f=>({...f,distanceKm:kmBetween(point,f)})).filter(f=>f.distanceKm<=5).sort((a,b)=>a.distanceKm-b.distanceKm||a.name.localeCompare(b.name,'ko'));
    return json({facilities,total:point?facilities.length:first.total,page:point?1:page,pageSize:point?facilities.length:20,partial,nearby:!!point,checked:new Date().toISOString()});
  } catch(error) {
    const reason=/^(NEMC_[A-Z0-9_]+|UPSTREAM_[A-Z0-9_]+)$/.test(error?.message)?error.message:'UPSTREAM_ERROR';
    return json({error:'공공데이터를 불러오지 못했습니다. 서비스 활용 승인 및 연결 상태를 확인한 뒤 다시 조회해 주세요.',reason},502);
  }
}
