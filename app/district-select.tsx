import { districtDirectory } from '../lib/regions.mjs';
const districts: Record<string, string> = districtDirectory;



export default function DistrictSelect({ region, value, onChange, disabled }: {
  region: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
}) {
  const options = districts[region]?.split(' ').map(name => name.replace('/', ' ')) ?? [];
  return (
    <label>
      <span>시·군·구</span>
      <select value={value} disabled={disabled || options.length === 0} onChange={event => onChange(event.target.value)}>
        <option value="">전체</option>
        {options.map(name => <option key={name} value={name}>{name}</option>)}
      </select>
    </label>
  );
}
