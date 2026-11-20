import pg from 'pg';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
export function queryKey(request){const u=new URL(request.url);u.searchParams.sort();return createHash('sha256').update(u.pathname+'?'+u.searchParams.toString()).digest('hex');}
function mergeKnown(old,next){
 if(next==null||next==='미확인')return old;
 if(Array.isArray(next)){if(!next.length)return old??[];return next.map((v,i)=>mergeKnown(v?.day?old?.find?.(x=>x.day===v.day):old?.[i],v));}
 if(typeof next==='object'){const out={...old};for(const [k,v] of Object.entries(next)){const value=mergeKnown(old?.[k],v);if(value!==undefined)out[k]=value;}return out;}
 return next;
}
export class Store {
 constructor(connectionString){this.pool=new pg.Pool({connectionString,max:8,connectionTimeoutMillis:5000,statement_timeout:15000});this.pool.on('error',()=>console.error('Database connection interrupted'));}
 async migrate(){const c=await this.pool.connect();try{await c.query('BEGIN');await c.query('SELECT pg_advisory_xact_lock(1192026)');await c.query(await readFile(new URL('./schema.sql',import.meta.url),'utf8'));await c.query('COMMIT');}catch(e){await c.query('ROLLBACK');throw e;}finally{c.release();}}
 async health(){await this.pool.query('SELECT 1');}
 async read(mode,key){const {rows}=await this.pool.query('SELECT r.result AS data,r.collected_at FROM query_snapshots s JOIN collection_runs r ON r.id=s.run_id WHERE s.mode=$1 AND s.query_key=$2 AND s.expires_at>now()',[mode,key]);return rows[0]??null;}
 async write({mode,key,kind,data,ttl,raw=[],status=200}){
  const c=await this.pool.connect();try{
   await c.query('BEGIN');
   const {rows}=await c.query('INSERT INTO collection_runs(mode,kind,query_key,status,result,raw_responses) VALUES($1,$2,$3,$4,$5,$6) RETURNING id,collected_at',[mode,kind,key,status,data,JSON.stringify(raw)]);
   if(status===200){
    const records=data.hospitals??data.facilities??(data.facility?[data.facility]:[]);const type=['er','clinic','detail'].includes(kind)?'hospital':kind;
    for(const r of [...records].sort((a,b)=>String(a.id).localeCompare(String(b.id),'en'))){
     await c.query('SELECT pg_advisory_xact_lock(hashtextextended($1,0))',[mode+'/'+type+'/'+r.id]);
     const previous=(await c.query('SELECT metadata,phone FROM institutions WHERE mode=$1 AND kind=$2 AND external_id=$3 FOR UPDATE',[mode,type,r.id])).rows[0];
     // Availability belongs only in timestamped observations; master metadata is not a current-bed claim.
     const observed=Object.fromEntries(['type','mainPhone','hours','today','sunday','model','place','note'].filter(k=>r[k]!=null).map(k=>[k,r[k]]));
     if(type==='hospital'&&r.phone)observed.emergencyPhone=r.phone;
     const metadata=mergeKnown(previous?.metadata,observed);
     const phone=type==='hospital'?(r.mainPhone??previous?.metadata?.mainPhone??r.phone??null):r.phone??null;
     await c.query(`INSERT INTO institutions(mode,kind,external_id,name,address,phone,latitude,longitude,metadata) VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9)
      ON CONFLICT(mode,kind,external_id) DO UPDATE SET name=EXCLUDED.name,address=COALESCE(EXCLUDED.address,institutions.address),phone=COALESCE(EXCLUDED.phone,institutions.phone),latitude=COALESCE(EXCLUDED.latitude,institutions.latitude),longitude=COALESCE(EXCLUDED.longitude,institutions.longitude),metadata=institutions.metadata||EXCLUDED.metadata,last_seen_at=now()`,[mode,type,r.id,r.name,r.address??null,phone,r.lat??null,r.lon??null,metadata]);
    }
    await c.query(`INSERT INTO query_snapshots(mode,query_key,run_id,expires_at) VALUES($1,$2,$3,now()+$4*interval '1 second') ON CONFLICT(mode,query_key) DO UPDATE SET run_id=EXCLUDED.run_id,expires_at=EXCLUDED.expires_at`,[mode,key,rows[0].id,ttl]);
   }
   await c.query('COMMIT');return rows[0].collected_at;
  }catch(e){await c.query('ROLLBACK');throw e;}finally{c.release();}
 }
 async prune(days=7){if(!Number.isInteger(days)||days<1||days>365)throw Error('Invalid retention');await this.pool.query("DELETE FROM collection_runs WHERE collected_at<now()-$1*interval '1 day'",[days]);}
 async close(){await this.pool.end();}
}
