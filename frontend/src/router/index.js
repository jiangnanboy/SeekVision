import { createRouter, createWebHistory } from 'vue-router'
import Login from '../views/Login.vue'
import Dashboard from '../views/Dashboard.vue'
import ProjectView from '../views/ProjectView.vue'
import ChangePassword from '../views/ChangePassword.vue'

const routes = [
  { path: '/login', name: 'Login', component: Login },
  { path: '/change-password', name: 'ChangePassword', component: ChangePassword, meta: { requiresAuth: true } },
  { path: '/', name: 'Dashboard', component: Dashboard, meta: { requiresAuth: true } },
  { path: '/project/:id', name: 'Project', component: ProjectView, meta: { requiresAuth: true } },
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// Auth guard
router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('videorag_token')
  const mustChange = localStorage.getItem('videorag_must_change') === '1'

  if (to.meta.requiresAuth && !token) {
    next('/login')
  } else if (to.path === '/login' && token) {
    next('/')
  } else if (mustChange && to.path !== '/change-password') {
    // 使用默认密码/首次登录：强制先改密
    next('/change-password')
  } else if (!mustChange && to.path === '/change-password') {
    next('/')
  } else {
    next()
  }
})

export default router
