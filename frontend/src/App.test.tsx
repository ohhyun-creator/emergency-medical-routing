import {beforeEach,afterEach,it,expect,vi} from 'vitest';
import {render,screen,waitFor,cleanup,fireEvent} from '@testing-library/react';
import App from './App';
beforeEach(()=>{vi.stubGlobal('ResizeObserver',class {observe(){} disconnect(){}});});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
const catalog={procedures:Array.from({length:28},(_,i)=>({code:'MKioskTy'+(i+1),label:'가상 항목 '+(i+1)})),presets:[{id:'bundang',label:'분당 테스트',latitude:37.4,longitude:127.1}]};
it('초기 화면에서 GPS를 요청하지 않고 28개 선택 항목을 제공한다',async()=>{
 const gps=vi.fn();vi.stubGlobal('navigator',{...navigator,geolocation:{getCurrentPosition:gps}});
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>catalog}));
 render(<App/>);
 await waitFor(()=>expect(screen.getAllByRole('option').length).toBe(29));
 expect(screen.getAllByText(/가상 데이터 테스트/).length).toBeGreaterThan(0);
 expect(gps).not.toHaveBeenCalled();
});
it('GPS 거부 시 대체 지역 안내를 표시한다',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>catalog}));
 Object.defineProperty(navigator,'geolocation',{configurable:true,value:{getCurrentPosition:(_s:unknown,e:(v:unknown)=>void)=>e({code:1})}});
 render(<App/>);
 fireEvent.click(screen.getByRole('button',{name:/현재 위치로 검색/}));
 await waitFor(()=>expect(screen.getByRole('alert').textContent).toContain('지역'));
});

it('GPS 대기 중 대체 지역을 선택하면 늦은 GPS 응답을 무시한다',async()=>{
 let resolveGps!:(p:unknown)=>void;
 Object.defineProperty(navigator,'geolocation',{configurable:true,value:{getCurrentPosition:(s:(p:unknown)=>void)=>{resolveGps=s;}}});
 const payloads: {latitude:number}[]=[];
 const fetcher=vi.fn(async(_url:unknown,init?:RequestInit)=>{
  if(!init?.body)return {ok:true,json:async()=>({...catalog,presets:[...catalog.presets,{id:'busan',label:'부산',latitude:35.1796,longitude:129.0756}]})};
  payloads.push(JSON.parse(String(init.body)));
  return {ok:false,json:async()=>({error:{message:'테스트용 결과'}})};
 });
 vi.stubGlobal('fetch',fetcher);render(<App/>);
 await waitFor(()=>expect(screen.getByRole('combobox').children.length).toBe(2));
 fireEvent.click(screen.getByRole('button',{name:/현재 위치로 검색/}));
 fireEvent.change(screen.getByRole('combobox'),{target:{value:'busan'}});
 resolveGps({coords:{latitude:37.9,longitude:127.7,accuracy:10},timestamp:Date.now()});
 await waitFor(()=>expect(payloads.length).toBeGreaterThan(0));
 expect(payloads.every(p=>p.latitude===35.1796)).toBe(true);
});
