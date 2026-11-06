import {it,expect} from 'vitest';
import {LatestRequest} from './requests';
it('늦게 도착한 이전 응답을 새 결과에 반영하지 않는다',async()=>{
 const gate=new LatestRequest(); const applied:number[]=[];
 let first!:(v:number)=>void; let second!:(v:number)=>void;
 const a=gate.run(()=>new Promise<number>(resolve=>first=resolve),v=>applied.push(v));
 const b=gate.run(()=>new Promise<number>(resolve=>second=resolve),v=>applied.push(v));
 second(2); await b; first(1); await a;
 expect(applied).toEqual([2]);
});
it('취소된 요청은 결과를 반영하지 않는다',async()=>{
 const gate=new LatestRequest(); let finish!:(v:number)=>void; const values:number[]=[];
 const pending=gate.run(()=>new Promise<number>(r=>finish=r),v=>values.push(v));
 gate.cancel(); finish(1); await pending; expect(values).toEqual([]);
});
