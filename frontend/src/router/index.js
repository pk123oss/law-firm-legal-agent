import { createRouter, createWebHistory } from 'vue-router'
import LoginView from '../views/LoginView.vue'
import ClientPortal from '../views/ClientPortal.vue'
import LawyerWorkbench from '../views/LawyerWorkbench.vue'
import AdminConsole from '../views/AdminConsole.vue'

const routes = [
  { path: '/', redirect: '/login' },
  { path: '/login', component: LoginView },
  { path: '/client', component: ClientPortal },
  { path: '/lawyer', component: LawyerWorkbench },
  { path: '/admin', component: AdminConsole }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

export default router
