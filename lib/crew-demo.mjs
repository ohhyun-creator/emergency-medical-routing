import {kmBetween} from './geo.mjs';
export const demoOrigin={lat:37.8813,lon:127.7298};
const stamp=ms=>new Date(ms+9*3600000).toISOString().replace(/\D/g,'').slice(0,14);
export function demoHospitals(now=Date.now()){
 return [
  {id:'demo-a',name:'시연 A 응급의료센터',lat:37.894,lon:127.735,er:8,icu:2,or:1,pediatric:0},
  {id:'demo-b',name:'시연 B 응급의료센터',lat:37.864,lon:127.755,er:5,icu:null,or:2,pediatric:2},
  {id:'demo-c',name:'시연 C 응급의료기관',lat:37.876,lon:127.711,er:0,icu:0,or:0,pediatric:1},
  {id:'demo-d',name:'시연 D 응급의료기관',lat:37.908,lon:127.718,er:4,icu:1,or:1,pediatric:null},
 ].map(h=>({...h,type:'시연용 가상 기관',address:'실제 의료기관이 아닌 가상 데이터',phone:null,mainPhone:null,standard:10,
  updated:stamp(now-(h.id==='demo-d'?3600000:120000)),resources:{hvec:{value:h.er,standard:10},hvicc:{value:h.icu,standard:null},hvoc:{value:h.or,standard:null},hv28:{value:h.pediatric,standard:null}}}));
}
export function demoRoadRoutes(origin,targets){
 const base={'demo-a':900,'demo-b':480,'demo-c':720,'demo-d':1080};
 return {routes:targets.map(target=>({id:target.id,name:target.name,seconds:Math.max(60,(base[target.id]??600)-Math.round((origin.lon-demoOrigin.lon)*20000)),meters:Math.round(kmBetween(origin,target)*1500),line:[[origin.lat,origin.lon],[origin.lat,target.lon],[target.lat,target.lon]]})).sort((a,b)=>a.seconds-b.seconds),failedIds:[],checked:new Date().toISOString()};
}
