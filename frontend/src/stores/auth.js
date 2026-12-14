import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '../api'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem('videorag_token') || '')
  const username = ref(localStorage.getItem('videorag_user') || '')
  const mustChangePassword = ref(localStorage.getItem('videorag_must_change') === '1')

  const isLoggedIn = computed(() => !!token.value)

  function persist() {
    localStorage.setItem('videorag_token', token.value)
    localStorage.setItem('videorag_user', username.value)
    localStorage.setItem('videorag_must_change', mustChangePassword.value ? '1' : '0')
  }

  async function login(user, pass) {
    const res = await api.post('/auth/login', { username: user, password: pass })
    token.value = res.data.access_token
    username.value = res.data.username
    mustChangePassword.value = !!res.data.must_change_password
    persist()
    return res.data
  }

  async function register(user, pass) {
    const res = await api.post('/auth/register', { username: user, password: pass })
    token.value = res.data.access_token
    username.value = res.data.username
    mustChangePassword.value = !!res.data.must_change_password
    persist()
    return res.data
  }

  async function changePassword(oldPass, newPass) {
    await api.post('/auth/change-password', { old_password: oldPass, new_password: newPass })
    mustChangePassword.value = false
    persist()
  }

  function logout() {
    token.value = ''
    username.value = ''
    mustChangePassword.value = false
    localStorage.removeItem('videorag_token')
    localStorage.removeItem('videorag_user')
    localStorage.removeItem('videorag_must_change')
  }

  return { token, username, mustChangePassword, isLoggedIn, login, register, changePassword, logout }
})
