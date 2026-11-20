import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Capacitor, CapacitorHttp, registerPlugin } from '@capacitor/core';
import { App } from '@capacitor/app';
import { Browser } from '@capacitor/browser';
import { LocalNotifications } from '@capacitor/local-notifications';
import type { BackgroundGeolocationPlugin } from '@capacitor-community/background-geolocation';
import Dashboard from '../../app/dashboard';
import '../../lib/native-runtime';
import { createNativeLocation } from './location.mjs';
import { nativeApiFetch, navigationUrl } from './api.mjs';
import '../../app/globals.css';
import 'leaflet/dist/leaflet.css';
import './mobile.css';

let retryLocationStop:()=>Promise<boolean>=async()=>true;
if (Capacitor.isNativePlatform()) {
  window.fetch = nativeApiFetch(CapacitorHttp, window.fetch.bind(window)) as typeof fetch;
  const plugin = registerPlugin<BackgroundGeolocationPlugin>('BackgroundGeolocation');
  const location = createNativeLocation(plugin, async () => {
    if (Capacitor.getPlatform() === 'android') {
      const permission = await LocalNotifications.requestPermissions();
      if (permission.display !== 'granted') throw { code: 'NOT_AUTHORIZED', message: '위치 추적 알림을 표시할 수 있도록 알림 권한을 허용해 주세요.' };
    }
  }, message => window.dispatchEvent(new CustomEvent('goldentime-location-stop-error', {detail:message})));
  retryLocationStop=location.retryPendingStops;
  Object.defineProperty(navigator, 'geolocation', { value: location.geolocation, configurable: true });
  window.goldentimeApp = {
    platform: Capacitor.getPlatform(), watchCrew: location.watchCrew,
    openNavigation: destination => Browser.open({ url: navigationUrl(destination) }),
  };
  window.addEventListener('pagehide', () => location.stopAll());
  void App.addListener('backButton', ({ canGoBack }) => {
    if (canGoBack) window.history.back();
    else if (window.confirm('앱을 종료하고 위치 추적을 중지할까요?')) { void location.stopAll().then(stopped=>{if(stopped)void App.exitApp();}); }
  });
  document.addEventListener('click', event => {
    const link = (event.target as Element).closest?.('a[href]') as HTMLAnchorElement | null;
    if (link && /^https?:/.test(link.href)) { event.preventDefault(); void Browser.open({ url: link.href }); }
  });
}
function MobileApp() {
  const [locationError,setLocationError]=useState('');
  useEffect(()=>{
    const failed=(event:Event)=>setLocationError((event as CustomEvent<string>).detail);
    window.addEventListener('goldentime-location-stop-error',failed);
    return ()=>window.removeEventListener('goldentime-location-stop-error',failed);
  },[]);
  const [online, setOnline] = useState(navigator.onLine);
  useEffect(() => {
    const update = () => setOnline(navigator.onLine);
    window.addEventListener('online', update); window.addEventListener('offline', update);
    return () => { window.removeEventListener('online', update); window.removeEventListener('offline', update); };
  }, []);
  return <><div className="mobile-status" role="status">GoldenTime119 · 시험용 앱 0.1.3 {online ? '· 병원 정보는 네트워크 조회가 필요합니다.' : '· 오프라인: 병원·지도·경로 갱신을 사용할 수 없습니다.'}</div>{locationError&&<div className="mobile-location-error" role="alert">{locationError}<button onClick={()=>void retryLocationStop().then(stopped=>{if(stopped)setLocationError('');})}>위치 추적 종료 재시도</button></div>}<Dashboard initialMode="transport"/></>;
}
createRoot(document.getElementById('root')!).render(<MobileApp/>);
