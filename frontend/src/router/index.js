import { createRouter, createWebHistory } from 'vue-router'
import LoginView from '../views/LoginView.vue'
import ClientPortal from '../views/ClientPortal.vue'
import LawyerWorkbench from '../views/LawyerWorkbench.vue'
import AdminConsole from '../views/AdminConsole.vue'

const routes = [
  { path: '/', redirect: '/login' },
  { path: '/login', component: LoginView },
  { path: '/client', component: ClientPortal, meta: { roles: ['client', 'admin'] } },
  { path: '/lawyer', component: LawyerWorkbench, meta: { roles: ['lawyer', 'admin'] } },
  { path: '/admin', component: AdminConsole, meta: { roles: ['admin'] } }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to) => {
  if (to.path === '/login') return true
  const token = localStorage.getItem('token')
  const user = JSON.parse(localStorage.getItem('user') || 'null')
  if (!token || !user) return '/login'
  const allowed = to.meta?.roles
  if (allowed && !allowed.includes(user.role)) {
    if (user.role === 'lawyer') return '/lawyer'
    if (user.role === 'admin') return '/admin'
    return '/client'
  }
  return true
})

export default router
