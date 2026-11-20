'use client';

import { useState } from 'react';
import { resourceGroups } from '../lib/bed-resources.mjs';
import type { Hospital } from './dashboard-data';

function ResourceStatus({ hospital }: { hospital: Hospital }) {
  return <div className="resource-groups">
    <p className="resource-help">수치는 공공데이터 원본입니다. 미확인은 해당 항목의 값이 제공되지 않은 경우입니다.</p>
    {resourceGroups.map(([group, items]) => <section key={group}>
      <h4>{group}</h4>
      <dl>{items.map(([key, label]) => {
        const resource = hospital.resources?.[key];
        const value = resource?.value;
        return <div key={key}>
          <dt>{label}</dt>
          <dd className={value == null ? 'resource-unknown' : ''}>
            {value === true ? '가용' : value === false ? '가용 아님' : value ?? '미확인'}
            {resource?.standard != null && <small> / 기준 {resource.standard}</small>}
          </dd>
        </div>;
      })}</dl>
    </section>)}
  </div>;
}

export default function BedResources({ hospital }: { hospital: Hospital }) {
  const [open, setOpen] = useState(false);
  return <details className="hospital-details" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>전체 병상·시설 현황</summary>
    {open && <ResourceStatus hospital={hospital} />}
  </details>;
}
