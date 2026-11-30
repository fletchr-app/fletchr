import { createRouter, createWebHistory, type RouteLocationNormalized } from 'vue-router'

import { useWebAuth } from './useWebAuth'

const team = (r: RouteLocationNormalized) => ({ team: Number(r.params.team) })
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
