import { alertController } from '@ionic/vue'

import { t } from '@/i18n'

/** Ask before a step; true when the button with `role` was pressed. */
export async function confirm(header: string, message: string, button: string, role: 'destructive' | 'confirm' = 'confirm'): Promise<boolean> {
  const alert = await alertController.create({ header, message, buttons: [{ text: t('common.cancel'), role: 'cancel' }, { text: button, role }] })
  await alert.present()
  return (await alert.onDidDismiss()).role === role
}
