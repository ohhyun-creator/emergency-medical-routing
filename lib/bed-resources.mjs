function bedTimestamp(value) {
  const match = typeof value === 'string' && value.match(/^(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})?$/);
  if (!match) return null;
  const seconds = match[6] ?? '00';
  const timestamp = Date.parse(`${match[1]}-${match[2]}-${match[3]}T${match[4]}:${match[5]}:${seconds}+09:00`);
  if (!Number.isFinite(timestamp)) return null;
  // Date.parse can silently normalize impossible dates such as February 30.
  const normalized = new Date(timestamp + 9 * 3600000).toISOString().replace(/\D/g, '').slice(0, 14);
  return normalized === match.slice(1, 6).join('') + seconds ? timestamp : null;
}

export function isRecentBedUpdate(value, now = Date.now()) {
  const timestamp = bedTimestamp(value);
  if (timestamp === null) return false;
  const age = now - timestamp;
  return age >= -120000 && age <= 1800000;
}

/** @returns {'unknown' | 'unverified' | 'stale' | 'available' | 'limited'} */
export function bedStatus(hospital, now = Date.now()) {
  const hasValues = [hospital.er, hospital.icu, hospital.or].some(value => typeof value === 'number') ||
    Object.values(hospital.resources ?? {}).some(resource => resource.value !== null);
  if (!hasValues) return 'unknown';
  const timestamp = bedTimestamp(hospital.updated);
  if (timestamp === null || timestamp > now + 120000) return 'unverified';
  if (!isRecentBedUpdate(hospital.updated, now)) return 'stale';
  if (hospital.er === null) return 'unknown';
  return hospital.er > 0 ? 'available' : 'limited';
}

// NEMC real-time availability fields and their corresponding HVS baseline fields.
/** @type {Array<[string, Array<[string, string, number?, string?]>]>} */
export const resourceGroups = [
  ['응급실', [
    ['hvec', '일반 응급실', 1], ['hv28', '소아 응급실', 2], ['hv29', '응급실 음압 격리', 3], ['hv30', '응급실 일반 격리', 4],
    ['hv13', '격리진료구역 음압 격리', 46], ['hv14', '격리진료구역 일반 격리', 47], ['hv15', '소아 음압 격리', 48], ['hv16', '소아 일반 격리', 49],
    ['hv60', '외상소생실', 60], ['hv61', '외상환자 진료구역', 61],
  ]],
  ['중환자실', [
    ['hvicc', '일반', 17], ['hv2', '내과', 6], ['hv3', '외과', 7], ['hvncc', '신생아', 8], ['hv32', '소아', 9], ['hvcc', '신경과', 11],
    ['hv6', '신경외과', 12], ['hv8', '화상', 13], ['hv9', '외상', 14], ['hv34', '심장내과', 15], ['hvccc', '흉부외과', 16],
    ['hv35', '음압 격리', 18], ['hv31', '응급전용', 5], ['hv33', '응급전용 소아', 10], ['hv17', '응급전용 음압 격리', 50], ['hv18', '응급전용 일반 격리', 51],
  ]],
  ['입원실', [
    ['hvgc', '일반', 38], ['hv4', '정형외과'],
    ['hv36', '응급전용', 19], ['hv37', '응급전용 소아', 20], ['hv38', '외상전용', 21],
    ['hv40', '정신과 폐쇄병동', 24], ['hv41', '음압 격리', 25], ['hv19', '응급전용 음압 격리', 52], ['hv21', '응급전용 일반 격리', 53],
  ]],
  ['감염·격리 병상', [
    ['hv22', '감염병 전담 중환자실', 54], ['hv23', '감염병 전담 중환자실 음압 격리', 55], ['hv24', '중증', 56],
    ['hv25', '준중증', 57], ['hv26', '중등증', 58], ['hv27', '코호트 격리', 59],
  ]],
  ['수술·분만·처치 시설', [
    ['hvoc', '수술실', 22], ['hv39', '외상전용 수술실', 23], ['hv42', '분만실', 26], ['hv43', '화상전용 처치실', 36],
  ]],
  ['장비·이송', [
    ['hvctayn', 'CT', 27, 'hv5'], ['hvmriayn', 'MRI', 28], ['hvangioayn', '혈관촬영기', 29, 'hv7'],
    ['hvventiayn', '일반 인공호흡기', 30], ['hvventisoayn', '조산아 인공호흡기', 31], ['hv10', '소아 인공호흡기'],
    ['hvincuayn', '인큐베이터', 32, 'hv11'], ['hvcrrtayn', 'CRRT', 33], ['hvecmoayn', 'ECMO', 34],
    ['hvhypoayn', '중심체온조절유도기', 35], ['hvoxyayn', '고압산소치료기', 37], ['hvamyn', '구급차'],
  ]],
];

function availability(raw) {
  if (raw === null) return null;
  if (/^-?\d+$/.test(raw) && Number.isSafeInteger(Number(raw))) return Number(raw);
  if (/^(Y|가능)$/i.test(raw)) return true;
  if (/^(N|불가|불가능)$/i.test(raw)) return false;
  return null;
}

export function readResources(read) {
  const resources = {};
  for (const [, items] of resourceGroups) {
    for (const [key, , baseline, alias] of items) {
      const value = availability(read(key)) ?? (alias ? availability(read(alias)) : null);
      const rawStandard = baseline ? availability(read('hvs' + String(baseline).padStart(2, '0'))) : null;
      const standard = typeof rawStandard === 'number' ? rawStandard : null;
      if (value !== null || standard !== null) resources[key] = { value, standard };
    }
  }
  return resources;
}
