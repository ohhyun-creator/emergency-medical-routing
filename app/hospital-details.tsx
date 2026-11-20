'use client';

import { useEffect, useState } from 'react';
import type { Hospital } from './dashboard-data';

type Detail = {
  partial?: boolean;
  departments: string[];
  procedures: { name: string; status: 'available' | 'unavailable' | 'unknown'; note?: string | null }[];
};
const labels = { available: '가능으로 등록됨', unavailable: '불가로 등록됨', unknown: '미확인' };

export default function HospitalDetails({ hospital }: { hospital: Hospital }) {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<Detail>();
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!open || data) return;
    const controller = new AbortController();
    const address = hospital.address?.match(/^([^ ]+(?:시|도))\s+([^ ]+(?:시|군|구))(?:\s+([^ ]+구))?/);
    const params = new URLSearchParams({
      mode: 'detail',
      hpid: hospital.id,
      region: address?.[1] ?? (hospital.address?.startsWith('세종특별자치시 ') ? '세종특별자치시' : 'all'),
      district: address ? [address[2], address[3]].filter(Boolean).join(' ') : '',
    });
    fetch('/api/hospitals?' + params, { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error();
        return response.json() as Promise<Detail>;
      })
      .then(result => { if (!controller.signal.aborted) setData(result); })
      .catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, [open, data, hospital.id, hospital.address, attempt]);

  return <details className="hospital-details" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>진료과목 · 응급수술 및 처치 정보</summary>
    {open && !data && !error && <p role="status">상세 정보를 불러오는 중입니다.</p>}
    {open && error && <div role="status"><p>상세 정보 조회에 실패했습니다.</p><button className="outline" type="button" onClick={() => { setError(false); setAttempt(value => value + 1); }}>다시 조회</button></div>}
    {open && data && <>
      {data.partial && <p role="status">일부 상세 정보 조회에 실패했습니다. 누락 항목은 미확인이며 병원에 확인해야 합니다.</p>}
      <h4>등록 진료과목</h4>
      {data.departments.length ? <ul className="department-list">{data.departments.map(name => <li key={name}>{name}</li>)}</ul> : <p>미확인</p>}
      <h4>공공데이터에 공개된 응급수술·처치 항목</h4>
      {data.procedures.length ? <ul className="procedure-list">{data.procedures.map(item => <li key={item.name}><strong>{item.name}</strong><span>{labels[item.status]}{item.note && ' · ' + item.note}</span></li>)}</ul> : <p>미확인</p>}
      <p>등록 진료과목과 응급수술·처치 정보는 별개입니다. 실제 진료·수술 및 환자 수용 여부는 의료기관 확인이 필요합니다.</p>
    </>}
  </details>;
}
