<template>
  <el-container class="admin-shell">
    <el-header class="lt-topbar admin-topbar">
      <div class="lt-brand">
        <div class="lt-brand-logo">⚖</div>
        <div>
          <div class="lt-brand-title">律所智能体 · 系统管理与风控台</div>
          <div class="lt-brand-sub">知识库向量化版本 · Agent 审计抽检 · 权限与敏感词合规</div>
        </div>
      </div>
      <div class="topbar-actions">
        <ModelEntry />
        <div class="lt-user-pill">
          <span class="lt-pulse-dot"></span>
          <span>{{ user?.full_name || '系统管理员' }}</span>
        </div>
        <el-button size="small" plain class="logout-btn" @click="logout">退出登录</el-button>
      </div>
    </el-header>

    <el-main class="admin-main">
      <!-- 顶部概览 KPI -->
      <el-row :gutter="16" class="lt-fade-up" style="margin-bottom: 18px;">
        <el-col :xs="12" :sm="6">
          <div class="lt-card lt-card-hover kpi-card">
            <div class="kpi-label">当前生效知识库</div>
            <div class="kpi-value">{{ activeVersion?.version_tag || 'v1.0.0' }}</div>
            <div class="kpi-foot">{{ activeVersion?.chunk_count || 0 }} 个向量切片</div>
          </div>
        </el-col>
        <el-col :xs="12" :sm="6">
          <div class="lt-card lt-card-hover kpi-card">
            <div class="kpi-label">智能体执行日志</div>
            <div class="kpi-value">{{ logs.length }}</div>
            <div class="kpi-foot">全链路可审计追踪</div>
          </div>
        </el-col>
        <el-col :xs="12" :sm="6">
          <div class="lt-card lt-card-hover kpi-card">
            <div class="kpi-label">系统注册用户</div>
            <div class="kpi-value">{{ users.length }}</div>
            <div class="kpi-foot">客户 / 律师 / 管理员</div>
          </div>
        </el-col>
        <el-col :xs="12" :sm="6">
          <div class="lt-card lt-card-hover kpi-card">
            <div class="kpi-label">风控拦截规则</div>
            <div class="kpi-value">{{ words.length }}</div>
            <div class="kpi-foot">执业合规敏感词库</div>
          </div>
        </el-col>
      </el-row>

      <el-tabs type="border-card" class="admin-tabs lt-fade-up">
        <el-tab-pane label="📚 知识库版本与向量化入库">
          <div class="ingest-bar">
            <el-input v-model="newVer.version_tag" placeholder="新版本号（如 v1.1.0）" style="width: 180px;" />
            <el-input v-model="newVer.description" placeholder="版本更新说明" style="flex: 1; min-width: 240px;" />
            <el-button type="primary" :loading="ingesting" @click="triggerIngest">
              {{ ingesting ? '正在切片向量化...' : '重新解析切片并向量化入库' }}
            </el-button>
          </div>
          <el-table :data="versions" border stripe size="small">
            <el-table-column prop="version_tag" label="版本号" width="120" />
            <el-table-column prop="description" label="更新说明" />
            <el-table-column prop="doc_count" label="文档数" width="90" align="center" />
            <el-table-column prop="chunk_count" label="切片数" width="90" align="center" />
            <el-table-column label="状态" width="100" align="center">
              <template #default="{ row }">
                <el-tag :type="row.is_active ? 'success' : 'info'" size="small" effect="dark">
                  {{ row.is_active ? '生效中' : '历史' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="created_at" label="创建时间" width="180" />
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="🛰️ 智能体工作流监控与人工抽检">
          <el-table :data="logs" border stripe size="small">
            <el-table-column prop="id" label="ID" width="60" align="center" />
            <el-table-column prop="workflow_name" label="工作流" width="130" />
            <el-table-column prop="node_name" label="执行节点" width="180" />
            <el-table-column prop="output_summary" label="输出摘要" show-overflow-tooltip />
            <el-table-column prop="duration_ms" label="耗时(ms)" width="95" align="center" />
            <el-table-column label="抽检状态" width="100" align="center">
              <template #default="{ row }">
                <el-tag
                  size="small"
                  :type="row.inspection_status === 'approved' ? 'success' : row.inspection_status === 'flagged' ? 'danger' : 'info'"
                >
                  {{ row.inspection_status === 'approved' ? '合规' : row.inspection_status === 'flagged' ? '已标记' : '待抽检' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="抽检操作" width="150" align="center">
              <template #default="{ row }">
                <el-button size="small" type="success" plain @click="inspect(row.id, 'approved')">合规</el-button>
                <el-button size="small" type="danger" plain @click="inspect(row.id, 'flagged')">标记</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="🛡️ 用户权限与安全风控">
          <el-row :gutter="16">
            <el-col :xs="24" :md="12">
              <el-card shadow="never">
                <template #header><strong>用户账号管理</strong></template>
                <el-table :data="users" border stripe size="small">
                  <el-table-column prop="username" label="用户名" />
                  <el-table-column prop="employee_id" label="工号" width="75" />
                  <el-table-column prop="role" label="角色" width="85" />
                  <el-table-column label="状态" width="80" align="center">
                    <template #default="{ row }">
                      <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">
                        {{ row.is_active ? '正常' : '禁用' }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="操作" width="85" align="center">
                    <template #default="{ row }">
                      <el-button size="small" @click="toggleUser(row.id)">
                        {{ row.is_active ? '禁用' : '启用' }}
                      </el-button>
                    </template>
                  </el-table-column>
                </el-table>
              </el-card>
            </el-col>

            <el-col :xs="24" :md="12">
              <el-card shadow="never">
                <template #header><strong>敏感词与风控规则</strong></template>
                <div style="display: flex; gap: 8px; margin-bottom: 12px;">
                  <el-input v-model="newWord.word" placeholder="输入敏感词" style="flex: 1;" />
                  <el-select v-model="newWord.action" style="width: 100px;">
                    <el-option label="拦截" value="block" />
                    <el-option label="告警" value="warn" />
                  </el-select>
                  <el-button type="primary" @click="addWord">添加</el-button>
                </div>
                <el-table :data="words" border stripe size="small">
                  <el-table-column prop="word" label="敏感词" />
                  <el-table-column prop="category" label="分类" width="100" />
                  <el-table-column label="动作" width="80" align="center">
                    <template #default="{ row }">
                      <el-tag :type="row.action === 'block' ? 'danger' : 'warning'" size="small">
                        {{ row.action === 'block' ? '拦截' : '告警' }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="操作" width="80" align="center">
                    <template #default="{ row }">
                      <el-button size="small" type="danger" link @click="delWord(row.id)">删除</el-button>
                    </template>
                  </el-table-column>
                </el-table>
              </el-card>
            </el-col>
          </el-row>
        </el-tab-pane>
      </el-tabs>
    </el-main>
  </el-container>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import ModelEntry from '../model/ModelEntry.vue'

const router = useRouter()
const user = JSON.parse(localStorage.getItem('user') || 'null')
const versions = ref([])
const logs = ref([])
const users = ref([])
const words = ref([])
const ingesting = ref(false)
const newVer = reactive({ version_tag: 'v1.0.1', description: '增量更新本地法律知识库' })
const newWord = reactive({ word: '', category: '执业合规', action: 'block' })

const activeVersion = computed(() => versions.value.find((v) => v.is_active) || versions.value[0])

const loadAll = async () => {
  try {
    const [v, l, u, w] = await Promise.all([
      api.get('/admin/kb/versions'),
      api.get('/admin/monitor/logs'),
      api.get('/admin/users'),
      api.get('/admin/security/words')
    ])
    versions.value = v.data
    logs.value = l.data
    users.value = u.data
    words.value = w.data
  } catch {}
}

onMounted(loadAll)

const triggerIngest = async () => {
  ingesting.value = true
  try {
    const { data } = await api.post('/admin/kb/ingest', newVer)
    ElMessage.success(`入库完成：${data.doc_files} 份文档，${data.chunks} 个切片`)
    await loadAll()
  } catch {} finally {
    ingesting.value = false
  }
}

const inspect = async (id, status) => {
  try {
    await api.post(`/admin/monitor/logs/${id}/inspect`, { inspection_status: status })
    ElMessage.success('已更新抽检状态')
    await loadAll()
  } catch {}
}

const toggleUser = async (id) => {
  try {
    await api.patch(`/admin/users/${id}/toggle`)
    ElMessage.success('已更新账号状态')
    await loadAll()
  } catch {}
}

const addWord = async () => {
  if (!newWord.word.trim()) return
  try {
    await api.post('/admin/security/words', newWord)
    newWord.word = ''
    ElMessage.success('已添加敏感词规则')
    await loadAll()
  } catch {}
}

const delWord = async (id) => {
  try {
    await api.delete(`/admin/security/words/${id}`)
    ElMessage.success('已删除敏感词')
    await loadAll()
  } catch {}
}

const logout = () => {
  localStorage.clear()
  router.push('/login')
}
</script>

<style scoped>
.admin-shell {
  min-height: 100vh;
  background: var(--lt-surface);
}

.admin-topbar {
  background: linear-gradient(90deg, #24180e 0%, #3b2a1a 100%);
}

.topbar-actions {
  display: flex;
  align-items: center;
}

.logout-btn {
  background: rgba(255, 255, 255, 0.1) !important;
  color: #ffffff !important;
  border-color: rgba(255, 255, 255, 0.25) !important;
}

.admin-main {
  max-width: 1320px;
  width: 100%;
  margin: 0 auto;
  padding: 20px 24px 36px;
}

.kpi-card {
  padding: 18px 20px;
  border-left: 4px solid #b58425;
}

.kpi-label {
  font-size: 13px;
  color: var(--lt-text-secondary);
}

.kpi-value {
  font-size: 26px;
  font-weight: 700;
  color: var(--lt-text-primary);
  margin: 6px 0 4px;
}

.kpi-foot {
  font-size: 11.5px;
  color: var(--lt-text-muted);
}

.admin-tabs {
  border-radius: var(--lt-radius) !important;
  overflow: hidden;
  box-shadow: var(--lt-shadow-sm);
}

.ingest-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 14px;
}
</style>
