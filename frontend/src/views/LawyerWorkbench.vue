<template>
  <el-container style="min-height: 100vh;">
    <el-header style="background: #143d2b; color: #fff; display: flex; align-items: center; justify-content: space-between;">
      <div style="font-size: 18px; font-weight: 600;">律所智能体 · 律师工作台（人机协同复核）</div>
      <div>
        <span style="margin-right: 16px; font-size: 14px;">{{ user?.full_name }}（工号：{{ user?.employee_id }}）</span>
        <el-button size="small" @click="logout">退出</el-button>
      </div>
    </el-header>

    <el-main style="max-width: 1280px; width: 100%; margin: 0 auto;">
      <el-row :gutter="16" style="margin-bottom: 16px;">
        <el-col :span="6"><el-card><el-statistic title="累计法律咨询" :value="stats.total_consults" /></el-card></el-col>
        <el-col :span="6"><el-card><el-statistic title="合同审查总量" :value="stats.total_contracts" /></el-card></el-col>
        <el-col :span="6"><el-card><el-statistic title="待律师复核" :value="stats.pending_contracts" /></el-card></el-col>
        <el-col :span="6"><el-card><el-statistic title="已定稿归档" :value="stats.finalized_contracts" /></el-card></el-col>
      </el-row>

      <el-tabs type="border-card">
        <el-tab-pane label="合同待办与复核定稿">
          <el-row :gutter="16">
            <el-col :span="9">
              <el-table :data="tasks" border size="small" highlight-current-row @current-change="selectTask">
                <el-table-column prop="id" label="ID" width="50" />
                <el-table-column prop="title" label="合同标题" />
                <el-table-column prop="status" label="状态" width="110" />
              </el-table>
            </el-col>
            <el-col :span="15">
              <el-card v-if="detail">
                <template #header>
                  <strong>{{ detail.title }}（状态：{{ detail.status }}）</strong>
                </template>
                <el-form label-position="top">
                  <el-form-item label="AI 初审稿 / 律师终稿编辑（自动保留修改留痕与版本对比）">
                    <el-input v-model="editFinalText" type="textarea" :rows="10" />
                  </el-form-item>
                  <el-form-item label="律师复核意见">
                    <el-input v-model="lawyerComment" placeholder="填写给客户的复核建议或定稿备注" />
                  </el-form-item>
                  <el-button type="primary" @click="saveFinalize">提交律师定稿</el-button>
                </el-form>
                <el-divider>版本留痕记录（共 {{ detail.versions?.length || 0 }} 版）</el-divider>
                <el-timeline>
                  <el-timeline-item v-for="v in detail.versions" :key="v.id" :timestamp="v.created_at">
                    <strong>{{ v.version_label }}</strong>（{{ v.editor_role }}）：{{ v.change_note }}
                  </el-timeline-item>
                </el-timeline>
              </el-card>
              <el-empty v-else description="请在左侧选择待复核的合同任务" />
            </el-col>
          </el-row>
        </el-tab-pane>

        <el-tab-pane label="法条与类案精准检索工具">
          <div style="display: flex; gap: 10px; margin-bottom: 14px;">
            <el-input v-model="searchQ" placeholder="输入法条关键词或案情要点（如：试用期、民间借贷LPR）" />
            <el-button type="primary" @click="doSearch">检索本地知识库</el-button>
          </div>
          <el-card v-for="(item, idx) in searchResults" :key="idx" style="margin-bottom: 10px;">
            <el-tag size="small">{{ item.category }} · {{ item.source }} · {{ item.article_no }}</el-tag>
            <div style="margin-top: 8px; white-space: pre-wrap; font-size: 13px;">{{ item.content }}</div>
          </el-card>
        </el-tab-pane>
      </el-tabs>
    </el-main>
  </el-container>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'

const router = useRouter()
const user = JSON.parse(localStorage.getItem('user') || 'null')
const stats = ref({ total_consults: 0, total_contracts: 0, pending_contracts: 0, finalized_contracts: 0 })
const tasks = ref([])
const detail = ref(null)
const editFinalText = ref('')
const lawyerComment = ref('')
const searchQ = ref('')
const searchResults = ref([])

const loadData = async () => {
  const [sRes, tRes] = await Promise.all([api.get('/lawyer/dashboard/stats'), api.get('/lawyer/tasks')])
  stats.value = sRes.data
  tasks.value = tRes.data
}

onMounted(loadData)

const selectTask = async (row) => {
  if (!row) return
  const { data } = await api.get(`/lawyer/tasks/${row.id}`)
  detail.value = data
  editFinalText.value = data.lawyer_final_text || data.ai_draft_text
  lawyerComment.value = data.lawyer_comment || ''
}

const saveFinalize = async () => {
  if (!detail.value) return
  await api.post(`/lawyer/tasks/${detail.value.id}/finalize`, {
    final_text: editFinalText.value,
    lawyer_comment: lawyerComment.value,
    change_note: '律师工作台复核定稿',
    mark_finalized: true
  })
  ElMessage.success('已保存律师终稿并记录版本痕迹')
  await loadData()
  await selectTask({ id: detail.value.id })
}

const doSearch = async () => {
  if (!searchQ.value.trim()) return
  const { data } = await api.get('/lawyer/tools/search', { params: { q: searchQ.value } })
  searchResults.value = data.results
}

const logout = () => {
  localStorage.clear()
  router.push('/login')
}
</script>
