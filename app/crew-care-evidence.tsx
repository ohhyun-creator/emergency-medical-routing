'use client';
import { useEffect, useState } from 'react';
import type { Hospital } from './dashboard-data';
import { careDetailUrl, careEvidence } from '../lib/crew-care.mjs';

type Detail = { partial?: boolean; departments: string[]; procedures: { name: string; status: string; note?: string | null }[] };
const statusLabels = { available: '가능으로 등록', unavailable: '불가로 등록', unknown: '미확인' };

export default function CrewCareEvidence({ hospital, needs, revision }: { hospital: Hospital; needs: string[]; revision: string }) {
  const [data, setData] = useState<Detail>();
  const [checked, setChecked] = useState('');
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const timer = setTimeout(() => controller.abort(), 15000);
    setData(undefined); setChecked(''); setState('loading');
    fetch(careDetailUrl(hospital), { signal: controller.signal })
      .then(async response => {
        if (!response.ok) throw new Error('detail');
        const result = await response.json() as Detail;
        if (!Array.isArray(result.procedures) || !Array.isArray(result.departments)) throw new Error('format');
        if (active) { setData(result); setChecked(new Date().toLocaleTimeString('ko-KR', { timeZone: 'Asia/Seoul', hour12: false })); setState('ready'); }
      }).catch(() => { if (active) setState('error'); })
      .finally(() => clearTimeout(timer));
    return () => { active = false; clearTimeout(timer); controller.abort(); };
  }, [hospital.id, hospital.address, revision, attempt]);
  const evidence = careEvidence(data, needs);
  return <div className="crew-care-evidence">
    <strong>선택 진료 · 미확인·전화 확인 필요</strong>
    {state === 'loading' && <p role="status">관련 공개 정보를 조회 중입니다. 경로 조회는 계속 사용할 수 있습니다.</p>}
    {state === 'error' && <p role="status">조회 실패 · 진료 가능 여부 미확인 <button type="button" className="outline" onClick={() => setAttempt(value => value + 1)}>진료 정보 재조회</button></p>}
    {data?.partial && <p role="status">일부 상세 조회 실패 · 누락 정보는 전화 확인이 필요합니다.</p>}
    {evidence.map(option => <details key={option.key}>
      <summary>{option.label} · 관련 공개 정보</summary>
      <p>{option.note}</p>
      {option.registeredDepartments.length > 0 && <p>관련 등록 진료과: {option.registeredDepartments.join(', ')} (현재 진료 가능 여부와 별개)</p>}
      {option.items.length > 0 && <ul>{option.items.map(item => <li key={item.name}><span>{item.name}</span><b>{statusLabels[item.status as keyof typeof statusLabels]}</b>{item.note && <small>{item.note}</small>}</li>)}</ul>}
    </details>)}
    {state === 'ready' && <p>상세 조회 {checked} · 원본 처치 입력 시각 미확인. 개별 등록 정보로 해당 진료 전체의 현재 대응 가능 여부를 판단할 수 없습니다.</p>}
  </div>;
}
