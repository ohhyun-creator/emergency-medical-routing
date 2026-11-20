'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowUpRight, Clock3, LocateFixed, MapPin, Navigation, RadioTower, Route as RouteIcon } from 'lucide-react';
import { getLocation, isRecentBedUpdate, type Point, type Result } from './dashboard-data';
import RoadMap, { type Route, type Target } from './road-map';
import { kmBetween, koreaPoint } from '../lib/geo.mjs';

type RouteResult = { routes: Route[]; checked: string; failed: number; error?: string };

export default function TransportDashboard() {
  const [origin, setOrigin] = useState<Point>();
  const [target, setTarget] = useState<Target>();
  const [pickMode, setPickMode] = useState<'origin' | 'target'>('origin');
  const [candidateMode, setCandidateMode] = useState(false);
  const [candidateRevision, setCandidateRevision] = useState(0);
  const [candidateLoading, setCandidateLoading] = useState(false);
  const [candidateMessage, setCandidateMessage] = useState('');
  const [candidates, setCandidates] = useState<Target[]>([]);
  const [result, setResult] = useState<RouteResult>();
  const [selected, setSelected] = useState('');
  const [status, setStatus] = useState('');
  const [loading, setLoading] = useState(false);
  const [locating, setLocating] = useState(false);
  const [automatic, setAutomatic] = useState(false);
  const pending = useRef<AbortController | null>(null);
  const locationSequence = useRef(0);
  const targets = useMemo(() => candidateMode ? candidates : target ? [target] : [], [candidateMode, candidates, target]);
  const visibleChoice = candidateMode ? target && candidates.find(item => item.id === target.id) : target;
  const route = result?.routes.find(r => r.id === selected) ?? result?.routes[0];

  useEffect(() => () => { pending.current?.abort(); locationSequence.current++; }, []);

  useEffect(() => {
    if (!candidateMode || !origin) return;
    const controller = new AbortController();
    fetch('/api/hospitals?region=all', { signal: controller.signal }).then(async response => {
      const data = await response.json() as Result;
      if (!response.ok) throw new Error();
      if (controller.signal.aborted) return;
      const nearby = data.hospitals.flatMap(h => {
        if (h.lat === null || h.lon === null) return [];
        const distanceKm = kmBetween(origin, { lat: h.lat, lon: h.lon });
        return distanceKm <= 50 ? [{
          id: h.id, name: h.name, lat: h.lat, lon: h.lon, distanceKm,
          info: { address: h.address, phone: h.phone ?? h.mainPhone, er: h.er, icu: h.icu, or: h.or, updated: h.updated,
            recent: isRecentBedUpdate(h.updated) },
        }] : [];
      }).sort((a, b) => a.distanceKm - b.distanceKm).slice(0, 8);
      setCandidates(nearby);
      setCandidateMessage(!nearby.length ? '반경 50km 내에서 좌표가 등록된 응급실을 찾지 못했습니다.' :
        data.partial ? '병상 데이터 조회가 지연되어 기관 위치만 표시합니다.' : '');
    }).catch(() => {
      if (!controller.signal.aborted) setCandidateMessage('응급실 목록을 불러오지 못했습니다. 후보 새로고침을 눌러 다시 시도해 주세요.');
    }).finally(() => {
      if (!controller.signal.aborted) setCandidateLoading(false);
    });
    return () => controller.abort();
  }, [candidateMode, origin, candidateRevision]);

  function reset() {
    pending.current?.abort(); pending.current = null;
    setLoading(false); setResult(undefined); setSelected(''); setStatus(''); setAutomatic(false); setCandidates([]); setCandidateMessage(''); setCandidateLoading(false);
  }

  function changeOrigin(point: Point) {
    reset(); setOrigin(point); setTarget(undefined); setPickMode('target'); setCandidateLoading(candidateMode);
  }
  async function locate() {
    const sequence = ++locationSequence.current;
    setLocating(true); setStatus('');
    try {
      const point = await getLocation();
      if (sequence === locationSequence.current) changeOrigin(point);
    } catch (error) {
      if (sequence === locationSequence.current) setStatus((error as Error).message);
    } finally {
      if (sequence === locationSequence.current) setLocating(false);
    }
  }
  function onPick(point: Point) {
    if (!koreaPoint(point.lat, point.lon)) {
      setStatus('대한민국 범위 안의 지점을 선택해 주세요.');
      return;
    }
    if (pickMode === 'origin') {
      locationSequence.current++;
      setLocating(false);
      changeOrigin(point);
    } else if (!candidateMode) {
      reset(); setCandidateMode(false); setTarget({ ...point, id: 'manual', name: '지도에서 선택한 목적지' });
    }
  }

  async function calculate(destinations: Target[], refresh = false) {
    if (!origin || !destinations.length) return;
    if (refresh && pending.current) return;
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setLoading(true); setStatus('');
    if (!refresh) setResult(undefined);
    try {
      const response = await fetch('/api/routes', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ origin, targets: destinations }), signal: controller.signal });
      const data = await response.json() as RouteResult;
      if (!response.ok) throw new Error(data.error);
      if (controller.signal.aborted) return;
      if (!refresh) setSelected('');
      setResult(data);
    } catch (error) {
      if (!controller.signal.aborted) { setStatus((error as Error).message || '경로 조회에 실패했습니다.'); setAutomatic(false); }
    } finally {
      if (pending.current === controller) { pending.current = null; setLoading(false); }
    }
  }

  useEffect(() => {
    if (!automatic) return;
    const timer = setInterval(() => { if (!document.hidden) void calculate(visibleChoice ? [visibleChoice] : comparison, true); }, 60000);
    return () => clearInterval(timer);
    // The route input resets automatic updates whenever it changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [automatic, origin, target, candidateMode, candidates]);

  const comparison = candidates.filter(item => item.info?.recent && (item.info.er ?? 0) > 0).slice(0, 3);
  const externalTarget = visibleChoice ?? (route && targets.find(item => item.id === route.id));
  const external = origin && externalTarget && 'https://map.kakao.com/link/from/' +
    encodeURIComponent('출발지') + ',' + origin.lat + ',' + origin.lon + '/to/' +
    encodeURIComponent(externalTarget.name) + ',' + externalTarget.lat + ',' + externalTarget.lon;

  function chooseCandidate(item: Target) {
    if (!candidateMode) return;
    setTarget(item); setAutomatic(false); void calculate([item]);
  }

  function showCandidates() {
    reset(); setTarget(undefined); setCandidateMode(true);
    if (origin) setCandidateLoading(true);
    setCandidateRevision(value => value + 1);
  }

  return <section className="transport">
    <div className="transport-controls">
      <div className="hospital">
        <div className="results-title"><div><h2>이송 경로 설정</h2><p><Navigation size={14}/> 대한민국 도로 지도</p></div></div>
        <div className="waypoint"><span>01</span><div><strong>출발지</strong><small>{origin ? origin.lat.toFixed(5) + ', ' + origin.lon.toFixed(5) : '내 위치 또는 지도에서 선택'}</small></div></div>
        <div className="transport-buttons"><button className="outline" onClick={locate} disabled={locating}><LocateFixed size={16}/>{locating ? '위치 확인 중' : '내 위치'}</button><button className="outline" aria-pressed={pickMode === 'origin'} onClick={() => setPickMode('origin')}><MapPin size={16}/> 지도에서 선택</button></div>
        <div className="waypoint"><span>02</span><div><strong>목적지</strong><small>{candidateMode ? visibleChoice?.name ?? '주변 응급실 후보' : target ? target.lat.toFixed(5) + ', ' + target.lon.toFixed(5) : '지도에서 목적지 선택'}</small></div></div>
        <div className="transport-buttons"><button className="outline" aria-pressed={!candidateMode && pickMode === 'target'} onClick={() => { reset(); setTarget(undefined); setCandidateMode(false); setPickMode('target'); }}><MapPin size={16}/> 직접 지정</button>
          <button className="outline" aria-pressed={candidateMode} onClick={showCandidates}><RadioTower size={16}/> 응급실 후보</button></div>
        {candidateMode && <div className="route-candidates">
          <p className="quiet">출발지에서 50km 이내의 가까운 응급실을 최대 8곳 표시합니다. 마커에 마우스를 올리면 상세 정보, 클릭하면 경로를 조회합니다.</p>
          {!origin && <p role="status">내 위치 또는 지도에서 출발지를 먼저 지정해 주세요.</p>}
          {candidateLoading && <p role="status">주변 응급실을 찾는 중입니다.</p>}
          {candidateMessage && <p className="inline-alert" role="status">{candidateMessage}</p>}
          {origin && <button className="outline" disabled={candidateLoading} onClick={showCandidates}>후보 새로고침</button>}
          {candidates.map(item => <button className="route-row" key={item.id} aria-pressed={visibleChoice?.id === item.id} onClick={() => chooseCandidate(item)}>
            <span>{item.name}<small>일반 응급실 {item.info?.er ?? '미확인'}{item.info?.updated && !item.info.recent ? ' · 이전 입력' : ''}</small></span>
            <strong>{item.distanceKm?.toFixed(1)}km</strong>
          </button>)}
        </div>}
        <button className="primary" disabled={!origin || (candidateMode ? !visibleChoice && !comparison.length : !target) || loading} onClick={() => calculate(visibleChoice ? [visibleChoice] : comparison)}><RouteIcon size={17}/>{loading ? '경로 조회 중' : candidateMode && !visibleChoice ? '가용병상 후보 경로 비교' : '최단 시간 경로 조회'}</button>
        {result && <label className="refresh-switch"><input type="checkbox" checked={automatic} onChange={e => setAutomatic(e.target.checked)}/> 1분마다 교통 경로 갱신</label>}
        {status && <p className="inline-alert" role="status">{status}</p>}
        {external && <a className="route-external" href={external} target="_blank" rel="noreferrer">카카오맵에서 길찾기 <ArrowUpRight size={15}/></a>}
      </div>
      {result && <div className="hospital" aria-label="조회된 도로 경로"><h3>조회된 경로 {result.routes.length}개</h3>
        <p className="quiet"><Clock3 size={14}/> {new Date(result.checked).toLocaleTimeString('ko-KR', { timeZone: 'Asia/Seoul' })} 조회 · 카카오모빌리티</p>
        {result.failed > 0 && <p className="inline-alert">후보 {result.failed}곳의 경로를 불러오지 못했습니다.</p>}
        {result.routes.map((item, index) => <button key={item.id} className="route-row" aria-pressed={route?.id === item.id} onClick={() => setSelected(item.id)}><span>{index + 1}. {item.name}</span><strong>{Math.max(1, Math.round(item.seconds / 60))}분 · {(item.meters / 1000).toFixed(1)}km</strong></button>)}
      </div>}
    </div>
    <div className="transport-map"><div className="map-instructions"><MapPin size={15}/> {candidateMode && pickMode !== 'origin' ? '응급실 마커를 클릭해 최단 시간 경로를 조회하세요.' : '지도를 클릭해 ' + (pickMode === 'origin' ? '출발지' : '목적지') + '를 지정할 수 있습니다.'}</div><RoadMap origin={origin} targets={targets} route={route} onPick={onPick} onChoose={chooseCandidate} selectedId={visibleChoice?.id}/><p className="quiet">경로와 ETA는 일반 차량 기준입니다. 실제 구급차 주행 시간은 달라질 수 있습니다. 실제 이송은 119 상황실과 의료기관 확인을 따르세요.</p></div>
  </section>;
}
