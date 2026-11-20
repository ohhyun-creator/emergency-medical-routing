import React,{useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import Dashboard from '../../app/dashboard';
import NavigationHandoff from '../../app/navigate/page';
import '../../app/globals.css';
import 'leaflet/dist/leaflet.css';
function PortableApp(){
 const [status,setStatus]=useState<{mode:string;notice:string}>(),[error,setError]=useState('');
 useEffect(()=>{const c=new AbortController();fetch('/api/status',{signal:c.signal}).then(async r=>{if(!r.ok)throw Error();return r.json() as Promise<{mode:string;notice:string}>}).then(setStatus).catch(()=>{if(!c.signal.aborted)setError('서버·DB 연결을 확인한 후 새로고침해 주세요.');});return()=>c.abort();},[]);
 // Demo cannot accidentally call a real telephone number or navigate to a synthetic address.
 function protect(event:React.MouseEvent){const a=(event.target as Element).closest('a[href]') as HTMLAnchorElement|null;if(status?.mode==='demo'&&a&&(/^(tel:|https?:)/.test(a.href))){event.preventDefault();event.stopPropagation();window.alert('시연 모드에서는 전화·외부 이동을 실행하지 않습니다.');}}
 return <div onClickCapture={protect}><div role="status" style={{padding:'12px 20px',background:status?.mode==='demo'?'#fff0bf':'#e9f3ee',color:'#24352f',borderBottom:'1px solid #cbd5d0',fontSize:14,fontWeight:700}}>{error||status?.notice||'서버·데이터 모드를 확인하고 있습니다…'}{status?.mode==='demo'&&' · 서울특별시 종로구로 검색 · 경로/GPS/전화/내비 시연 제외'}</div>{status&&(window.location.pathname==='/navigate'?(status.mode==='demo'?<p>시연 모드에서는 내비 연결을 제공하지 않습니다.</p>:<NavigationHandoff/>):<Dashboard/>)}</div>;
}
createRoot(document.getElementById('root')!).render(<PortableApp/>);
