type KakaoSdk = {
  init: (key: string) => void;
  isInitialized: () => boolean;
  Navi: { start: (options: { name: string; x: number; y: number; coordType: string }) => void };
};
const kakaoWindow = () => window as Window & { Kakao?: KakaoSdk };
let loading: Promise<KakaoSdk> | undefined;

export function loadKakaoNavi(key: string): Promise<KakaoSdk> {
  if (loading) return loading;
  loading = new Promise<KakaoSdk>((resolve, reject) => {
    const initialize = () => {
      const sdk = kakaoWindow().Kakao;
      if (!sdk) throw new Error('카카오내비 연결 모듈을 불러오지 못했습니다.');
      if (!sdk.isInitialized()) sdk.init(key);
      if (!sdk.isInitialized() || !sdk.Navi?.start) throw new Error('카카오내비 연결을 초기화하지 못했습니다.');
      return sdk;
    };
    if (kakaoWindow().Kakao) {
      try { resolve(initialize()); } catch (error) { reject(error); }
      return;
    }
    const script = document.createElement('script');
    script.src = 'https://t1.kakaocdn.net/kakao_js_sdk/2.8.5/kakao.min.js';
    script.integrity = 'sha384-v6JKY3z4FUkWq21oZDHZe74YvuPk/WUrVLrDHTBojHXClOSa3iXy7sCXPY1jkFbj';
    script.crossOrigin = 'anonymous';
    script.async = true;
    const fail = () => {
      clearTimeout(timer); script.onload = script.onerror = null; script.remove();
      reject(new Error('카카오내비 연결을 불러오지 못했습니다. 네트워크를 확인해 주세요.'));
    };
    const timer = setTimeout(fail, 15000);
    script.onerror = fail;
    script.onload = () => {
      clearTimeout(timer); script.onload = script.onerror = null;
      try { resolve(initialize()); } catch (error) { script.remove(); reject(error); }
    };
    document.head.appendChild(script);
  }).catch(error => { loading = undefined; throw error; });
  return loading;
}
