import {nemcResponse} from '../../lib/nemc.mjs';
import {facilitiesResponse} from '../../lib/facilities.mjs';
import {routeResponse} from '../../lib/routing.mjs';
import {naviConfigResponse} from '../../lib/kakao-navi.mjs';
import {assistantResponse} from '../../lib/assistant.mjs';
import {queryKey} from './store.mjs';
import {demoResponse} from './demo.mjs';
import {capturePublic} from './capture.mjs';
const json=(data,status=200)=>Response.json(data,{status,headers:{'Cache-Control':'no-store'}});
export function createHandler({store,mode,env,upstream}){
 if(!['demo','live'].includes(mode))throw Error('DATA_MODE must be demo or live');
 const active=new Map();
 async function collect(request,kind,key){
  const cached=await store.read(mode,key);
  if(cached)return json({...cached.data,storage:{source:'postgres',mode,collectedAt:cached.collected_at}});
  const load=()=>mode==='demo'?demoResponse(request):upstream?upstream(request):kind==='pharmacy'||kind==='aed'?facilitiesResponse(request,env.NEMC_SERVICE_KEY):nemcResponse(request,env.NEMC_SERVICE_KEY);
  const {response,raw}=await capturePublic(load,Object.entries(env).filter(([k])=>/KEY|TOKEN|PASSWORD/.test(k)).map(([,v])=>v));
  const data=await response.json();
  const collectedAt=await store.write({mode,key,kind,data,raw,status:response.status,ttl:data.partial?0:kind==='er'?30:kind==='detail'?60:300});
  return json({...data,storage:{source:mode==='demo'?'synthetic':'public-api',mode,collectedAt}},response.status);
 }
 return async request=>{
  const u=new URL(request.url),path=u.pathname;
  if(path==='/api/health'||path==='/api/status'){try{await store.health();return json({ok:true,mode,database:'connected',demo:mode==='demo',notice:mode==='demo'?'시연용 합성 데이터 · 실제 기관·병상 정보가 아닙니다.':'공공데이터 조회 · 실제 수용 여부는 별도 확인 필요'});}catch{return json({ok:false,error:'데이터베이스 연결을 확인하세요.'},503);}}
  if(path==='/api/kakao-navi-config')return naviConfigResponse(request,mode==='live'?env.KAKAO_JAVASCRIPT_KEY:null);
  if(path==='/api/routes')return mode==='demo'?json({error:'시연 모드에서는 실제 경로·내비 연결을 제공하지 않습니다.'},503):routeResponse(request,env.KAKAO_REST_API_KEY);
  if(path==='/api/assistant')return assistantResponse(request,mode==='demo'?{}:env);
  if(!['/api/hospitals','/api/facilities'].includes(path))return json({error:'없는 API입니다.'},404);
  if(request.method!=='GET')return json({error:'GET만 지원합니다.'},405);
  if(mode==='live'&&!env.NEMC_SERVICE_KEY)return json({error:'NEMC_SERVICE_KEY를 서버에 설정하세요.'},503);
  const kind=path==='/api/hospitals'?(u.searchParams.get('mode')??'er'):u.searchParams.get('kind');
  if(!(path==='/api/hospitals'?['er','clinic','detail']:['aed','pharmacy']).includes(kind))return json({error:'조회 종류를 확인하세요.'},400);
  // Coordinates and free text can be inferred from returned distances/echoed values.
  // Serve these queries transiently: neither normalized results nor raw bodies enter SQL.
  if(u.searchParams.has('lat')||u.searchParams.has('lon')||u.searchParams.get('keyword')?.trim()){
   try{const response=await (mode==='demo'?demoResponse(request):upstream?upstream(request):path==='/api/facilities'?facilitiesResponse(request,env.NEMC_SERVICE_KEY):nemcResponse(request,env.NEMC_SERVICE_KEY));
    return json({...await response.json(),storage:{source:'transient',mode}},response.status);
   }catch{return json({error:'일시 조회에 실패했습니다.'},502);}
  }
  const key=queryKey(request);const activeKey=mode+key;
  try{
   if(!active.has(activeKey)){const pending=collect(request,kind,key);active.set(activeKey,pending);pending.finally(()=>active.delete(activeKey)).catch(()=>{});}
   return (await active.get(activeKey)).clone();
  }catch{return json({error:'데이터 저장 또는 조회에 실패했습니다. 이전 값을 최신으로 표시하지 않습니다.'},503);}
 };
}
