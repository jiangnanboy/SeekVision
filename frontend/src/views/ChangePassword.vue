<template>
  <div class="login-page">
    <div class="login-card card">
      <h1>🔒 修改密码</h1>
      <p style="color:var(--text-muted)">为保障安全，首次登录（或使用默认密码）后请修改密码</p>

      <div v-if="error" class="toast toast-error" style="position:static;margin-bottom:16px">
        {{ error }}
      </div>

      <form @submit.prevent="handleSubmit">
        <div class="form-group">
          <label>原密码</label>
          <input v-model="form.oldPassword" class="input" type="password" placeholder="请输入原密码" required />
        </div>
        <div class="form-group">
          <label>新密码（至少 4 位）</label>
          <input v-model="form.newPassword" class="input" type="password" placeholder="请输入新密码" required />
        </div>
        <div class="form-group">
          <label>确认新密码</label>
          <input v-model="form.confirmPassword" class="input" type="password" placeholder="再次输入新密码" required />
        </div>

        <button type="submit" class="btn btn-primary" style="width:100%;justify-content:center" :disabled="loading">
          <span v-if="loading" class="spinner" style="width:18px;height:18px"></span>
          <span v-else>确认修改</span>
        </button>
      </form>

      <p style="text-align:center;margin-top:20px">
        <a href="#" @click.prevent="doLogout">退出登录</a>
      </p>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()

const loading = ref(false)
const error = ref('')

const form = ref({
  oldPassword: '',
  newPassword: '',
  confirmPassword: ''
})

async function handleSubmit() {
  if (form.value.newPassword !== form.value.confirmPassword) {
    error.value = '两次输入的新密码不一致'
    return
  }
  if (form.value.newPassword.length < 4) {
    error.value = '新密码至少 4 位'
    return
  }
  loading.value = true
  error.value = ''
  try {
    await auth.changePassword(form.value.oldPassword, form.value.newPassword)
    router.push('/')
  } catch (e) {
    error.value = e.response?.data?.detail || '修改失败，请重试'
  } finally {
    loading.value = false
  }
}

function doLogout() {
  auth.logout()
  router.push('/login')
}
</script>
