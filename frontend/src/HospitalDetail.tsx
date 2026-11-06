import type {Hospital} from './types';import {countText,timeText,resourceKeys,resourceLabels} from './format';
export default function HospitalDetail({hospital:h}:{hospital:Hospital}){
 return <section className="detail-panel">
  <div className="section-title"><div><span className="eyebrow">의료정보 상세</span><h3>{h.name}</h3></div><span className="pill">{h.classification_label}</span></div>
  <div className="detail-resources">{resourceKeys.map((key,i)=><div key={key}><span>{resourceLabels[i]}</span><strong>{countText(h.medical_resources.items[key])}</strong><small>원본 보고값: {String(h.medical_resources.items[key]?.raw??'누락')}</small></div>)}</div>
  <p className="muted">일반 입원실 기준 수량(hvs38): {h.medical_resources.baseline_capacity?.hvs38?.value??'미확인'} · 현재 가용 수량과 구분합니다.</p>
  <div className="timestamps"><div><b>의료자원 원천 갱신</b><span>{timeText(h.medical_resources.timestamps.source_updated_at)}</span></div><div><b>의료자원 수집</b><span>{timeText(h.medical_resources.timestamps.fetched_at)}</span></div><div><b>중증질환 원천 갱신</b><span>{timeText(h.severe_conditions.timestamps.source_updated_at)}</span></div><div><b>중증질환 수집</b><span>{timeText(h.severe_conditions.timestamps.fetched_at)}</span></div><div><b>자동차 ETA 조회</b><span>{timeText(h.eta?.fetched_at_utc)}</span></div></div>
  <ul className="reason-list">{h.reasons.flatMap(r=>r.details.map((d,i)=><li key={r.message+i+d.code}>{d.message}</li>))}</ul>
  <details><summary>중증질환 28개 보고 항목 보기</summary><div className="procedure-grid">{Object.entries(h.severe_conditions.items).map(([code,item])=><div key={code}><b>{item.label}</b><span>보고: {String(item.raw??'정보미제공')} · 판정: {item.information_status==='reported'?'보고값 확인':'미확인'}</span>{item.message_raw!=null&&<small>{String(item.message_raw)}</small>}</div>)}</div></details>
 </section>;
}
