import { describe, it, expect, vi } from 'vitest';
import { locate } from './location';
describe('사용자 요청 위치 수신',()=>{
 it('호출 시에만 위치 요청하고 정확도를 반환한다',async()=>{
  const getCurrentPosition=vi.fn((success)=>success({coords:{latitude:37.4,longitude:127.1,accuracy:20},timestamp:Date.now()}));
  expect(getCurrentPosition).not.toHaveBeenCalled();
  const result=await locate({getCurrentPosition} as unknown as Geolocation);
  expect(result.latitude).toBe(37.4); expect(result.location_context.accuracy_m).toBe(20);
 });
 it('권한 거부 시 지역 검색 안내를 반환한다',async()=>{
  const gps={getCurrentPosition:(_s:unknown,error:(e:{code:number})=>void)=>error({code:1})};
  await expect(locate(gps as Geolocation)).rejects.toThrow('지역');
 });
 it('정확도가 낮은 위치를 추천에 사용하지 않는다',async()=>{
  const gps={getCurrentPosition:(success:(p:unknown)=>void)=>success({coords:{latitude:37,longitude:127,accuracy:2000},timestamp:Date.now()})};
  await expect(locate(gps as Geolocation)).rejects.toThrow('정확도');
 });
 it('오래된 위치를 사용하지 않는다',async()=>{
  const gps={getCurrentPosition:(success:(p:unknown)=>void)=>success({coords:{latitude:37,longitude:127,accuracy:20},timestamp:Date.now()-300000})};
  await expect(locate(gps as Geolocation)).rejects.toThrow('오래');
 });
});
