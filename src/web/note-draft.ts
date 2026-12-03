import type { components } from '@/lib/api-types'

export type Note = components['schemas']['Note']
export type NoteDraft = { body: string; visibility: NonNullable<Note['visibility']> }
