import { nativeRuntime } from '../lib/native-runtime';
import { koreaPoint, locateNearby } from '../lib/geo.mjs';

export { regions } from '../lib/regions.mjs';
export { isRecentBedUpdate } from '../lib/bed-resources.mjs';
export type Point = { lat: number; lon: number };
export type LocatedPoint = Point & { accuracy: number };
export type Hospital = {
  id: string; name: string; type: string | null; address: string | null; phone: string | null; mainPhone: string | null;
  er: number | null; standard: number | null; icu: number | null; or: number | null; updated: string | null;
  lat: number | null; lon: number | null; distanceKm?: number;
  resources?: Record<string, { value: number | boolean | null; standard: number | null }>;
};
export type Result = { hospitals: Hospital[]; total: number; checked?: string; partial?: boolean };

export function getNearbyLocation(signal?: AbortSignal): Promise<LocatedPoint> {
  if ((!nativeRuntime() && !window.isSecureContext) || !navigator.geolocation) {
    return Promise.reject(new Error('이 브라우저에서 현재 위치를 사용할 수 없습니다. 지역을 직접 선택해 주세요.'));
  }
  return locateNearby(navigator.geolocation, 15000, signal);
}

export function getLocation(): Promise<Point> {
  return new Promise((resolve, reject) => {
    if ((!nativeRuntime() && !window.isSecureContext) || !navigator.geolocation) {
      reject(new Error('이 브라우저에서 현재 위치를 사용할 수 없습니다.'));
      return;
    }
    const found: PositionCallback = ({ coords }) => {
      if (koreaPoint(coords.latitude, coords.longitude)) resolve({ lat: coords.latitude, lon: coords.longitude });
      else reject(new Error('대한민국 내 위치에서 검색할 수 있습니다.'));
    };
    const failed: PositionErrorCallback = error => reject(new Error(error.code === 1
      ? '브라우저와 기기의 위치 권한을 허용하거나 지역을 직접 선택해 주세요.'
      : '현재 위치를 확인하지 못했습니다. 기기의 위치 서비스를 확인하거나 지역을 직접 선택해 주세요.'));
    navigator.geolocation.getCurrentPosition(found, error => {
      if (error.code === 1) failed(error);
      else navigator.geolocation.getCurrentPosition(found, failed, { enableHighAccuracy: true, maximumAge: 0, timeout: 8000 });
    }, { enableHighAccuracy: false, maximumAge: 0, timeout: 7000 });
  });
}

export function formatUpdated(value: string | null) {
  const match = value?.match(/^(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(?:\d{2})?$/);
  return match ? match[1] + '.' + match[2] + '.' + match[3] + ' ' + match[4] + ':' + match[5] : '미확인';
}
