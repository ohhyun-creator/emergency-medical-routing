import type {Position} from './types';
export function locate(gps:Geolocation|undefined=navigator.geolocation):Promise<Position & {location_context:{source:'browser_geolocation';accuracy_m:number;position_age_seconds:number}}> {
 return new Promise((resolve,reject)=>{
  if(!gps){reject(new Error('위치 기능을 사용할 수 없습니다. 대체 지역을 선택해주세요.'));return;}
  gps.getCurrentPosition(position=>{
   const {latitude,longitude,accuracy}=position.coords;
   const age=Math.max(0,(Date.now()-position.timestamp)/1000);
   if(!Number.isFinite(accuracy)||accuracy>500){reject(new Error('위치 정확도가 부족합니다. 다시 시도하거나 지역을 선택해주세요.'));return;}
   if(!Number.isFinite(age)||age>120){reject(new Error('오래된 위치입니다. 다시 수신하거나 지역을 선택해주세요.'));return;}
   resolve({latitude,longitude,location_context:{source:'browser_geolocation',accuracy_m:accuracy,position_age_seconds:age}});
  },error=>reject(new Error(error.code===1?'위치 권한이 거부되었습니다. 대체 지역을 선택해주세요.':error.code===3?'위치 수신 시간이 초과됐습니다. 대체 지역을 선택해주세요.':'위치를 받지 못했습니다. 대체 지역을 선택해주세요.')),
  {enableHighAccuracy:true,timeout:10000,maximumAge:0});
 });
}
