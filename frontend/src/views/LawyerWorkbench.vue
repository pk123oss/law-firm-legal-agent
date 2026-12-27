<template>
  <el-container class="workbench-shell">
    <el-header class="lt-topbar lawyer-topbar">
      <div class="lt-brand">
        <div class="lt-brand-logo">⚖</div>
        <div>
          <div class="lt-brand-title">律所智能体 · 执业律师工作台</div>
          <div class="lt-brand-sub">人机协同复核 · Diff 版本留痕 · 法规精准检索</div>
        </div>
      </div>
      <div class="topbar-actions">
        <ModelEntry />
        <div class="lt-user-pill">
          <span class="lt-pulse-dot"></span>
          <span>{{ user?.full_name }}（工号 {{ user?.employee_id }}）</span>
        </div>
        <el-button size="small" plain class="logout-btn" @click="logout">退出登录</el-button>
      </div>
    </el-header>

    <el-main class="workbench-main">
      <!-- KPI 统计卡片 -->
      <el-row :gutter="16" class="lt-fade-up" style="margin-bottom: 18px;">
        <el-col :xs="12" :sm="6">
          <div class="lt-card lt-card-hover kpi-card">
            <div class="kpi-label">累计法律咨询</div>
            <div class="kpi-value">{{ stats.total_consults }}</div>
            <div class="kpi-foot">RAG 智能解答总量</div>
          </div>
        </el-col>
        <el-col :xs="12" :sm="6">
          <div class="lt-card lt-card-hover kpi-card">
            <div class="kpi-label">合同审查总量</div>
            <div class="kpi-value">{{ stats.total_contracts }}</div>
            <div class="kpi-foot">LangGraph 闭环审查</div>
          </div>
        </el-col>
        <el-col :xs="12" :sm="6">
          <div class="lt-card lt-card-hover kpi-card warn">
            <div class="kpi-label">待律师复核</div>
            <div class="kpi-value">{{ stats.pending_contracts }}</div>
            <div class="kpi-foot">需人工确认定稿</div>
          </div>
        </el-col>
        <el-col :xs="12" :sm="6">
          <div class="lt-card lt-card-hover kpi-card success">
            <div class="kpi-label">已定稿归档</div>
            <div class="kpi-value">{{ stats.finalized_contracts }}</div>
            <div class="kpi-foot">已交付客户终稿</div>
          </div>
        </el-col>
      </el-row>

      <el-tabs v-model="mainTab" type="border-card" class="workbench-tabs lt-fade-up">
        <el-tab-pane label="📋 合同待办与复核定稿" name="tasks">
          <el-row :gutter="16">
            <el-col :xs="24" :md="8">
              <div class="queue-toolbar">
                <el-radio-group v-model="statusFilter" size="small">
                  <el-radio-button label="all">全部 ({{ tasks.length }})</el-radio-button>
                  <el-radio-button label="ai_reviewed">待复核</el-radio-button>
                  <el-radio-button label="finalized">已定稿</el-radio-button>
                </el-radio-group>
                <el-button size="small" @click="loadData">刷新</el-button>
              </div>
              <el-table
                :data="filteredTasks"
                border
                stripe
                size="small"
                highlight-current-row
                style="cursor: pointer;"
                @current-change="selectTask"
              >
                <el-table-column prop="id" label="ID" width="52" align="center" />
                <el-table-column prop="title" label="合同标题" show-overflow-tooltip />
                <el-table-column label="状态" width="96" align="center">
                  <template #default="{ row }">
                    <el-tag :type="row.status === 'finalized' ? 'success' : 'warning'" size="small">
                      {{ row.status === 'finalized' ? '已定稿' : '待复核' }}
                    </el-tag>
                  </template>
                </el-table-column>
              </el-table>
            </el-col>

            <el-col :xs="24" :md="16">
              <div v-if="detail" class="lt-card detail-panel lt-fade-up">
                <div class="detail-head">
                  <div>
                    <h3 style="margin: 0; font-size: 16px;">{{ detail.title }}</h3>
                    <span style="font-size: 12px; color: var(--lt-text-muted);">
                      合同类型：{{ detail.contract_type || '通用合同' }}
                    </span>
                  </div>
                  <el-tag :type="detail.status === 'finalized' ? 'success' : 'warning'" effect="dark">
                    {{ detail.status === 'finalized' ? '律师已定稿' : 'AI 初审待复核' }}
                  </el-tag>
                </div>

                <el-tabs v-model="detailTab" style="margin-top: 12px;">
                  <el-tab-pane label="✍️ 律师终稿编辑" name="edit">
                    <el-form label-position="top">
                      <el-form-item label="AI 初审稿 / 律师终稿编辑（提交后自动保留修改留痕与 Diff 对比）">
                        <el-input v-model="editFinalText" type="textarea" :rows="10" />
                      </el-form-item>
                      <el-form-item label="律师复核意见（对客户可见）">
                        <el-input v-model="lawyerComment" placeholder="填写给客户的复核建议、重点提示或定稿备注..." />
                      </el-form-item>
                      <el-button type="primary" :loading="saving" @click="saveFinalize">
                        {{ saving ? '正在保存定稿...' : '提交律师定稿并同步客户' }}
                      </el-button>
                    </el-form>
                  </el-tab-pane>

                  <el-tab-pane label="📄 原文与 AI 风险清单" name="risks">
                    <div class="sub-label">客户合同原文</div>
                    <pre class="original-pre">{{ detail.original_text }}</pre>
                    <div class="sub-label" style="margin-top: 14px;">AI 识别风险清单</div>
                    <el-table v-if="detail.ai_report?.risk_items?.length" :data="detail.ai_report.risk_items" border stripe size="small">
                      <el-table-column prop="clause_summary" label="条款" width="140" />
                      <el-table-column label="等级" width="80" align="center">
                        <template #default="{ row }">
                          <el-tag :type="row.risk_level?.includes('高') ? 'danger' : 'warning'" size="small">
                            {{ row.risk_level }}
                          </el-tag>
                        </template>
                      </el-table-column>
                      <el-table-column prop="risk_reason" label="风险说明" />
                    </el-table>
                    <el-empty v-else description="暂无结构化风险条目" :image-size="60" />
                  </el-tab-pane>

                  <el-tab-pane label="🕒 Diff 对比与版本留痕" name="diff">
                    <div v-if="detail.diff">
                      <div class="sub-label">AI 初稿 vs 律师终稿 Diff 对比</div>
                      <pre class="diff-pre">{{ detail.diff }}</pre>
                    </div>
                    <div class="sub-label" style="margin-top: 14px;">
                      版本留痕记录（共 {{ detail.versions?.length || 0 }} 版）
                    </div>
                    <el-timeline style="margin-top: 10px;">
                      <el-timeline-item
                        v-for="v in detail.versions"
                        :key="v.id"
                        :timestamp="v.created_at"
                        :type="v.editor_role === 'lawyer' ? 'success' : 'primary'"
                      >
                        <strong>{{ v.version_label }}</strong>（{{ v.editor_role === 'lawyer' ? '执业律师' : 'AI 智能体' }}）：{{ v.change_note }}
                      </el-timeline-item>
                    </el-timeline>
                  </el-tab-pane>
                </el-tabs>
              </div>
              <div v-else class="lt-card empty-detail">
                <el-empty description="请在左侧待办列表选择一份合同进行复核定稿" />
              </div>
            </el-col>
          </el-row>
        </el-tab-pane>

        <el-tab-pane label="🔎 法条与类案精准检索" name="search">
          <div class="search-bar">
            <el-input
              v-model="searchQ"
              size="large"
              placeholder="输入法条关键词或案情要点（如：试用期、民间借贷LPR、无故辞退）"
              clearable
              @keyup.enter="doSearch"
            />
            <el-button type="primary" size="large" :loading="searching" @click="doSearch">检索本地知识库</el-button>
          </div>
          <div v-if="searchResults.length" class="search-results">
            <div v-for="(item, idx) in searchResults" :key="idx" class="lt-card lt-card-hover search-card lt-fade-up">
              <div style="display: flex; gap: 8px; align-items: center; margin-bottom: 8px;">
                <el-tag size="small" effect="dark" color="#143d2b" style="border: none;">{{ item.category }}</el-tag>
                <el-tag size="small" type="info">{{ item.source }} · {{ item.article_no }}</el-tag>
              </div>
              <div class="search-content">{{ item.content }}</div>
            </div>
          </div>
          <el-empty v-else description="输入关键词快速检索本地法律条文与典型案例" />
        </el-tab-pane>
      </el-tabs>
    </el-main>
  </el-container>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import ModelEntry from '../model/ModelEntry.vue'

const router = useRouter()
const user = JSON.parse(localStorage.getItem('user') || 'null')
const mainTab = ref('tasks')
const detailTab = ref('edit')
const statusFilter = ref('all')

const stats = ref({ total_consults: 0, total_contracts: 0, pending_contracts: 0, finalized_contracts: 0 })
const tasks = ref([])
const detail = ref(null)
const editFinalText = ref('')
const lawyerComment = ref('')
const saving = ref(false)
const searchQ = ref('')
const searching = ref(false)
const searchResults = ref([])

const filteredTasks = computed(() => {
  if (statusFilter.value === 'all') return tasks.value
  return tasks.value.filter((t) => t.status === statusFilter.value)
})

const loadData = async () => {
  try {
    const [sRes, tRes] = await Promise.all([api.get('/lawyer/dashboard/stats'), api.get('/lawyer/tasks')])
    stats.value = sRes.data
    tasks.value = tRes.data
  } catch {}
}

onMounted(loadData)

const selectTask = async (row) => {
  if (!row) return
  try {
    const { data } = await api.get(`/lawyer/tasks/${row.id}`)
    detail.value = data
    editFinalText.value = data.lawyer_final_text || data.ai_draft_text
    lawyerComment.value = data.lawyer_comment || ''
  } catch {}
}

const saveFinalize = async () => {
  if (!detail.value) return
  saving.value = true
  try {
    await api.post(`/lawyer/tasks/${detail.value.id}/finalize`, {
      final_text: editFinalText.value,
      lawyer_comment: lawyerComment.value,
      change_note: '律师工作台复核定稿',
      mark_finalized: true
    })
    ElMessage.success('已保存律师终稿并记录版本痕迹')
    await loadData()
    await selectTask({ id: detail.value.id })
  } catch {} finally {
    saving.value = false
  }
}

const doSearch = async () => {
  if (!searchQ.value.trim()) return
  searching.value = true
  try {
    const { data } = await api.get('/lawyer/tools/search', { params: { q: searchQ.value } })
    searchResults.value = data.results
  } catch {} finally {
    searching.value = false
  }
}

const logout = () => {
  localStorage.clear()
  router.push('/login')
}
</script>

<style scoped>
.workbench-shell {
  min-height: 100vh;
  background: var(--lt-surface);
}

.lawyer-topbar {
  background: linear-gradient(90deg, #0b241a 0%, #143d2b 100%);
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

.workbench-main {
  max-width: 1320px;
  width: 100%;
  margin: 0 auto;
  padding: 20px 24px 36px;
}

.kpi-card {
  padding: 18px 20px;
  border-left: 4px solid #1f3c7a;
}

.kpi-card.warn {
  border-left-color: #d97706;
}

.kpi-card.success {
  border-left-color: #15803d;
}

.kpi-label {
  font-size: 13px;
  color: var(--lt-text-secondary);
}

.kpi-value {
  font-size: 28px;
  font-weight: 700;
  color: var(--lt-text-primary);
  margin: 6px 0 4px;
}

.kpi-foot {
  font-size: 11.5px;
  color: var(--lt-text-muted);
}

.workbench-tabs {
  border-radius: var(--lt-radius) !important;
  overflow: hidden;
  box-shadow: var(--lt-shadow-sm);
}

.queue-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.detail-panel {
  padding: 18px 20px;
}

.detail-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--lt-border);
}

.empty-detail {
  padding: 60px 20px;
}

.sub-label {
  font-size: 13px;
  font-weight: 700;
  color: var(--lt-text-primary);
  margin-bottom: 8px;
}

.original-pre {
  white-space: pre-wrap;
  font-size: 12.5px;
  line-height: 1.65;
  background: #f8fafd;
  border: 1px solid var(--lt-border);
  border-radius: 10px;
  padding: 12px;
  max-height: 220px;
  overflow-y: auto;
}

.diff-pre {
  white-space: pre-wrap;
  font-size: 12px;
  line-height: 1.6;
  background: #0f172a;
  color: #e2e8f0;
  padding: 14px;
  border-radius: 10px;
  max-height: 280px;
  overflow-y: auto;
}

.search-bar {
  display: flex;
  gap: 10px;
  margin-bottom: 16px;
}

.search-card {
  padding: 14px 16px;
  margin-bottom: 12px;
}

.search-content {
  white-space: pre-wrap;
  font-size: 13px;
  line-height: 1.7;
  color: var(--lt-text-secondary);
}
</style>
