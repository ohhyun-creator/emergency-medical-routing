export function koreaPoint(lat, lon) {
  return Number.isFinite(lat) && Number.isFinite(lon) && lat >= 32.8 && lat <= 39.0 && lon >= 124 && lon <= 132.2;
}

export function kmBetween(a, b) {
  const radians = Math.PI / 180;
  const lat = (b.lat - a.lat) * radians;
  const lon = (b.lon - a.lon) * radians;
  const h = Math.sin(lat / 2) ** 2 + Math.cos(a.lat * radians) * Math.cos(b.lat * radians) * Math.sin(lon / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(Math.min(1, h)));
}

export function hospitalMapLink(hospital, origin) {
  if (koreaPoint(hospital.lat, hospital.lon)) {
    if (origin && koreaPoint(origin.lat, origin.lon)) {
      const params = new URLSearchParams({
        sp: `${origin.lat},${origin.lon}`,
        ep: `${hospital.lat},${hospital.lon}`,
        by: 'car',
      });
      return { href: 'https://m.map.kakao.com/scheme/route?' + params, label: '지도·길찾기' };
    }
    return {
      href: 'https://map.kakao.com/link/to/' + encodeURIComponent(hospital.name) + ',' + hospital.lat + ',' + hospital.lon,
      label: '지도·길찾기',
    };
  }
  const address = hospital.address?.trim();
  return address ? {
    href: 'https://map.kakao.com/link/search/' + encodeURIComponent(address),
    label: '주소로 지도 검색',
  } : null;
}

export function locateNearby(geolocation, waitMs = 15000, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) { reject(new DOMException('Aborted', 'AbortError')); return; }
    let best;
    let outsideKorea = false;
    let watchId;
    let finished = false;
    const timer = setTimeout(() => {
      if (best && best.accuracy <= 500) finish(best);
      else finish(null, outsideKorea
        ? '대한민국 내 위치에서 검색할 수 있습니다.'
        : '위치 정확도가 낮거나 위치를 가져오지 못했습니다. 기기의 위치 서비스를 확인한 뒤 다시 시도하거나 지역을 선택해 주세요.');
    }, waitMs);
    const abort = () => finish(null, new DOMException('Aborted', 'AbortError'));
    signal?.addEventListener('abort', abort, { once: true });

    function finish(point, message) {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      signal?.removeEventListener('abort', abort);
      if (watchId !== undefined) geolocation.clearWatch(watchId);
      if (point) resolve(point);
      else reject(message instanceof Error ? message : new Error(message));
    }

    try {
      watchId = geolocation.watchPosition(({ coords }) => {
        if (finished) return;
        const { latitude: lat, longitude: lon, accuracy } = coords;
        if (!Number.isFinite(accuracy) || accuracy <= 0) return;
        if (!koreaPoint(lat, lon)) {
          if (accuracy <= 500) outsideKorea = true;
          return;
        }
        if (!best || accuracy < best.accuracy) best = { lat, lon, accuracy };
        if (accuracy <= 50) finish(best);
      }, error => {
        if (error.code === 1) finish(null, '브라우저와 기기의 위치 권한을 허용하거나 지역을 직접 선택해 주세요.');
      }, { enableHighAccuracy: true, maximumAge: 0, timeout: waitMs });
      if (finished) geolocation.clearWatch(watchId);
    } catch {
      finish(null, '이 브라우저에서 위치를 확인할 수 없습니다. 지역을 직접 선택해 주세요.');
    }
  });
}
