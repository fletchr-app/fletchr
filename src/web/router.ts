import { createRouter, createWebHistory } from 'vue-router'

import { useWebAuth } from './useWebAuth'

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
        { path: 'teams/:team/checklists', name: 'checklists', component: () => import('./pages/ChecklistsPage.vue'), props: (r) => ({ team: Number(r.params.team) }) },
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
