import { ref, watch } from 'vue'

import { i18n, type Language } from '@/i18n'
import { systemLanguage } from '@/lib/language'
import { localStore } from '@/lib/local-store'

export { systemLanguage }
export type LanguageMode = 'system' | Language

const KEY = 'language'
const mode = ref<LanguageMode>('system')

function apply() {
  const language = mode.value === 'system' ? systemLanguage() : mode.value
  i18n.global.locale.value = language
  document.documentElement.lang = language
}

/** Applies the phone's language now and the saved choice once it is read. Call once at startup. */
export function initLanguage() {
  apply()
  watch(mode, apply)
  void localStore.get(KEY).then((saved) => {
    if (saved === 'system' || saved === 'en' || saved === 'de') mode.value = saved
  })
}

export function useLocale() {
  return {
    mode,
    setMode: (next: LanguageMode) => {
      mode.value = next
      void localStore.set(KEY, next)
    },
  }
}
