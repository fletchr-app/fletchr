import {
  barbell, book, bulb, checkmarkCircle, compass, diamond, earth, eye, fitness, flag, flame, flash, footsteps, happy, heart, key, leaf, locate,
  medal, people, ribbon, rocket, school, shieldCheckmark, sparkles, star, sunny, thumbsUp, time, trophy,
} from 'ionicons/icons';

import catalogue from '../../shared/badges.json';

import type { components } from './api-types';

// Badges the coaches of a team make and award (specs/design/checklists-and-badges.md, #194). The server checks icon and colour
// against the same list (shared/badges.json); the colours are CSS variables in main.css, one per theme.
export type Badge = components['schemas']['Badge'];
export type HeldBadge = components['schemas']['HeldBadge'];
export type BadgeDraft = { id: number | null; name: string; description: string; icon: string; color: string };

const ICONS: Record<string, string> = {
  ribbon, medal, trophy, star, 'shield-checkmark': shieldCheckmark, 'checkmark-circle': checkmarkCircle, flag, rocket, flash, flame, heart, leaf,
  sunny, school, book, compass, eye, locate, fitness, barbell, people, happy, 'thumbs-up': thumbsUp, sparkles, diamond, key, earth, footsteps,
  time, bulb,
};

export const BADGE_ICONS: string[] = catalogue.icons;
export const BADGE_COLORS: string[] = catalogue.colors;

/** The Ionicons svg of a badge icon; a name the app does not know (a newer server) shows as a ribbon. */
export function badgeIcon(name: string): string {
  return ICONS[name] ?? ribbon;
}

/** The CSS colour of a badge; an unknown one is grey. */
export function badgeColor(name: string): string {
  return `var(--badge-${BADGE_COLORS.includes(name) ? name : 'gray'})`;
}

export function badgeDraft(badge?: Badge): BadgeDraft {
  return badge
    ? { id: badge.id, name: badge.name, description: badge.description ?? '', icon: badge.icon, color: badge.color }
    : { id: null, name: '', description: '', icon: BADGE_ICONS[0]!, color: BADGE_COLORS[0]! };
}

export function badgeBody(draft: BadgeDraft) {
  return { name: draft.name.trim(), description: draft.description.trim(), icon: draft.icon, color: draft.color };
}

/** The badges a coach can still award to someone: those they do not have yet. */
export function awardable(badges: Badge[], archer: number): Badge[] {
  return badges.filter((b) => !b.holders.includes(archer));
}
