import { QueueStrategy, TextToSpeech } from '@capacitor-community/text-to-speech'
import { ref } from 'vue'

import { currentLanguage, t } from '@/i18n'
import { localStore } from '@/lib/local-store'
import type { Call } from '@/lib/speech'

// "Read scores aloud" (#179): a setting of this device, off until turned on. Speaks through the phone's text-to-speech
// (offline with an installed voice), on the media volume. A new call cuts off the one still speaking.
const KEY = 'readScores'
const LANG = { en: 'en-US', de: 'de-DE' } as const
const reading = ref(false)
let started = false

function speak(call: Call | null) {
  if (!reading.value || !call) return
  // A phone without a voice for the language says nothing; that is no reason to show an error at the target.
  TextToSpeech.speak({ text: t(call.key, call.params ?? {}), lang: LANG[currentLanguage()], queueStrategy: QueueStrategy.Flush }).catch(() => {})
}

function stop() {
  TextToSpeech.stop().catch(() => {})
}

export function useSpeech() {
  if (!started) {
    started = true
    void localStore.get(KEY).then((saved) => {
      if (saved === '1') reading.value = true
    })
  }
  return {
    reading,
    setReading(on: boolean) {
      reading.value = on
      void localStore.set(KEY, on ? '1' : '0')
      if (!on) stop()
    },
    speak,
    stop,
  }
}
