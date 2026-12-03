import { describe, expect, it } from 'vitest';

import { awardedBadge, pushTarget } from './push-target';

const context = { userId: 7, hasLocalSession: (id: string) => id === 'mine' };
const base = { user: '7' };

describe('pushTarget', () => {
  it('opens the photo or clip a note is about', () => {
    expect(pushTarget({ ...base, type: 'note', note: '3', media: '12', session: 'mine' }, context)).toBe('/media/12');
  });

  it('opens my own session from the log, another one from the server', () => {
    expect(pushTarget({ ...base, type: 'note', session: 'mine' }, context)).toBe('/training/mine');
    expect(pushTarget({ ...base, type: 'note', session: '5f0c-aa' }, context)).toBe('/sessions/5f0c-aa');
  });

  it('opens the event of a note, or the training list when it is about nothing', () => {
    expect(pushTarget({ ...base, type: 'note', event: '9' }, context)).toBe('/events/9');
    expect(pushTarget({ ...base, type: 'note' }, context)).toBe('/training');
  });

  it('opens an evaluation and a team', () => {
    expect(pushTarget({ ...base, type: 'evaluation', evaluation: '4' }, context)).toBe('/evaluations/4');
    expect(pushTarget({ ...base, type: 'evaluation' }, context)).toBeNull();
    expect(pushTarget({ ...base, type: 'team', team: '2' }, context)).toBe('/team/2');
    expect(pushTarget({ ...base, type: 'team' }, context)).toBe('/team');
  });

  it('opens the friends screen for a request and the profile for an acceptance', () => {
    expect(pushTarget({ ...base, type: 'friend_request', request: '7' }, context)).toBe('/friends');
    expect(pushTarget({ ...base, type: 'friend_accepted', friend: '42' }, context)).toBe('/archers/42');
    expect(pushTarget({ ...base, type: 'friend_accepted', friend: '../x' }, context)).toBe('/friends');
    expect(pushTarget({ ...base, type: 'badge', badge: '3' }, context)).toBe('/you');
    expect(pushTarget({ ...base, type: 'homework', homework: 'a-1' }, context)).toBe('/homework/a-1');
    expect(pushTarget({ ...base, type: 'club', team: '4' }, context)).toBe('/you'); // the moved row is on the profile
  });

  it('opens the comments of the session a thumb or comment is about', () => {
    expect(pushTarget({ ...base, type: 'thumb', session: 'mine' }, context)).toBe('/training/mine?comments=1');
    expect(pushTarget({ ...base, type: 'comment', session: '5f0c-aa', comment: 'c1' }, context)).toBe('/sessions/5f0c-aa?comments=1');
    expect(pushTarget({ ...base, type: 'comment' }, context)).toBeNull();
  });

  it('ignores a notification for another account, or when nobody is signed in', () => {
    expect(pushTarget({ type: 'note', user: '8' }, context)).toBeNull();
    expect(pushTarget({ type: 'note' }, context)).toBeNull();
    expect(pushTarget({ ...base, type: 'note' }, { ...context, userId: null })).toBeNull();
  });

  it('puts nothing odd into a route', () => {
    expect(pushTarget({ ...base, type: 'note', media: '../settings' }, context)).toBe('/training');
    expect(pushTarget({ ...base, type: 'evaluation', evaluation: '4/../x' }, context)).toBeNull();
    expect(pushTarget({ ...base, type: 'other' }, context)).toBeNull();
    expect(pushTarget({ ...base, type: 'note', media: 12 }, context)).toBe('/training');
  });
});

describe('awardedBadge', () => {
  it('is the badge of an award, and nothing for other notifications or an odd id', () => {
    expect(awardedBadge({ ...base, type: 'badge', badge: '3' })).toBe(3);
    expect(awardedBadge({ ...base, type: 'badge' })).toBeNull();
    expect(awardedBadge({ ...base, type: 'badge', badge: '3/x' })).toBeNull();
    expect(awardedBadge({ ...base, type: 'team', badge: '3' })).toBeNull();
  });
});
