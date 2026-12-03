import { createRouter, createWebHistory, type RouteLocationNormalized } from 'vue-router'

import { useWebAuth } from './useWebAuth'

const team = (r: RouteLocationNormalized) => ({ team: Number(r.params.team) })
const teamAndBadge = (r: RouteLocationNormalized) => ({ team: Number(r.params.team), badge: Number(r.params.badge) })
const teamAndTemplate = (r: RouteLocationNormalized) => ({ team: Number(r.params.team), template: Number(r.params.template) })

// Plain vue-router, not Ionic's: pages side by side in a shell, no stack of screens. Base /web/ (Django serves it).
export const router = createRouter({
  history: createWebHistory('/web/'),
  routes: [
    { path: '/sign-in', name: 'sign-in', component: () => import('./pages/SignInPage.vue'), meta: { public: true, title: 'web.title' } },
    {
      path: '/',
      component: () => import('./ShellLayout.vue'),
      children: [
        { path: '', name: 'home', component: () => import('./pages/HomePage.vue') },
        { path: 'teams/:team/checklists', name: 'checklists', component: () => import('./pages/ChecklistsPage.vue'), props: team },
        { path: 'teams/:team/checklists/new', name: 'checklist-new', component: () => import('./pages/ChecklistEditorPage.vue'), props: team },
        { path: 'teams/:team/checklists/:template(\\d+)', name: 'checklist-edit', component: () => import('./pages/ChecklistEditorPage.vue'), props: teamAndTemplate },
        { path: 'teams/:team/checklists/:template(\\d+)/assign', name: 'checklist-assign', component: () => import('./pages/ChecklistAssignPage.vue'), props: teamAndTemplate },
        { path: 'teams/:team/checklists/:template(\\d+)/grid', name: 'checklist-grid', component: () => import('./pages/ChecklistGridPage.vue'), props: teamAndTemplate },
        { path: 'teams/:team/evaluations', name: 'evaluations', component: () => import('./pages/EvaluationsPage.vue'), props: team },
        { path: 'teams/:team/evaluations/new', name: 'evaluation-form-new', component: () => import('./pages/EvaluationFormPage.vue'), props: team },
        { path: 'teams/:team/evaluations/:template(\\d+)', name: 'evaluation-form-edit', component: () => import('./pages/EvaluationFormPage.vue'), props: teamAndTemplate },
        { path: 'teams/:team/evaluations/:template(\\d+)/table', name: 'evaluation-table', component: () => import('./pages/EvaluationTablePage.vue'), props: teamAndTemplate },
        { path: 'teams/:team/badges', name: 'badges', component: () => import('./pages/BadgesPage.vue'), props: team },
        { path: 'teams/:team/badges/new', name: 'badge-new', component: () => import('./pages/BadgeEditorPage.vue'), props: team },
        { path: 'teams/:team/badges/holders', name: 'badge-holders', component: () => import('./pages/BadgeHoldersPage.vue'), props: team },
        { path: 'teams/:team/badges/:badge(\\d+)', name: 'badge-edit', component: () => import('./pages/BadgeEditorPage.vue'), props: teamAndBadge },
        { path: 'teams/:team/badges/:badge(\\d+)/award', name: 'badge-award', component: () => import('./pages/BadgeAwardPage.vue'), props: teamAndBadge },
        { path: 'teams/:team/homework', name: 'homework', component: () => import('./pages/HomeworkPage.vue'), props: team },
        { path: 'teams/:team/homework/new', name: 'homework-new', component: () => import('./pages/HomeworkNewPage.vue'), props: team },
        {
          path: 'teams/:team/homework/:group([0-9a-f-]{36})',
          name: 'homework-group',
          component: () => import('./pages/HomeworkGroupPage.vue'),
          props: (r: RouteLocationNormalized) => ({ ...team(r), group: String(r.params.group) }),
        },
        {
          path: 'teams/:team/notes/:archer(\\d+)?',
          name: 'notes',
          component: () => import('./pages/NotesPage.vue'),
          props: (r: RouteLocationNormalized) => ({ ...team(r), archer: r.params.archer ? Number(r.params.archer) : undefined }),
        },
        { path: 'teams/:team/members', name: 'members', component: () => import('./pages/MembersPage.vue'), props: team },
        { path: 'teams/:team/schedule', name: 'schedule', component: () => import('./pages/SchedulePage.vue'), props: team },
        { path: 'teams/:team/schedule/slots', name: 'slots', component: () => import('./pages/SlotsPage.vue'), props: team },
        {
          path: 'teams/:team/schedule/events/:event([0-9a-f-]{36})',
          name: 'event',
          component: () => import('./pages/EventPage.vue'),
          props: (r: RouteLocationNormalized) => ({ ...team(r), event: String(r.params.event) }),
        },
        { path: 'teams/:team/stats', name: 'team-stats', component: () => import('./pages/TeamStatsPage.vue'), props: team },
        {
          path: 'teams/:team/stats/archers/:archer(\\d+)',
          name: 'team-stats-archer',
          component: () => import('./pages/ArcherStatsPage.vue'),
          props: (r: RouteLocationNormalized) => ({ ...team(r), archer: Number(r.params.archer) }),
        },
        {
          path: 'teams/:team/evaluations/:template(\\d+)/archers/:archer(\\d+)',
          name: 'evaluation-archer',
          component: () => import('./pages/EvaluationArcherPage.vue'),
          props: (r: RouteLocationNormalized) => ({ ...teamAndTemplate(r), archer: Number(r.params.archer) }),
        },
      ],
    },
    { path: '/:rest(.*)*', redirect: '/' },
  ],
})

router.beforeEach(async (to) => {
  const { ready, signedIn } = useWebAuth()
  await ready()
  if (!to.meta.public && !signedIn.value) return { name: 'sign-in', query: to.fullPath !== '/' ? { next: to.fullPath } : {} }
  if (to.name === 'sign-in' && signedIn.value) return { name: 'home' }
})
