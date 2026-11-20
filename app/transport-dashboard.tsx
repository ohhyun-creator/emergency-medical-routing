'use client';
import {useState} from 'react';
import LegacyTransport from './transport-legacy';
import CrewTransport from './crew-transport';

export default function TransportDashboard(){
 const [legacy,setLegacy]=useState(false);
 return <><div className="crew-mode-switch"><div><strong>구급차 경로</strong><span>사용할 화면을 선택하세요.</span></div><div role="group" aria-label="경로 화면 선택"><button className="outline" aria-pressed={!legacy} onClick={()=>setLegacy(false)}>대원 이송 지원</button><button className="outline" aria-pressed={legacy} onClick={()=>setLegacy(true)}>기존 경로 화면</button></div></div>{legacy?<LegacyTransport/>:<CrewTransport/>}</>;
}
