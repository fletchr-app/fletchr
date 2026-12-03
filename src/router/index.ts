import { createRouter, createWebHistory } from '@ionic/vue-router'
import type { RouteLocationNormalized } from 'vue-router'

import { authReady, useAuth } from '@/composables/useAuth'

declare module 'vue-router' {
  interface RouteMeta {
    title: string
    /** 'in': signed in, or using the app without an account (local). 'account': needs an account on a server. 'out': not signed in (also open to local, to sign in later). Otherwise open to everybody. */
    auth?: 'in' | 'account' | 'out'
    /** A top-level screen, reached from the tab bar. */
    tab?: boolean
  }
}

/** Your own profile is the Du tab (specs/design/one-profile.md). */
function ownToYou(to: RouteLocationNormalized) {
  const { userId } = useAuth()
  if (userId.value !== null && String(to.params.id) === String(userId.value)) return '/you'
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'home', component: () => import('@/views/FeedView.vue'), meta: { title: 'Fletchr', auth: 'in', tab: true } },
    { path: '/you', component: () => import('@/views/YouView.vue'), meta: { title: 'You', auth: 'in', tab: true } },
    { path: '/join-team', component: () => import('@/views/JoinTeamView.vue'), meta: { title: 'Join a team', auth: 'account' } },
    { path: '/training', component: () => import('@/views/TrainingListView.vue'), meta: { title: 'Training', auth: 'in' } },
    { path: '/training/new', component: () => import('@/views/NewSessionView.vue'), meta: { title: 'New session', auth: 'in' } },
    { path: '/training/:id', component: () => import('@/views/TrainingSessionView.vue'), meta: { title: 'Session', auth: 'in' } },
    { path: '/events/:id', component: () => import('@/views/EventView.vue'), meta: { title: 'Training', auth: 'account' } },
    { path: '/local-media/:id', component: () => import('@/views/LocalMediaView.vue'), meta: { title: 'Photo or video', auth: 'in' } },
    { path: '/media/:id', component: () => import('@/views/MediaPlayerView.vue'), meta: { title: 'Photo or video', auth: 'in' } },
    { path: '/media', component: () => import('@/views/MediaView.vue'), meta: { title: 'Photos', auth: 'in' } },
    { path: '/training/:id/details', component: () => import('@/views/SessionDetailsView.vue'), meta: { title: 'Session notes', auth: 'in' } },
    { path: '/training/:id/notes', component: () => import('@/views/SessionNotesView.vue'), meta: { title: 'Notes', auth: 'in' } },
    { path: '/training/:id/gear', component: () => import('@/views/SessionGearView.vue'), meta: { title: 'Equipment', auth: 'in' } },
    { path: '/training/:id/setup', component: () => import('@/views/EndSetupView.vue'), meta: { title: 'End setup', auth: 'in' } },
    { path: '/training/:id/end', component: () => import('@/views/EndEntryView.vue'), meta: { title: 'Arrows', auth: 'in' } },
    { path: '/profile', component: () => import('@/views/ProfileView.vue'), meta: { title: 'Profile', auth: 'account' } },
    { path: '/account', component: () => import('@/views/AccountView.vue'), meta: { title: 'Account', auth: 'account' } },
    { path: '/friends', component: () => import('@/views/FriendsView.vue'), meta: { title: 'Friends', auth: 'account' } },
    { path: '/privacy', component: () => import('@/views/PrivacyView.vue'), meta: { title: 'Your data', auth: 'account' } },
    { path: '/stats', component: () => import('@/views/StatsView.vue'), meta: { title: 'Statistics', auth: 'in', tab: true } },
    { path: '/archers/:id/stats', component: () => import('@/views/StatsView.vue'), meta: { title: 'Statistics', auth: 'account' } },
    { path: '/stats/heatmap', component: () => import('@/views/StatsHeatmapView.vue'), meta: { title: 'Heatmap', auth: 'in' } },
    { path: '/archers/:id/stats/heatmap', component: () => import('@/views/StatsHeatmapView.vue'), meta: { title: 'Heatmap', auth: 'account' } },
    { path: '/sync', component: () => import('@/views/SyncView.vue'), meta: { title: 'Upload status', auth: 'in' } },
    { path: '/sessions/:id', component: () => import('@/views/SessionDetailView.vue'), meta: { title: 'Session', auth: 'account' } },
    { path: '/team', component: () => import('@/views/TeamListView.vue'), meta: { title: 'Team', auth: 'account', tab: true } },
    { path: '/team/:id', component: () => import('@/views/TeamManageView.vue'), meta: { title: 'Team', auth: 'account' } },
    { path: '/team/:id/agenda', component: () => import('@/views/AgendaView.vue'), meta: { title: 'Schedule', auth: 'account' } },
    { path: '/team/:id/checklists', component: () => import('@/views/ChecklistTemplatesView.vue'), meta: { title: 'Checklists', auth: 'account' } },
    { path: '/team/:id/badges', component: () => import('@/views/TeamBadgesView.vue'), meta: { title: 'Badges', auth: 'account' } },
    { path: '/team/:id/checklists/:template/grid', component: () => import('@/views/ChecklistGridView.vue'), meta: { title: 'Checklist grid', auth: 'account' } },
    { path: '/checklists/:uid', component: () => import('@/views/ChecklistView.vue'), meta: { title: 'Checklist', auth: 'account' } },
    { path: '/team/:id/homework', component: () => import('@/views/TeamHomeworkView.vue'), meta: { title: 'Homework', auth: 'account' } },
    { path: '/homework/new', component: () => import('@/views/NewHomeworkView.vue'), meta: { title: 'New homework', auth: 'account' } },
    { path: '/homework/groups/:group', component: () => import('@/views/HomeworkGroupView.vue'), meta: { title: 'Homework', auth: 'account' } },
    { path: '/homework/:uid', component: () => import('@/views/HomeworkView.vue'), meta: { title: 'Homework', auth: 'account' } },
    { path: '/archers/:id/homework', component: () => import('@/views/ArcherHomeworkView.vue'), meta: { title: 'Homework', auth: 'account' } },
    { path: '/team/:id/forms', component: () => import('@/views/EvaluationFormsView.vue'), meta: { title: 'Evaluation forms', auth: 'account' } },
    { path: '/team/:id/ranking', component: () => import('@/views/TeamRankingView.vue'), meta: { title: 'Compare archers', auth: 'account' } },
    { path: '/team/:id/progress', component: () => import('@/views/TeamProgressView.vue'), meta: { title: 'Team ratings', auth: 'account' } },
    { path: '/evaluate', component: () => import('@/views/EvaluationEditView.vue'), meta: { title: 'Evaluation', auth: 'account' } },
    { path: '/evaluations/:id', component: () => import('@/views/EvaluationView.vue'), meta: { title: 'Evaluation', auth: 'account' } },
    { path: '/archers/:id/evaluations', component: () => import('@/views/EvaluationListView.vue'), meta: { title: 'Evaluations', auth: 'account' } },
    { path: '/archers/:id/progress', component: () => import('@/views/ProgressView.vue'), meta: { title: 'Progress', auth: 'account' } },
    { path: '/archers/:id/equipment', component: () => import('@/views/ArcherEquipmentView.vue'), meta: { title: 'Archer equipment', auth: 'account' } },
    { path: '/archers/:id/details', component: () => import('@/views/ArcherDetailsView.vue'), meta: { title: 'Archer details', auth: 'account' } },
    { path: '/archers/:id/sessions', component: () => import('@/views/ArcherTrainingsView.vue'), meta: { title: 'Archer sessions', auth: 'account' } },
    { path: '/archers/:id/achievements', component: () => import('@/views/AchievementsView.vue'), meta: { title: 'Achievements', auth: 'account' } },
    { path: '/archers/:id/notes', component: () => import('@/views/ArcherNotesView.vue'), meta: { title: 'Coach notes', auth: 'account' } },
    { path: '/archers/:id', component: () => import('@/views/ArcherProfileView.vue'), meta: { title: 'Archer', auth: 'account' }, beforeEnter: ownToYou },
    { path: '/archers/:id/cards', component: () => import('@/views/PersonSessionsView.vue'), meta: { title: 'Sessions', auth: 'account' } },
    { path: '/equipment', component: () => import('@/views/EquipmentListView.vue'), meta: { title: 'Equipment', auth: 'in' } },
    { path: '/equipment/bows/:id', component: () => import('@/views/BowView.vue'), meta: { title: 'Bow', auth: 'in' } },
    { path: '/equipment/arrow-sets/:id', component: () => import('@/views/ArrowSetView.vue'), meta: { title: 'Arrow set', auth: 'in' } },
    { path: '/sign-in', component: () => import('@/views/SignInView.vue'), meta: { title: 'Sign in', auth: 'out' } },
    { path: '/sign-in/custom', component: () => import('@/views/SignInCustomView.vue'), meta: { title: 'Custom server', auth: 'out' } },
    { path: '/sign-in/custom/register', component: () => import('@/views/RegisterView.vue'), props: { custom: true }, meta: { title: 'Join with invite code', auth: 'out' } },
    { path: '/sign-in/custom/reset-password', component: () => import('@/views/ResetPasswordView.vue'), props: { custom: true }, meta: { title: 'Reset password', auth: 'out' } },
    { path: '/register', component: () => import('@/views/RegisterView.vue'), meta: { title: 'Join with invite code', auth: 'out' } },
    { path: '/reset-password', component: () => import('@/views/ResetPasswordView.vue'), meta: { title: 'Reset password', auth: 'out' } },
    { path: '/settings', component: () => import('@/views/SettingsView.vue'), meta: { title: 'Settings', auth: 'in', tab: true } },
    { path: '/settings/data', component: () => import('@/views/LocalDataView.vue'), meta: { title: 'Your data', auth: 'in' } },
    { path: '/settings/whats-new', component: () => import('@/views/WhatsNewView.vue'), meta: { title: "What's new", auth: 'in' } },
    { path: '/settings/blocked', component: () => import('@/views/BlockedView.vue'), meta: { title: 'Blocked people', auth: 'account' } },
    { path: '/settings/about', component: () => import('@/views/SettingsAboutView.vue'), meta: { title: 'About', auth: 'in' } },
    { path: '/:rest(.*)*', redirect: '/' },
  ],
})

router.beforeEach(async (to) => {
  await authReady()
  const { status } = useAuth()
  if (to.meta.auth === 'in' && status.value !== 'signedIn' && status.value !== 'local') return '/sign-in'
  if (to.meta.auth === 'account') {
    if (status.value === 'local') return '/'
    if (status.value !== 'signedIn') return '/sign-in'
  }
  if (to.meta.auth === 'out' && status.value === 'signedIn') return '/'
})

export default router
