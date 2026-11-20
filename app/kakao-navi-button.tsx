'use client';
import { useEffect, useRef, useState } from 'react';
import { Navigation } from 'lucide-react';
import { naviDestination, startNavi } from '../lib/kakao-navi.mjs';
import { nativeRuntime } from '../lib/native-runtime';
import { loadKakaoNavi } from '../lib/load-kakao-navi';

export default function KakaoNaviButton({ destination }: {
  destination: { name: string; lat: number | null; lon: number | null };
}) {
  const sdk = useRef<Awaited<ReturnType<typeof loadKakaoNavi>> | null>(null);
  const [state, setState] = useState<'loading' | 'ready' | 'unconfigured' | 'error'>('loading');
  const [attempt, setAttempt] = useState(0);
  const [message, setMessage] = useState('');
  useEffect(() => {
    if (nativeRuntime()) { setState('ready'); return; }
    let active = true;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 15000);
    setState('loading'); setMessage(''); sdk.current = null;
    async function prepare() {
      try {
        const response = await fetch('/api/kakao-navi-config', { signal: controller.signal, cache: 'no-store' });
        if (!response.ok) throw new Error('config');
        const data = await response.json() as { javascriptKey?: string | null };
        if (!active) return;
        if (!data.javascriptKey) { setState('unconfigured'); return; }
        const loaded = await loadKakaoNavi(data.javascriptKey);
        if (active) { sdk.current = loaded; setState('ready'); }
      } catch {
        if (active) { setState('error'); setMessage('내비 연결을 준비하지 못했습니다. 다시 시도해 주세요.'); }
      } finally { clearTimeout(timeout); }
    }
    void prepare();
    return () => { active = false; clearTimeout(timeout); controller.abort(); };
  }, [attempt]);
  useEffect(() => { setMessage(''); }, [destination.name, destination.lat, destination.lon]);
  function launch() {
    try {
      const native = nativeRuntime();
      if (native && naviDestination(destination)) {
        void native.openNavigation({name:destination.name,lat:destination.lat!,lon:destination.lon!}).then(() => setMessage('열린 연결 화면에서 카카오내비로 안내 시작을 눌러 주세요.')).catch(() => setMessage('내비 연결 화면을 열지 못했습니다. 다시 시도해 주세요.'));
        return;
      }
      startNavi(sdk.current, destination);
      setMessage('카카오내비 실행을 요청했습니다. 앱 전환 안내를 확인해 주세요.');
    } catch { setState('error'); setMessage('카카오내비 실행을 요청하지 못했습니다. 다시 시도해 주세요.'); }
  }
  return <div className="crew-navi">
    <button type="button" className="primary" disabled={state !== 'ready' || !naviDestination(destination)} onClick={launch}>
      <Navigation size={17}/>{state === 'loading' ? '카카오내비 연결 준비 중' : nativeRuntime() ? '카카오내비 연결 열기' : '카카오내비로 안내 시작'}
    </button>
    {state === 'unconfigured' ? <p className="quiet" role="status">카카오내비 연결 설정 중입니다. 설정이 완료되면 이 버튼을 사용할 수 있습니다.</p> : <p className="quiet">휴대폰의 카카오내비 앱에서 현재 위치 → {destination.name} 경로를 안내합니다. 앱이 없으면 설치 페이지가 열립니다.</p>}
    {nativeRuntime() && <p className="quiet">등록된 웹사이트의 연결 화면을 엽니다. 그 화면에서 안내 시작을 한 번 더 누르면 카카오내비를 실행합니다.</p>}
    {state === 'ready' && <p className="quiet">휴대폰에서 사용하세요. 앱이 계산한 경로·시간은 사이트와 다를 수 있습니다. 내비 실행은 병원 수용 확인이나 이송 시작 기록을 대신하지 않습니다.</p>}
    {message && <p className="quiet" role="status">{message}</p>}
    {state === 'error' && <button type="button" className="outline" onClick={() => setAttempt(value => value + 1)}>내비 연결 다시 시도</button>}
  </div>;
}
