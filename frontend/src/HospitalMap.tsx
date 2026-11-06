import {useEffect,useRef} from 'react';
import L from 'leaflet';
import type {Hospital,Position} from './types';
interface Props {hospitals:Hospital[];position:Position|null;selected:string|null;onSelect:(h:Hospital)=>void}
export default function HospitalMap({hospitals,position,selected,onSelect}:Props){
 const element=useRef<HTMLDivElement>(null);const map=useRef<L.Map|undefined>(undefined);
 useEffect(()=>{if(!element.current)return;map.current=L.map(element.current,{zoomControl:false}).setView([37.4,127.1],13);
  L.control.zoom({position:'bottomright'}).addTo(map.current);L.control.scale({imperial:false,position:'bottomleft'}).addTo(map.current);
  return()=>{map.current?.remove();map.current=undefined;};
 },[]);
 useEffect(()=>{
  const m=map.current;if(!m)return;
  const layer=L.layerGroup().addTo(m);
  const p=position||{latitude:37.4,longitude:127.1};
  // A local schematic backdrop: no tiles, third-party requests or actual road claims.
  const artwork='<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="800"><rect width="1000" height="800" fill="#eaf0e9"/><path d="M0 590 Q300 480 440 670 T1000 550" fill="none" stroke="#c4dce3" stroke-width="90"/><path d="M90 0L310 800M590 0L720 800M0 200L1000 120M0 430L1000 320M0 700L1000 750" fill="none" stroke="#fff" stroke-width="19"/><path d="M100 0L320 800M600 0L730 800M0 210L1000 130M0 440L1000 330" fill="none" stroke="#d8dfd5" stroke-width="2"/><rect x="360" y="230" width="150" height="120" rx="25" fill="#d5e6d1"/><rect x="750" y="380" width="140" height="100" rx="25" fill="#d5e6d1"/></svg>';
  L.imageOverlay('data:image/svg+xml;charset=UTF-8,'+encodeURIComponent(artwork),[[p.latitude-.02,p.longitude-.025],[p.latitude+.03,p.longitude+.025]]).addTo(layer);
  for(const h of hospitals){
   const el=document.createElement('span');el.textContent=h.rank?String(h.rank):'+';el.className='pin-content';
   const marker=L.marker([h.latitude,h.longitude],{icon:L.divIcon({html:el,className:'hospital-pin '+(h.rank?'ranked':'muted')+(h.hospital_id===selected?' selected':''),iconSize:[32,32],iconAnchor:[16,16]})});
   const label=document.createElement('span');label.textContent=h.name;
   marker.bindTooltip(label).on('click',()=>onSelect(h)).addTo(layer);
  }
  if(position){const icon=L.divIcon({className:'origin-pin',html:'<span></span>',iconSize:[20,20]});L.marker([p.latitude,p.longitude],{icon}).bindTooltip('검색 기준 위치').addTo(layer);}
  const points=hospitals.map(h=>[h.latitude,h.longitude] as L.LatLngTuple);
  points.push([p.latitude,p.longitude]);if(points.length>1)m.fitBounds(L.latLngBounds(points).pad(.35),{maxZoom:14});else m.setView([p.latitude,p.longitude],13);
  const observer=new ResizeObserver(()=>m.invalidateSize());if(element.current)observer.observe(element.current);
  return()=>{observer.disconnect();m.removeLayer(layer);};
 },[hospitals,position,selected,onSelect]);
 return <div ref={element} className="map-canvas" aria-label="가상 병원 위치 지도"/>;
}
