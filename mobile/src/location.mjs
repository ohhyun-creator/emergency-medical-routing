/** @param {(message: string) => void} [onStopError] */
export function createNativeLocation(plugin, beforeBackground = async () => {}, onStopError = () => {}) {
  let sequence = 0;
  const watchers = new Map();
  const errorValue = error => ({ code: error?.code === 'NOT_AUTHORIZED' ? 1 : 2, message: error?.message || '기기의 위치 설정과 권한을 확인해 주세요.' });
  function removeNative(id, entry) {
    if (!watchers.has(id)) return Promise.resolve(true);
    if (entry.removal) return entry.removal;
    entry.removal = Promise.resolve().then(() => entry.nativeId ? plugin.removeWatcher({ id: entry.nativeId }) : undefined)
      .then(() => { watchers.delete(id); return true; })
      .catch(() => {
        entry.removal = null;
        onStopError('위치 추적 종료를 확인하지 못했습니다. 종료 재시도를 누르고 기기의 위치 알림을 확인해 주세요.');
        return false;
      });
    return entry.removal;
  }
  function clearWatch(id) {
    const entry = watchers.get(id);
    if (!entry) return Promise.resolve(true);
    entry.active = false;
    clearTimeout(entry.timer);
    return entry.registration.then(() => removeNative(id, entry));
  }
  function watch(success, error, options = {}, background = false) {
    const id = ++sequence;
    const entry = { active: true, nativeId: null, timer: null, error, removal: null, registration: null };
    watchers.set(id, entry);
    if (Number.isFinite(options.timeout) && options.timeout > 0) {
      entry.timer = setTimeout(() => { if (entry.active) error?.({ code: 3, message: '위치를 확인하지 못했습니다. 기기의 위치 서비스를 확인해 주세요.' }); }, options.timeout);
    }
    entry.registration = Promise.resolve().then(() => background && entry.active ? beforeBackground() : undefined).then(() => {
      if (!entry.active) return;
      return plugin.addWatcher({ requestPermissions: true, stale: false, distanceFilter: background ? 5 : 0,
        ...(background ? { backgroundTitle: 'GoldenTime119 위치 추적', backgroundMessage: '이송 지원을 위해 위치 추적 중입니다. 앱에서 GPS 추적 중지 또는 이송 종료를 눌러 종료하세요.' } : {}) }, (location, failure) => {
        if (!entry.active) return;
        if (failure) { error?.(errorValue(failure)); if (failure.code === 'NOT_AUTHORIZED') clearWatch(id); return; }
        if (!location) return;
        if (!Number.isFinite(location.time) || Math.abs(Date.now() - location.time) > 30000) {
          error?.({ code: 2, message: '이전 위치가 수신되어 마지막 정확한 위치를 유지합니다.' }); return;
        }
        clearTimeout(entry.timer);
        success({ coords: { latitude: location.latitude, longitude: location.longitude, accuracy: location.accuracy,
          altitude: location.altitude ?? null, altitudeAccuracy: location.altitudeAccuracy ?? null, heading: location.bearing ?? null, speed: location.speed ?? null }, timestamp: location.time });
      });
    }).then(nativeId => {
      if (!nativeId) return;
      entry.nativeId = nativeId;
    }).catch(failure => { if (entry.active) error?.(errorValue(failure)); entry.active = false; clearTimeout(entry.timer); if (!entry.nativeId) watchers.delete(id); });
    return id;
  }
  return {
    geolocation: {
      watchPosition: (success, error, options) => watch(success, error, options), clearWatch,
      getCurrentPosition(success, error, options) {
        const id = watch(position => { clearWatch(id); success(position); }, failure => { clearWatch(id); error?.(failure); }, { timeout: 15000, ...options });
      },
    },
    watchCrew(success, error) { const id = watch(success, error, { timeout: 15000 }, true); return () => clearWatch(id); },
    async retryPendingStops() {
      const pending = [...watchers].filter(([, entry]) => !entry.active).map(([id]) => id);
      return (await Promise.all(pending.map(clearWatch))).every(Boolean);
    },
    async stopAll() { await Promise.all([...watchers.keys()].map(clearWatch)); return watchers.size === 0; },
  };
}
