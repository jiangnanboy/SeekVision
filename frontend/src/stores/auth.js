import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '../api'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem('videorag_token') || '')
  const username = ref(localStorage.getItem('videorag_user') || '')

  const isLoggedIn = computed(() => !!token.value)

  async function login(user, pass) {
    const res = await api.post('/auth/login', { username: user, password: pass })
    token.value = res.data.access_token
    username.value = res.data.username
    localStorage.setItem('videorag_token', token.value)
    localStorage.setItem('videorag_user', username.value)
    return res.data
  }

  async function register(user, pass) {
    const res = await api.post('/auth/register', { username: user, password: pass })
    token.value = res.data.access_token
    username.value = res.data.username
    localStorage.setItem('videorag_token', token.value)
    localStorage.setItem('videorag_user', username.value)
    return res.data
  }

  function logout() {
    token.value = ''
    username.value = ''
    localStorage.removeItem('videorag_token')
    localStorage.removeItem('videorag_user')
  }

  return { token, username, isLoggedIn, login, register, logout }
})
