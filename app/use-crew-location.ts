'use client';
import {useCallback,useEffect,useRef,useState} from 'react';
import {nativeRuntime} from '../lib/native-runtime';
import {koreaPoint} from '../lib/geo.mjs';
import type {LocatedPoint} from './dashboard-data';

export default function useCrewLocation(onPosition:(point:LocatedPoint)=>void){
 const [enabled,setEnabled]=useState(false);
 const [error,setError]=useState('');
 const [fix,setFix]=useState<{accuracy:number;at:number}>();
 const callback=useRef(onPosition);callback.current=onPosition;
 const generation=useRef(0);
 const nativeStop=useRef<(()=>void)|undefined>(undefined);
 const watch=useRef<number|undefined>(undefined);
 const stop=useCallback(()=>{generation.current++;nativeStop.current?.();nativeStop.current=undefined;if(watch.current!==undefined)navigator.geolocation?.clearWatch(watch.current);watch.current=undefined;setEnabled(false);},[]);
 useEffect(()=>{
  if(!enabled)return;
  if(!nativeRuntime()&&(!window.isSecureContext||!navigator.geolocation)){setError('현재 위치를 사용할 수 없습니다. 지도에서 출발지를 지정해 주세요.');setEnabled(false);return;}
  const sequence=++generation.current;setError('');
  const success:PositionCallback=({coords})=>{
   if(sequence!==generation.current)return;
   const {latitude:lat,longitude:lon,accuracy}=coords;
   if(!koreaPoint(lat,lon)){setError('대한민국 내 위치에서 사용할 수 있습니다.');return;}
   if(!Number.isFinite(accuracy)||accuracy<=0||accuracy>100){setError('위치 오차가 커서 마지막 정확한 위치를 유지합니다.');return;}
   setError('');setFix({accuracy,at:Date.now()});callback.current({lat,lon,accuracy});
  };
  const failure:PositionErrorCallback=failure=>{
   if(sequence!==generation.current)return;
   setError(nativeRuntime()&&failure.message?failure.message:failure.code===1?'위치 권한이 거부되었습니다. 지도에서 출발지를 지정할 수 있습니다.':'위치를 갱신하지 못했습니다. 마지막 위치를 유지합니다.');
   if(failure.code===1)stop();
  };
  const native=nativeRuntime();
  if(native)nativeStop.current=native.watchCrew(success,failure);
  else watch.current=navigator.geolocation.watchPosition(success,failure,{enableHighAccuracy:true,maximumAge:0,timeout:15000});
  return ()=>{generation.current++;nativeStop.current?.();nativeStop.current=undefined;if(watch.current!==undefined)navigator.geolocation.clearWatch(watch.current);watch.current=undefined;};
 },[enabled,stop]);
 return {enabled,error,fix,start:()=>{setError('');setEnabled(true);},stop};
}
