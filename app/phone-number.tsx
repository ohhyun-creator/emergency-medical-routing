import { Phone } from 'lucide-react';
import { phonePresentation } from '../lib/phone.mjs';

export default function PhoneNumber({ value, label = '' }: { value: string | null; label?: string }) {
  const phone = phonePresentation(value);
  if (!phone) return null;
  const content = <><Phone size={14}/>{label}{phone.text}</>;
  return phone.href ? <a href={phone.href}>{content}</a> : <span>{content}</span>;
}
