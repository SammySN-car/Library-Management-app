import { createRouter, createWebHistory } from 'vue-router'
import { homeFor, session } from '@/session'
import Login from '@/views/Login.vue'
import Signup from '@/views/Signup.vue'

// Each tab is its own address, so a refresh keeps your place.
const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'login', component: Login, meta: { guest: true } },
    { path: '/register', name: 'register', component: Signup, meta: { guest: true } },
    {
      path: '/admin',
      component: () => import('@/views/AdminDashboard.vue'),
      meta: { role: 'admin' },
      children: [
        { path: '', name: 'admin_dashboard', component: () => import('@/components/AdminDesk.vue') },
        { path: 'catalogue', name: 'admin_books', component: () => import('@/components/AdminBooks.vue') },
        { path: 'members', name: 'admin_members', component: () => import('@/components/AdminMembers.vue') },
        { path: 'reports', name: 'admin_reports', component: () => import('@/components/AdminReports.vue') },
      ],
    },
    {
      path: '/dashboard',
      component: () => import('@/views/UserDashboard.vue'),
      meta: { role: 'user' },
      children: [
        { path: '', name: 'user_dashboard', component: () => import('@/components/UserSearch.vue') },
        { path: 'loans', name: 'user_loans', component: () => import('@/components/UserMyBooks.vue') },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

router.beforeEach((to) => {
  const { token, role } = session()
  const signedIn = token && (role === 'admin' || role === 'user')
  if (to.meta.guest) return signedIn ? homeFor(role) : true
  const needed = to.matched.find((r) => r.meta.role)?.meta.role
  if (needed) {
    if (!signedIn) return { name: 'login' }
    if (needed !== role) return homeFor(role)
  }
  return true
})

export default router
