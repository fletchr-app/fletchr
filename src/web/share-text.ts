import { t } from '@/i18n'
import { joinUrl, OFFICIAL_HOST } from '@/lib/app-link'
import { formatCode } from '@/lib/codes'
import { untilDate } from '@/lib/team-admin'

/**
 * The text a coach pastes into a message: an invite to the team, or the code that hands a profile over. A link on
 * fletchr.de only leads to the official server, so a self-hosted one gets the text without it (as the app does).
 */
export function codeText(kind: 'invite' | 'claim', team: string, code: string, expiresAt: string, locale: string): string {
  const words = { team, code: formatCode(code), until: untilDate(expiresAt, locale) }
  const key = kind === 'invite' ? 'teams.inviteText' : 'teams.claimText'
  return window.location.host === OFFICIAL_HOST ? t(`${key}Link`, { ...words, link: joinUrl(code) }) : t(key, words)
}

/** Copy to the clipboard; false when the browser refused. */
export async function copy(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    return false
  }
}
