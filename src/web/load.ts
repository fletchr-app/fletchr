import { t } from '@/i18n'
import { errorMessage } from '@/lib/errors'

/**
 * One API call of a page: the data, or the message to show (the server's error, or "not reachable"). The pages of the
 * browser load once and show the message in place; there is no connection banner as in the app.
 */
export async function load<T>(call: () => Promise<{ data?: T; error?: unknown }>): Promise<{ data: T } | { error: string }> {
  try {
    const { data, error } = await call()
    return data !== undefined ? { data } : { error: errorMessage(error) }
  } catch {
    return { error: t('common.serverNotReachable') }
  }
}
