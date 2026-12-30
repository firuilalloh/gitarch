import { createRouter, createWebHistory } from 'vue-router'
import { useAuth } from '../composables/useAuth.js'

import LoginView from '../views/LoginView.vue'
import ProjectListView from '../views/ProjectListView.vue'
import StudioView from '../views/StudioView.vue'
import NotFoundView from '../views/NotfoundView.vue'

const routes = [
  {
    path: '/login',
    name: 'login',
    component: LoginView,
    meta: { guestOnly: true },
  },
  {
    path: '/',
    redirect: '/projects',
  },
  {
    path: '/projects',
    name: 'projects',
    component: ProjectListView,
    meta: { requiresAuth: true },
  },
  {
    path: '/studio/:id',
    name: 'studio',
    component: StudioView,
    props: true, // id project dari URL otomatis dikirim sebagai prop ke StudioView
    meta: { requiresAuth: true },
  },
  // Tangkap semua URL ngawur -> arahkan ke /projects
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: NotFoundView,
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// Navigation Guard (Proteksi Halaman)
router.beforeEach(async (to) => {
  const { isAuthenticated, restoreSession } = useAuth()
  const authenticated = isAuthenticated.value ? await restoreSession() : false

  // Validate the persisted Supabase session before entering protected pages.
  if (to.meta.requiresAuth && !authenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }

  // Signed-in users should not return to the login screen.
  if (to.meta.guestOnly && authenticated) {
    return { name: 'projects' }
  }
})

export default router
