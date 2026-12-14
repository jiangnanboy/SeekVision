<template>
  <div class="login-page">
    <div class="login-card card">
      <h1>🔍 觅影</h1>
      <p>可视化检索系统 — 觅你所见，搜你所想</p>

      <div v-if="error" class="toast toast-error" style="position:static;margin-bottom:16px">
        {{ error }}
      </div>

      <form @submit.prevent="handleSubmit">
        <div class="form-group">
          <label>用户名</label>
          <input v-model="form.username" class="input" placeholder="请输入用户名" required />
        </div>
        <div class="form-group">
          <label>密码</label>
          <div style="position:relative">
            <input v-model="form.password" class="input" :type="showPassword ? 'text' : 'password'" placeholder="请输入密码" required style="padding-right:60px" />
            <button type="button" class="btn btn-outline btn-sm" @click="showPassword = !showPassword"
                    style="position:absolute;right:6px;top:50%;transform:translateY(-50%);padding:4px 10px">
              {{ showPassword ? '隐藏' : '显示' }}
            </button>
          </div>
        </div>

        <button type="submit" class="btn btn-primary" style="width:100%;justify-content:center" :disabled="loading">
          <span v-if="loading" class="spinner" style="width:18px;height:18px"></span>
          <span v-else>{{ isRegister ? '注册' : '登录' }}</span>
        </button>
      </form>

      <p style="text-align:center;margin-top:20px">
        {{ isRegister ? '已有账号？' : '没有账号？' }}
        <a href="#" @click.prevent="isRegister = !isRegister; error = ''">
          {{ isRegister ? '去登录' : '去注册' }}
        </a>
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

const isRegister = ref(false)
const loading = ref(false)
const error = ref('')
const showPassword = ref(false)

const form = ref({
  username: '',
  password: ''
})

async function handleSubmit() {
  if (!form.value.username || !form.value.password) {
    error.value = '请填写用户名和密码'
    return
  }
  loading.value = true
  error.value = ''
  try {
    if (isRegister.value) {
      await auth.register(form.value.username, form.value.password)
    } else {
      await auth.login(form.value.username, form.value.password)
    }
    router.push('/')
  } catch (e) {
    error.value = e.response?.data?.detail || '操作失败，请重试'
  } finally {
    loading.value = false
  }
}
</script>
