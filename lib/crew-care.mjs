import { resourceGroups } from './bed-resources.mjs';
import { resourceOptions } from './crew-transport.mjs';
import { combinedRegion, regions } from './regions.mjs';

// These broad needs are selected by the crew, not inferred from symptoms.
// Individual public procedure entries must never imply overall clinical suitability.
export const careOptions = [
  { key: 'trauma', label: '중증외상', procedures: [], departments: ['응급의학과', '외과', '신경외과', '정형외과'], note: '중증외상 전체 대응 여부는 현재 처치 항목만으로 판단할 수 없습니다.' },
  { key: 'stroke', label: '뇌졸중', procedures: ['뇌경색 재관류 중재술', '거미막하출혈 수술', '그 외 뇌출혈 수술'], departments: ['신경과', '신경외과'], note: '필요한 시술·수술과 현재 대응 가능 여부를 병원에 확인하세요.' },
  { key: 'cardiac', label: '심혈관 응급', procedures: ['심근경색 재관류 중재술', '흉부 대동맥 응급', '복부 대동맥 응급'], departments: ['심장내과', '순환기내과', '심장혈관흉부외과', '흉부외과'], note: '표시된 개별 처치 외의 심혈관 응급 대응 여부는 별도 확인이 필요합니다.' },
  { key: 'pediatric', label: '소아', procedures: ['영유아 장중첩·장폐색', '영유아 위장관 응급내시경', '영유아 기관지 응급내시경', '저체중 출생아 집중치료', '영유아 영상의학 혈관중재'], departments: ['소아청소년과'], note: '공개 항목은 일부 영유아 처치입니다. 환자 연령·질환별 대응 여부를 확인하세요.' },
  { key: 'obstetric', label: '산과', procedures: ['응급 분만', '산과 수술'], departments: ['산부인과'], note: '임신 주수·필요 처치에 따른 수용 여부를 병원에 확인하세요.' },
  { key: 'burn', label: '중증화상', procedures: ['중증화상 전문치료'], departments: [], note: '화상 범위·중증도에 따른 대응 여부를 병원에 확인하세요.' },
];

const labels = new Map(resourceGroups.flatMap(([, rows]) => rows.map(([key, label]) => [key, label])));
const choices = keys => keys.map(key => [key, labels.get(key)]);
/** @type {Array<[string, Array<[string, string]>]>} */
export const additionalResourceGroups = [
  ['중환자실 세부 유형', ['hv32', 'hvncc', 'hvcc', 'hv6', 'hv34', 'hv9', 'hv8'].map(key => [key, labels.get(key) + ' 중환자실'])],
  ['음압격리 병상', [['hv29', '응급실 음압격리'], ['hv35', '중환자실 음압격리'], ['hv15', '소아 음압격리']]],
  ['수술·분만·처치', choices(['hv39', 'hv42', 'hv43'])],
  ['장비', choices(['hvctayn', 'hvmriayn', 'hvventiayn', 'hv10'])],
];
export const allResourceOptions = [...resourceOptions, ...additionalResourceGroups.flatMap(([, rows]) => rows)];

export function resourceText(value) {
  if (value === true) return '가능으로 등록';
  if (value === false) return '불가로 등록';
  return typeof value === 'number' && Number.isFinite(value) ? String(value) : '미확인';
}

export function requirementKey(needs, careNeeds) {
  return JSON.stringify({ resources: [...new Set(needs)].sort(), care: [...new Set(careNeeds)].sort() });
}

export function careEvidence(detail, selected) {
  return careOptions.filter(option => selected.includes(option.key)).map(option => ({
    ...option,
    registeredDepartments: (Array.isArray(detail?.departments) ? detail.departments : []).filter(name => option.departments.includes(name)),
    items: option.procedures.map(name => {
      const item = (Array.isArray(detail?.procedures) ? detail.procedures : []).find(row => row?.name === name);
      return { name, status: ['available', 'unavailable'].includes(item?.status) ? item.status : 'unknown', note: typeof item?.note === 'string' ? item.note : null };
    }),
  }));
}

export function careDetailUrl(hospital) {
  const parts = (hospital.address ?? '').trim().split(/\s+/);
  const aliases = { 서울: '서울특별시', 부산: '부산광역시', 대구: '대구광역시', 인천: '인천광역시', 대전: '대전광역시', 울산: '울산광역시', 세종: '세종특별자치시', 경기: '경기도', 강원: '강원특별자치도', 강원도: '강원특별자치도', 충북: '충청북도', 충남: '충청남도', 전북: '전북특별자치도', 전라북도: '전북특별자치도', 경북: '경상북도', 경남: '경상남도', 제주: '제주특별자치도', 광주: combinedRegion, 광주광역시: combinedRegion, 전남: combinedRegion, 전라남도: combinedRegion };
  const candidate = aliases[parts[0]] ?? parts[0];
  const region = regions.includes(candidate) ? candidate : 'all';
  const district = region !== 'all' && /(?:시|군|구)$/.test(parts[1] ?? '') ? [parts[1], /구$/.test(parts[2] ?? '') ? parts[2] : ''].filter(Boolean).join(' ') : '';
  return '/api/hospitals?' + new URLSearchParams({ mode: 'detail', hpid: hospital.id, region, district });
}
