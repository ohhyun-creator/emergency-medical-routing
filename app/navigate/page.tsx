'use client';
import { useEffect, useState } from 'react';
import KakaoNaviButton from '../kakao-navi-button';
import { naviDestination } from '../../lib/kakao-navi.mjs';
export default function NavigationHandoff() {
  const [target, setTarget] = useState<{name:string;lat:number;lon:number}|null>(null);
  const [ready,setReady]=useState(false);
  useEffect(() => {
    const p = new URLSearchParams(window.location.search);
    const candidate = {name:(p.get('name')??'').slice(0,150),lat:Number(p.get('lat')),lon:Number(p.get('lon'))};
    if(naviDestination(candidate))setTarget(candidate);
    setReady(true);
  }, []);
  return <main className="frame" style={{maxWidth:560,paddingTop:32}}><div className="hospital"><h1>카카오내비 연결</h1>
    {target?<><h2>{target.name}</h2><p className="quiet">목적지 {target.lat.toFixed(6)}, {target.lon.toFixed(6)} · 병원·응급실 진입 위치를 확인하세요.</p><KakaoNaviButton destination={target}/><p className="quiet">길 안내 후 GoldenTime119 앱으로 돌아갈 수 있습니다. 이 화면에서는 병원 수용·이송 기록이 변경되지 않습니다.</p></>:<p role="status">{ready?'목적지를 확인할 수 없습니다. 앱에서 병원을 다시 선택해 주세요.':'목적지를 확인하고 있습니다.'}</p>}
  </div></main>;
}
