<template>
  <div class="login-shell">
    <div class="login-bg-orb orb-1"></div>
    <div class="login-bg-orb orb-2"></div>

    <div class="login-container lt-fade-up">
      <!-- 左侧品牌与能力展示区 -->
      <div class="hero-panel">
        <div class="hero-badge">
          <span class="lt-pulse-dot"></span>
          <span>本地私有化推理 · 支持模型结构与数据流透视</span>
        </div>

        <div class="hero-brand">
          <div class="hero-emblem">⚖</div>
          <div>
            <h1>律所法律服务智能体系统</h1>
            <p class="hero-sub">LegalTech AI Workspace · 安全 · 专业 · 可溯源</p>
          </div>
        </div>

        <p class="hero-desc">
          面向律所与企业法务打造的全链路智能工作台，将本地私有化法律大模型、法规知识库检索与执业律师人工复核深度融合。
        </p>

        <div class="feature-grid">
          <div class="feature-item">
            <div class="feature-icon">📚</div>
            <div>
              <div class="feature-title">RAG 法条与类案溯源</div>
              <div class="feature-text">384 维特征向量与关键词混合检索，展示法条原文</div>
            </div>
          </div>
          <div class="feature-item">
            <div class="feature-icon">🔍</div>
            <div>
              <div class="feature-title">LangGraph 合同四维审查</div>
              <div class="feature-text">条款提取 → 风险识别 → 修改建议 → 初审报告</div>
            </div>
          </div>
          <div class="feature-item">
            <div class="feature-icon">📄</div>
            <div>
              <div class="feature-title">12 类法律文书流式起草</div>
              <div class="feature-text">实时逐字输出文书初稿，同步附带证据清单</div>
            </div>
          </div>
          <div class="feature-item">
            <div class="feature-icon">🛡️</div>
            <div>
              <div class="feature-title">律师人机协同与留痕</div>
              <div class="feature-text">支持 Diff 版本对比、复核定稿与安全合规审计</div>
            </div>
          </div>
        </div>
      </div>

      <!-- 右侧登录 / 注册卡片 -->
      <div class="auth-panel">
        <div class="auth-card">
          <div class="auth-header">
            <h2>{{ mode === 'login' ? '欢迎登录工作台' : '注册客户账号' }}</h2>
            <p>{{ mode === 'login' ? '请选择角色账号登录或使用下方演示账号体验' : '创建客户门户账号，开启智能法律服务' }}</p>
          </div>

          <el-tabs v-model="mode" stretch class="auth-tabs">
            <el-tab-pane label="账号登录" name="login">
              <el-form :model="form" label-position="top" @submit.prevent="handleLogin">
                <el-form-item label="账号 / 律师工号">
                  <el-input
                    v-model="form.account"
                    size="large"
                    placeholder="例如 client_demo / L001 / admin"
                    :prefix-icon="User"
                    clearable
                  />
                </el-form-item>
                <el-form-item label="登录密码">
                  <el-input
                    v-model="form.password"
                    size="large"
                    type="password"
                    show-password
                    placeholder="请输入密码"
                    :prefix-icon="Lock"
                    @keyup.enter="handleLogin"
                  />
                </el-form-item>
                <el-button
                  type="primary"
                  size="large"
                  class="submit-btn"
                  :loading="loading"
                  @click="handleLogin"
                >
                  {{ loading ? '正在验证身份...' : '进 入 系 统' }}
                </el-button>
              </el-form>

              <div class="demo-section">
                <div class="demo-title">一键体验演示账号</div>
                <div class="demo-cards">
                  <button
                    type="button"
                    class="demo-pill"
                    :class="{ active: activeDemo === 'client' }"
                    @click="fill('client_demo', 'client123', 'client')"
                  >
                    <span class="pill-role">👤 客户咨询端</span>
                    <span class="pill-acc">client_demo</span>
                  </button>
                  <button
                    type="button"
                    class="demo-pill"
                    :class="{ active: activeDemo === 'lawyer' }"
                    @click="fill('L001', 'lawyer123', 'lawyer')"
                  >
                    <span class="pill-role">⚖️ 律师工作台</span>
                    <span class="pill-acc">工号 L001</span>
                  </button>
                  <button
                    type="button"
                    class="demo-pill"
                    :class="{ active: activeDemo === 'admin' }"
                    @click="fill('admin', 'admin123', 'admin')"
                  >
                    <span class="pill-role">⚙️ 管理后台</span>
                    <span class="pill-acc">admin</span>
                  </button>
                </div>
              </div>
            </el-tab-pane>

            <el-tab-pane label="客户注册" name="register">
              <el-form :model="regForm" label-position="top" @submit.prevent="handleRegister">
                <el-form-item label="用户名">
                  <el-input v-model="regForm.username" size="large" placeholder="请输入用户名" :prefix-icon="User" />
                </el-form-item>
                <el-row :gutter="12">
                  <el-col :span="12">
                    <el-form-item label="姓名 / 称呼">
                      <el-input v-model="regForm.full_name" size="large" placeholder="如：张先生" />
                    </el-form-item>
                  </el-col>
                  <el-col :span="12">
                    <el-form-item label="联系电话">
                      <el-input v-model="regForm.phone" size="large" placeholder="选填" />
                    </el-form-item>
                  </el-col>
                </el-row>
                <el-form-item label="设置密码">
                  <el-input
                    v-model="regForm.password"
                    size="large"
                    type="password"
                    show-password
                    placeholder="请设置登录密码"
                    :prefix-icon="Lock"
                  />
                </el-form-item>
                <el-button
                  type="primary"
                  size="large"
                  class="submit-btn"
                  :loading="loading"
                  @click="handleRegister"
                >
                  注册并登录
                </el-button>
              </el-form>
            </el-tab-pane>
          </el-tabs>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Lock, User } from '@element-plus/icons-vue'
import api from '../api'

const router = useRouter()
const mode = ref('login')
const loading = ref(false)
const activeDemo = ref('')
const form = reactive({ account: '', password: '' })
const regForm = reactive({ username: '', password: '', full_name: '', phone: '' })

const fill = (account, password, roleKey) => {
  form.account = account
  form.password = password
  activeDemo.value = roleKey
  ElMessage.info(`已填充${roleKey === 'client' ? '客户端' : roleKey === 'lawyer' ? '律师端' : '管理端'}演示账号`)
}

const handleLogin = async () => {
  if (!form.account || !form.password) return ElMessage.warning('请输入账号和密码')
  loading.value = true
  try {
    const { data } = await api.post('/auth/login', form)
    localStorage.setItem('token', data.access_token)
    localStorage.setItem('user', JSON.stringify(data.user))
    ElMessage.success(`欢迎回来，${data.user.full_name}`)
    if (data.user.role === 'lawyer') router.push('/lawyer')
    else if (data.user.role === 'admin') router.push('/admin')
    else router.push('/client')
  } finally {
    loading.value = false
  }
}

const handleRegister = async () => {
  if (!regForm.username || !regForm.password) return ElMessage.warning('请填写用户名和密码')
  loading.value = true
  try {
    await api.post('/auth/register', regForm)
    ElMessage.success('注册成功，已自动为您填充登录信息')
    form.account = regForm.username
    form.password = regForm.password
    mode.value = 'login'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-shell {
  min-height: 100vh;
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: radial-gradient(circle at 15% 20%, #1c2e56 0%, #0b1324 58%, #070d1a 100%);
}

.login-bg-orb {
  position: absolute;
  border-radius: 50%;
  filter: blur(80px);
  opacity: 0.36;
  pointer-events: none;
  animation: floatOrb 12s ease-in-out infinite alternate;
}

.orb-1 {
  width: 420px;
  height: 420px;
  background: #2b529e;
  top: -120px;
  left: -80px;
}

.orb-2 {
  width: 360px;
  height: 360px;
  background: #b58425;
  bottom: -110px;
  right: -60px;
  animation-delay: -5s;
}

@keyframes floatOrb {
  from { transform: translate(0, 0) scale(1); }
  to { transform: translate(24px, -18px) scale(1.06); }
}

.login-container {
  position: relative;
  z-index: 2;
  width: 100%;
  max-width: 1060px;
  display: grid;
  grid-template-columns: 1.12fr 0.88fr;
  gap: 36px;
  align-items: center;
}

.hero-panel {
  color: #f8fafc;
  padding: 16px 8px;
}

.hero-badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.14);
  font-size: 12px;
  color: #dbeafe;
  margin-bottom: 22px;
}

.hero-brand {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 16px;
}

.hero-emblem {
  width: 56px;
  height: 56px;
  border-radius: 16px;
  background: linear-gradient(135deg, #dfb65d 0%, #b58425 100%);
  color: #0b1324;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28px;
  flex-shrink: 0;
  box-shadow: 0 10px 28px rgba(201, 155, 59, 0.35);
}

.hero-brand h1 {
  margin: 0;
  font-size: 28px;
  font-weight: 700;
  letter-spacing: 0.4px;
}

.hero-sub {
  margin: 4px 0 0;
  font-size: 13px;
  color: #cbd5e1;
}

.hero-desc {
  font-size: 14px;
  line-height: 1.75;
  color: #94a3b8;
  margin: 0 0 26px;
}

.feature-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.feature-item {
  display: flex;
  gap: 12px;
  padding: 14px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.09);
  transition: background 0.2s ease, transform 0.2s ease;
}

.feature-item:hover {
  background: rgba(255, 255, 255, 0.09);
  transform: translateY(-2px);
}

.feature-icon {
  font-size: 20px;
  line-height: 1.2;
}

.feature-title {
  font-size: 13px;
  font-weight: 600;
  color: #f1f5f9;
  margin-bottom: 4px;
}

.feature-text {
  font-size: 12px;
  line-height: 1.5;
  color: #94a3b8;
}

.auth-panel {
  display: flex;
  justify-content: center;
}

.auth-card {
  width: 100%;
  background: rgba(255, 255, 255, 0.98);
  border-radius: 18px;
  padding: 28px 28px 24px;
  box-shadow: var(--lt-shadow-lg);
}

.auth-header h2 {
  margin: 0;
  font-size: 21px;
  color: var(--lt-text-primary);
}

.auth-header p {
  margin: 6px 0 18px;
  font-size: 13px;
  color: var(--lt-text-muted);
}

.submit-btn {
  width: 100%;
  margin-top: 6px;
  height: 44px;
  font-size: 15px;
  font-weight: 600;
  border-radius: 10px;
  background: linear-gradient(135deg, #1b2a4a 0%, #27447c 100%);
  border: none;
}

.submit-btn:hover {
  opacity: 0.95;
  transform: translateY(-1px);
  box-shadow: 0 8px 18px rgba(27, 42, 74, 0.28);
}

.demo-section {
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px dashed var(--lt-border);
}

.demo-title {
  font-size: 12px;
  color: var(--lt-text-muted);
  text-align: center;
  margin-bottom: 10px;
}

.demo-cards {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}

.demo-pill {
  border: 1px solid var(--lt-border);
  background: #f8fafc;
  border-radius: 10px;
  padding: 8px 6px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  transition: all 0.18s ease;
}

.demo-pill:hover {
  border-color: #1f3c7a;
  background: #eef3fb;
  transform: translateY(-1px);
}

.demo-pill.active {
  border-color: #c99b3b;
  background: var(--lt-gold-100);
}

.pill-role {
  font-size: 12px;
  font-weight: 600;
  color: var(--lt-text-primary);
}

.pill-acc {
  font-size: 11px;
  color: var(--lt-text-muted);
}

@media (max-width: 900px) {
  .login-container {
    grid-template-columns: 1fr;
    max-width: 440px;
  }
  .hero-panel {
    display: none;
  }
}
</style>
