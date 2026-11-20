export function phonePresentation(value) {
  if (typeof value !== 'string' || !value.trim()) return null;
  return {
    text: value,
    href: /^[+\d() -]{6,24}$/.test(value) ? 'tel:' + value.replace(/[^+\d]/g, '') : null,
  };
}
