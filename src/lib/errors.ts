import { t } from '@/i18n';

// DRF errors look like {detail: "..."} or {field: ["..."]}. Some carry a `code` for the app next to the text: that is not shown.
export function errorMessage(error: unknown): string {
  if (error && typeof error === 'object') {
    const parts = Object.entries(error as Record<string, unknown>)
      .filter(([key, v]) => !(key === 'code' && typeof v === 'string')) // a field `code` has a list of messages
      .flatMap(([, v]) => (Array.isArray(v) ? v : [v]));
    const text = parts.filter((p) => typeof p === 'string').join(' ');
    if (text) return text;
  }
  return t('errors.generic');
}
