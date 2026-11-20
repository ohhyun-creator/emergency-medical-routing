'use client';
import {useEffect,useRef,useState,type PointerEvent} from 'react';
import {MessageCircle,X,Send,GripHorizontal,RotateCcw} from 'lucide-react';
import {conversationSearch} from '../lib/assistant-actions.mjs';
import {navigationGuidance} from '../lib/assistant-guidance.mjs';
import type {AssistantContext} from './assistant-context';
import {guides} from '../lib/assistant.mjs';
type Guidance={text:string;urgent:boolean;actions:{label:string;context:AssistantContext}[]};
type Message={role:'user'|'assistant';content:string;guidance?:Guidance};
export default function SiteAssistant({onSearch}:{onSearch:(context:AssistantContext)=>void}){
 const [open,setOpen]=useState(false),[available,setAvailable]=useState<boolean|null>(null);
 const [messages,setMessages]=useState<Message[]>([]),[input,setInput]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const [position,setPosition]=useState({x:16,y:100});
 const panel=useRef<HTMLDivElement>(null),log=useRef<HTMLDivElement>(null),launcher=useRef<HTMLButtonElement>(null),close=useRef<HTMLButtonElement>(null);
 const drag=useRef<{x:number;y:number;px:number;py:number}|null>(null),pending=useRef<AbortController|null>(null);
 useEffect(()=>{const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),10000);
  fetch('/api/assistant',{signal:controller.signal}).then(r=>r.ok?r.json():Promise.reject()).then(x=>setAvailable(!!x&&typeof x==='object'&&'available' in x&&x.available===true)).catch(()=>setAvailable(false)).finally(()=>clearTimeout(timer));
  return()=>{clearTimeout(timer);controller.abort();pending.current?.abort()};
 },[]);
 function clamp(x:number,y:number){return{x:Math.max(8,Math.min(x,window.innerWidth-(panel.current?.offsetWidth||360)-8)),y:Math.max(8,Math.min(y,window.innerHeight-(panel.current?.offsetHeight||540)-8))};}
 useEffect(()=>{if(!open)return;setPosition(p=>clamp(p.x,p.y));close.current?.focus();const resize=()=>setPosition(p=>clamp(p.x,p.y));window.addEventListener('resize',resize);return()=>window.removeEventListener('resize',resize)},[open]);
 useEffect(()=>{log.current?.scrollTo({top:log.current.scrollHeight,behavior:'smooth'})},[messages,busy]);
 function cancel(){pending.current?.abort();pending.current=null;setBusy(false);}
 function hide(){cancel();setOpen(false);launcher.current?.focus()}
 function move(e:PointerEvent<HTMLDivElement>){if(drag.current)setPosition(clamp(drag.current.px+e.clientX-drag.current.x,drag.current.py+e.clientY-drag.current.y))}
 function say(content:string){setMessages(m=>[...m,{role:'assistant',content}])}
 async function send(){
  if(pending.current||!input.trim())return;
  const text=input.trim(),next:Message[]=[...messages,{role:'user',content:text}];setMessages(next);setInput('');setError('');
  const guidance=navigationGuidance(conversationSearch(next));
  if(guidance){setMessages(m=>[...m,{role:'assistant',content:guidance.text,guidance}]);return;}
  const guide=guides.find(g=>text.includes(g.title))??(/미확인|0개/.test(text)?guides.find(g=>g.id==='unknown'):null);
  if(guide){say(guide.text);return;}
  if(!available){say('AI 설명 연결은 사용할 수 없지만 검색 화면 안내는 가능합니다. “배가 아파”, “약국 찾아줘”처럼 입력하면 이용 방법과 해당 화면을 여는 버튼을 보여드려요.');return;}
  const controller=new AbortController();pending.current=controller;setBusy(true);const timer=setTimeout(()=>controller.abort(),35000);
  try{
   const r=await fetch('/api/assistant',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({messages:next.slice(-7).map(({role,content})=>({role,content:content.slice(0,1800)}))}),signal:controller.signal});
   const data=await r.json() as {error?:string;answer?:string};if(!r.ok)throw Error(data.error||'답변을 받지 못했습니다.');
   if(pending.current===controller)say(data.answer||'답변을 받지 못했습니다.');
  }catch(e){if(pending.current===controller)setError(controller.signal.aborted?'답변 시간이 초과되었습니다. 다시 시도해 주세요.':e instanceof Error?e.message:'연결을 확인해 주세요.');}
  finally{clearTimeout(timer);if(pending.current===controller){pending.current=null;setBusy(false);}}
 }
 return <>
  <button ref={launcher} className="gt-assistant-launcher" aria-expanded={open} aria-controls="gt-assistant-panel" onClick={()=>open?hide():setOpen(true)}><MessageCircle size={19}/>병원 찾기 도우미</button>
  {open&&<div ref={panel} id="gt-assistant-panel" className="gt-assistant-panel" role="dialog" aria-modal="false" aria-labelledby="gt-assistant-title" style={{left:position.x,top:position.y}} onKeyDown={e=>{if(e.key==='Escape'){e.stopPropagation();hide()}}}>
   <div className="gt-assistant-header">
    <div className="gt-assistant-drag" role="button" tabIndex={0} aria-label="채팅창 이동: 드래그하거나 방향키 사용" onPointerDown={e=>{if(e.button!==0)return;drag.current={x:e.clientX,y:e.clientY,px:position.x,py:position.y};e.currentTarget.setPointerCapture(e.pointerId)}} onPointerMove={move} onPointerUp={()=>{drag.current=null}} onPointerCancel={()=>{drag.current=null}} onKeyDown={e=>{const d:Record<string,number[]>={ArrowLeft:[-24,0],ArrowRight:[24,0],ArrowUp:[0,-24],ArrowDown:[0,24]};if(d[e.key]){e.preventDefault();setPosition(p=>clamp(p.x+d[e.key][0],p.y+d[e.key][1]))}}}><GripHorizontal size={16}/><div><strong id="gt-assistant-title">GoldenTime119 도우미</strong><small>진료과 안내 · 검색 화면 연결</small></div></div>
    <button className="gt-assistant-icon" aria-label="대화 지우기" onClick={()=>{cancel();setMessages([]);setError('')}}><RotateCcw size={16}/></button>
    <button ref={close} className="gt-assistant-icon" aria-label="도우미 닫기" onClick={hide}><X size={19}/></button>
   </div>
   <div className="gt-assistant-notice">심하거나 갑작스러운 증상은 <a href="tel:119">119</a> · 이 도우미는 진단·응급 여부를 판단하지 않습니다.</div>
   <div ref={log} className="gt-assistant-log" role="log" aria-label="도우미 대화" aria-live="polite">
    <p className="gt-assistant-intro">불편한 증상이나 찾고 싶은 시설을 알려 주세요.<br/>찾아볼 진료과와 검색 방법을 안내하고 해당 화면으로 연결해 드려요.<br/>챗봇에서는 위치나 병원 목록을 직접 조회하지 않습니다.</p>
    {available===false&&<p className="gt-assistant-state">AI 설명 연결은 사용할 수 없습니다. 아래 사용 안내와 검색 화면 연결은 계속 이용할 수 있어요.</p>}
    <details className="gt-assistant-guides"><summary>사이트 사용 안내</summary>{guides.map(g=><button disabled={busy} key={g.id} onClick={()=>{setMessages(m=>[...m,{role:'user',content:g.title},{role:'assistant',content:g.text}])}}>{g.title}</button>)}</details>
    {messages.map((m,i)=><div key={i} className={`gt-assistant-message gt-assistant-${m.role}`}><small>{m.role==='user'?'나':'사이트 도우미'}</small><p>{m.content}</p>{m.guidance&&<div className={'gt-assistant-actions'+(m.guidance.urgent?' gt-assistant-urgent':'')}>
     {m.guidance.urgent&&<a href="tel:119">119에 전화하기</a>}
     {m.guidance.actions.map(action=><button key={action.context.target} onClick={()=>{hide();onSearch(action.context)}}>{action.label}</button>)}
    </div>}</div>)}
    {busy&&<p role="status">설명을 작성하고 있습니다… <button className="outline" onClick={cancel}>취소</button></p>}
    {error&&<p className="gt-assistant-error" role="alert">{error}</p>}
   </div>
   <form className="gt-assistant-form" onSubmit={e=>{e.preventDefault();void send()}}>
    <label className="gt-assistant-label" htmlFor="gt-assistant-input">증상 또는 이용 방법</label>
    <div><textarea id="gt-assistant-input" rows={2} maxLength={2000} value={input} onChange={e=>setInput(e.target.value)} disabled={busy} placeholder="예: 배가 좀 아픈데 어디로 가면 돼?"/><button aria-label="질문 보내기" disabled={busy||!input.trim()}><Send size={18}/></button></div>
    <small>AI 설명 이용 시 질문과 최근 대화가 OpenAI로 전송됩니다. 이름·주민번호 등 개인정보는 입력하지 마세요.</small>
   </form>
  </div>}
 </>;
}
