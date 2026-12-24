<template>
  <div style="min-height: 100vh; display: flex; align-items: center; justify-content: center; background: linear-gradient(135deg, #1b2a4a 0%, #2c4875 100%);">
    <el-card style="width: 420px; border-radius: 12px;">
      <template #header>
        <div style="text-align: center;">
          <h2 style="margin: 0; color: #1b2a4a;">律所法律服务智能体系统</h2>
          <p style="margin: 6px 0 0; font-size: 13px; color: #606266;">Ollama 私有化部署 · RAG 法条溯源 · LangGraph 审查</p>
        </div>
      </template>

      <el-form :model="form" label-position="top" @submit.prevent="handleLogin">
        <el-form-item label="账号 / 律师工号">
          <el-input v-model="form.account" placeholder="例如 client_demo / L001 / admin" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="form.password" type="password" show-password placeholder="请输入密码" />
        </el-form-item>
        <el-button type="primary" style="width: 100%;" :loading="loading" @click="handleLogin">登 录</el-button>
      </el-form>

      <el-divider>演示账号快捷填充</el-divider>
      <div style="display: flex; gap: 8px; justify-content: center;">
        <el-button size="small" @click="fill('client_demo', 'client123')">客户端</el-button>
        <el-button size="small" type="success" @click="fill('L001', 'lawyer123')">律师工作台</el-button>
        <el-button size="small" type="warning" @click="fill('admin', 'admin123')">管理后台</el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'

const router = useRouter()
const loading = ref(false)
const form = reactive({ account: '', password: '' })

const fill = (account, password) => {
  form.account = account
  form.password = password
}

const handleLogin = async () => {
  if (!form.account || !form.password) return ElMessage.warning('请输入账号和密码')
  loading.value = true
  try {
    const { data } = await api.post('/auth/login', form)
    localStorage.setItem('token', data.access_token)
    localStorage.setItem('user', JSON.stringify(data.user))
    ElMessage.success(`欢迎，${data.user.full_name}`)
    if (data.user.role === 'lawyer') router.push('/lawyer')
    else if (data.user.role === 'admin') router.push('/admin')
    else router.push('/client')
  } catch (err) {
    ElMessage.error(err.response?.data?.detail || '登录失败')
  } finally {
    loading.value = false
  }
}
</script>
