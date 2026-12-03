import { onBeforeUnmount, onMounted } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router'

import { t } from '@/i18n'

import { confirm } from './confirm'

/** Ask before a page with unsaved changes is left, reloaded or closed. */
export function useLeaveGuard(dirty: () => boolean, message: () => string) {
  const mayLeave = async () => !dirty() || (await confirm(t('web.unsavedHeader'), message(), t('checklist.discard'), 'destructive'))
  onBeforeRouteLeave(mayLeave)
  onBeforeRouteUpdate(mayLeave)
  const warnOnClose = (e: BeforeUnloadEvent) => {
    if (dirty()) e.preventDefault()
  }
  onMounted(() => window.addEventListener('beforeunload', warnOnClose))
  onBeforeUnmount(() => window.removeEventListener('beforeunload', warnOnClose))
}
