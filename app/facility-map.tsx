'use client';
import { useEffect, useRef, useState } from 'react';
import type { Map, LayerGroup } from 'leaflet';
import type { Point } from './dashboard-data';
import type { Facility } from './facility-dashboard';
export default function FacilityMap({items,origin,selected,onSelect}:{items:Facility[];origin?:Point;selected?:string;onSelect:(id:string)=>void}) {
 const node=useRef<HTMLDivElement>(null),map=useRef<Map|null>(null),group=useRef<LayerGroup|null>(null),choose=useRef(onSelect);
 const [lib,setLib]=useState<typeof import('leaflet')>(),[error,setError]=useState(false);
 useEffect(()=>{choose.current=onSelect},[onSelect]);
 useEffect(()=>{let disposed=false;let observer:ResizeObserver|undefined;
  import('leaflet').then(L=>{if(disposed||!node.current)return;
   const m=L.map(node.current,{minZoom:5,scrollWheelZoom:false,zoomAnimation:false}).setView([36.2,127.8],7);map.current=m;
   L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'}).on('tileerror',()=>setError(true)).on('tileload',()=>setError(false)).addTo(m);
   group.current=L.layerGroup().addTo(m);observer=new ResizeObserver(()=>{if(!disposed)m.invalidateSize({pan:false})});observer.observe(node.current);setLib(L);
  }).catch(()=>{if(!disposed)setError(true)});
  return()=>{disposed=true;observer?.disconnect();map.current?.remove();map.current=null;group.current=null};
 },[]);
 useEffect(()=>{if(!lib||!map.current||!group.current)return;const L=lib,g=group.current;g.clearLayers();const points:[number,number][]=[];
  if(origin){L.circleMarker([origin.lat,origin.lon],{radius:9,color:'#fff',weight:3,fillColor:'#245b99',fillOpacity:1}).bindTooltip('내 위치').addTo(g);points.push([origin.lat,origin.lon]);}
  items.forEach((f,i)=>{if(f.lat===null||f.lon===null)return;const text=document.createElement('div');const title=document.createElement('strong');title.textContent=f.name;text.appendChild(title);for(const value of [f.address,f.place]){if(value){const d=document.createElement('div');d.textContent=value;text.appendChild(d)}}
   const marker=L.marker([f.lat,f.lon],{title:f.name,icon:L.divIcon({className:'facility-pin'+(selected===f.id?' selected':''),html:String(i+1),iconSize:[28,28],iconAnchor:[14,14]})}).bindTooltip(text).addTo(g);marker.on('click',()=>choose.current(f.id));points.push([f.lat,f.lon]);
  });
  if(points.length)map.current.fitBounds(L.latLngBounds(points),{padding:[30,30],maxZoom:15});
  else map.current.setView([36.2,127.8],7);
 },[lib,items,origin,selected]);
 return <div className="map-shell"><div ref={node} className="facility-map" aria-label="조회된 시설 위치 지도"/>{error&&<p className="map-alert" role="status">지도 배경을 불러오지 못했습니다. 아래 주소 또는 길찾기를 이용하세요.</p>}</div>;
}
