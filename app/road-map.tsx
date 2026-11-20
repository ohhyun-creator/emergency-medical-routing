'use client';

import { useEffect, useRef, useState } from 'react';
import type { Map, LayerGroup, LeafletMouseEvent } from 'leaflet';
import { formatUpdated, type Point } from './dashboard-data';

export type Route = { id: string; name: string; seconds: number; meters: number; line: [number, number][] };
export type Target = Point & {
  id: string; name: string; distanceKm?: number;
  info?: { address: string | null; phone: string | null; er: number | null; icu: number | null; or: number | null; updated: string | null; recent: boolean };
};

export default function RoadMap({ origin, targets, route, onPick, onChoose, selectedId, followOrigin }: {
  origin?: Point; targets: Target[]; route?: Route; onPick: (point: Point) => void; onChoose: (target: Target) => void; selectedId?: string; followOrigin?: boolean;
}) {
  const node = useRef<HTMLDivElement>(null);
  const map = useRef<Map | null>(null);
  const layers = useRef<LayerGroup | null>(null);
  const pick = useRef(onPick);
  const choose = useRef(onChoose);
  const [leaflet, setLeaflet] = useState<typeof import('leaflet')>();
  const [mapError, setMapError] = useState(false);
  const viewKey = useRef('');
  useEffect(() => { pick.current = onPick; choose.current = onChoose; }, [onPick, onChoose]);

  useEffect(() => {
    let disposed = false;
    let observer: ResizeObserver | undefined;
    import('leaflet').then(L => {
      if (disposed || !node.current) return;
      // Leaflet 1.9's delayed zoom completion can run after remove() when the
      // user switches workspaces mid-animation. Immediate zooms have no such timer.
      const instance = L.map(node.current, { minZoom: 5, scrollWheelZoom: false, zoomAnimation: false }).setView([36.2, 127.8], 7);
      map.current = instance;
      L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        maxZoom: 19,
      }).on('tileerror', () => setMapError(true)).on('tileload', () => setMapError(false)).addTo(instance);
      layers.current = L.layerGroup().addTo(instance);
      instance.on('click', (event: LeafletMouseEvent) => pick.current({ lat: event.latlng.lat, lon: event.latlng.lng }));
      observer = new ResizeObserver(() => { if (!disposed) instance.invalidateSize({ pan: false }); });
      observer.observe(node.current);
      setLeaflet(L);
    }).catch(() => { if (!disposed) setMapError(true); });
    return () => {
      disposed = true;
      observer?.disconnect();
      map.current?.remove();
      map.current = null;
      layers.current = null;
    };
  }, []);

  useEffect(() => {
    const L = leaflet;
    const group = layers.current;
    const instance = map.current;
    if (!L || !group || !instance) return;
    group.clearLayers();
    const points: [number, number][] = [];
    if (route) {
      L.polyline(route.line, { color: '#087d6a', weight: 6 }).addTo(group);
      points.push(...route.line);
    }
    function marker(point: Point, label: string, color: string, target?: Target) {
      const text = document.createElement('div');
      const title = document.createElement('strong');
      title.textContent = label;
      text.appendChild(title);
      const info = target?.info;
      if (info) {
        for (const value of [info.address, info.phone && '응급실 전화 ' + info.phone,
          '일반 응급실 ' + (info.er ?? '미확인') + ' · 중환자실 ' + (info.icu ?? '미확인') + ' · 수술실 ' + (info.or ?? '미확인'),
          '병상 입력 ' + formatUpdated(info.updated) + (info.updated && !info.recent ? ' · 이전 입력' : ''),
          '직선거리 ' + target.distanceKm?.toFixed(1) + 'km · 클릭하여 경로 조회']) {
          if (!value) continue;
          const line = document.createElement('div');
          line.textContent = value;
          text.appendChild(line);
        }
      }
      points.push([point.lat, point.lon]);
      const pin = L!.circleMarker([point.lat, point.lon], { radius: selectedId && target?.id === selectedId ? 12 : 8,
        color: '#fff', weight: 2, fillColor: color, fillOpacity: 1, bubblingMouseEvents: false }).bindTooltip(text).addTo(group!);
      if (target?.info) pin.on('click', () => choose.current(target));
    }
    if (origin) marker(origin, '출발지', '#107c69');
    for (const target of targets) marker(target, target.name, target.info?.recent && (target.info.er ?? 0) > 0 ? '#bc4b39' : '#685b78', target);
    const nextKey = route ? 'route:' + route.id : targets.length ? targets.map(target => target.id).join(',') : origin ? origin.lat.toFixed(4) + ',' + origin.lon.toFixed(4) : '';
    if (followOrigin === undefined || viewKey.current !== nextKey) {
      if (route) instance.fitBounds(L.latLngBounds(route.line), { padding: [38, 38], maxZoom: 16 });
      else if (points.length === 1) instance.setView(points[0], 12);
      else if (points.length > 1) instance.fitBounds(L.latLngBounds(points), { padding: [38, 38], maxZoom: 14 });
    } else if (followOrigin && origin) instance.panTo([origin.lat, origin.lon], { animate: false });
    viewKey.current = nextKey;
  }, [leaflet, origin, targets, route, selectedId, followOrigin]);

  return <div className="map-shell"><div ref={node} className="road-map" aria-label="대한민국 실제 도로 지도"/>{mapError && <div className="map-alert" role="status">지도 타일 연결을 확인하고 있습니다.</div>}</div>;
}
