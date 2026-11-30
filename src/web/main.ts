import { IonicVue } from '@ionic/vue'
import { createApp } from 'vue'

import '@ionic/vue/css/core.css'
import '@ionic/vue/css/normalize.css'
import '@ionic/vue/css/structure.css'
import '@ionic/vue/css/typography.css'
import '@ionic/vue/css/palettes/dark.class.css'

import { i18n } from '@/i18n'
import { systemLanguage } from '@/lib/language'
import '@/assets/main.css'

import WebApp from './WebApp.vue'
import { router } from './router'
import { initWebTheme } from './theme'
import './web.css'

// The coach tools in the browser (specs/design/web-coach-tools.md). Nothing here may import a Capacitor plugin, directly or
// through a composable of the phone app: the bundle is checked for it (npm run build-web).
const language = systemLanguage()
i18n.global.locale.value = language
document.documentElement.lang = language
initWebTheme()

createApp(WebApp).use(IonicVue).use(router).use(i18n).mount('#app')
