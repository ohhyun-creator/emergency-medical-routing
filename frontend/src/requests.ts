/** Request generation guards both success and failure, even if abort is ignored. */
export class LatestRequest {
 private generation=0;
 private controller?:AbortController;
 cancel(){this.generation++;this.controller?.abort();}
 async run<T>(fetcher:(signal:AbortSignal)=>Promise<T>,apply:(value:T)=>void,onError?:(error:unknown)=>void,done?:()=>void){
  this.cancel(); const id=this.generation;this.controller=new AbortController();
  try {const value=await fetcher(this.controller.signal);if(id===this.generation)apply(value);}
  catch(error){if(id===this.generation)onError?.(error);}
  finally{if(id===this.generation)done?.();}
 }
}
export async function getJson<T>(path:string,signal?:AbortSignal,body?:unknown):Promise<T>{
 const response=await fetch('/api'+path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),signal,cache:'no-store'});
 if(!response.ok){let message='서버 연결을 확인하고 다시 시도해주세요.';try{message=(await response.json()).error?.message||message;}catch{/* Safe fallback */}throw new Error(message);}
 return response.json() as Promise<T>;
}
