import { ref, computed } from 'vue'

// State disimpan di luar fungsi biar dibagi (shared) ke semua komponen/route
const token = ref(localStorage.getItem('token') || null)
const user = ref(null)

export function useAuth() {
  const isAuthenticated = computed(() => Boolean(token.value))

  function login(fakeToken = 'dummy-token', userData = { name: 'User Demo' }) {
    token.value = fakeToken
    user.value = userData
    localStorage.setItem('token', fakeToken)
  }

  function logout() {
    token.value = null
    user.value = null
    localStorage.removeItem('token')
  }

  return {
    token,
    user,
    isAuthenticated,
    login,
    logout,
  }
}
