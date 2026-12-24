<template>
  <el-container style="min-height: 100vh;">
    <el-header style="background: #1b2a4a; color: #fff; display: flex; align-items: center; justify-content: space-between;">
      <div style="font-size: 18px; font-weight: 600;">律所智能体 · 客户咨询端</div>
      <div>
        <span style="margin-right: 16px; font-size: 14px;">{{ user?.full_name }}</span>
        <el-button size="small" @click="logout">退出</el-button>
      </div>
    </el-header>

    <el-main style="max-width: 1200px; width: 100%; margin: 0 auto;">
      <el-tabs v-model="activeTab" type="border-card">
        <el-tab-pane label="智能法律咨询（RAG溯源）" name="consult">
          <el-row :gutter="16">
            <el-col :span="14">
              <el-input v-model="question" type="textarea" :rows="4" placeholder="请输入您的法律问题（如：试用期约定6个月合法吗？被无故辞退怎么赔偿？）" />
              <el-button type="primary" style="margin-top: 12px;" :loading="consultLoading" @click="submitConsult">发送咨询</el-button>
              <el-card v-if="consultRes" style="margin-top: 16px;">
                <template #header><strong>AI 律师解答</strong></template>
                <div style="white-space: pre-wrap; line-height: 1.7;">{{ consultRes.answer }}</div>
              </el-card>
            </el-col>
            <el-col :span="10">
              <el-card v-if="consultRes">
                <template #header><strong>法条原文溯源 & 相似案例</strong></template>
                <div v-for="(law, i) in consultRes.cited_articles" :key="i" style="margin-bottom: 10px; padding: 8px; background: #f8f9fb; border-radius: 6px;">
                  <el-tag size="small">{{ law.source }} · {{ law.article_no }}</el-tag>
                  <p style="font-size: 12px; color: #555; margin: 6px 0 0;">{{ law.content.slice(0, 180) }}...</p>
                </div>
                <el-divider v-if="consultRes.similar_cases?.length">相似案例推送</el-divider>
                <div v-for="(c, i) in consultRes.similar_cases" :key="'c'+i" style="margin-bottom: 8px; font-size: 12px; color: #333;">
                  <strong>{{ c.source }}</strong>：{{ c.content.slice(0, 120) }}...
                </div>
              </el-card>
            </el-col>
          </el-row>
        </el-tab-pane>

        <el-tab-pane label="合同上传与智能初审" name="contract">
          <el-form label-position="top">
            <el-row :gutter="12">
              <el-col :span="12"><el-form-item label="合同名称"><el-input v-model="contractForm.title" placeholder="例如：XX公司劳动合同" /></el-form-item></el-col>
              <el-col :span="12">
                <el-form-item label="合同类型">
                  <el-select v-model="contractForm.contract_type" style="width: 100%;">
                    <el-option label="劳动合同" value="劳动合同" />
                    <el-option label="民间借贷合同" value="民间借贷合同" />
                    <el-option label="房屋租赁合同" value="房屋租赁合同" />
                    <el-option label="商品买卖合同" value="商品买卖合同" />
                  </el-select>
                </el-form-item>
              </el-col>
            </el-row>
            <el-form-item label="合同正文">
              <el-input v-model="contractForm.contract_text" type="textarea" :rows="6" placeholder="粘贴合同条款文本，系统将自动执行 LangGraph（条款提取→风险识别→修改建议）闭环审查" />
            </el-form-item>
            <el-button type="primary" :loading="reviewLoading" @click="submitContract">提交 AI 初审</el-button>
          </el-form>

          <el-card v-if="reviewRes" style="margin-top: 16px;">
            <template #header>
              <strong>初审报告（共识别 {{ reviewRes.report.total_risks }} 项风险 · {{ reviewRes.report.overall_assessment }}）</strong>
            </template>
            <el-table :data="reviewRes.report.risk_items" border size="small">
              <el-table-column prop="clause_summary" label="条款主题" width="140" />
              <el-table-column prop="risk_level" label="等级" width="70" />
              <el-table-column prop="risk_reason" label="风险分析" />
              <el-table-column prop="legal_basis" label="法条依据" width="200" />
            </el-table>
          </el-card>
        </el-tab-pane>

        <el-tab-pane label="法律文书生成与材料清单" name="doc">
          <el-form label-position="top">
            <el-form-item label="选择文书类型">
              <el-select v-model="docForm.doc_type" style="width: 320px;">
                <el-option v-for="t in templates" :key="t.name" :label="t.name" :value="t.name" />
              </el-select>
            </el-form-item>
            <el-form-item label="案件事实与核心诉求">
              <el-input v-model="docForm.facts" type="textarea" :rows="4" placeholder="请填写原被告信息、时间、金额、经过与核心诉求" />
            </el-form-item>
            <el-button type="primary" :loading="docLoading" @click="submitDoc">生成文书初稿</el-button>
          </el-form>
          <el-card v-if="docContent" style="margin-top: 16px;">
            <div style="white-space: pre-wrap; line-height: 1.7;">{{ docContent }}</div>
          </el-card>
        </el-tab-pane>
      </el-tabs>
    </el-main>
  </el-container>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'

const router = useRouter()
const user = JSON.parse(localStorage.getItem('user') || 'null')
const activeTab = ref('consult')

const question = ref('')
const consultLoading = ref(false)
const consultRes = ref(null)

const contractForm = reactive({ title: '', contract_type: '劳动合同', contract_text: '' })
const reviewLoading = ref(false)
const reviewRes = ref(null)

const templates = ref([])
const docForm = reactive({ doc_type: '民事起诉状_民间借贷纠纷', facts: '' })
const docLoading = ref(false)
const docContent = ref('')

onMounted(async () => {
  try {
    const { data } = await api.get('/client/documents/templates')
    templates.value = data
  } catch {}
})

const submitConsult = async () => {
  if (!question.value.trim()) return ElMessage.warning('请输入咨询问题')
  consultLoading.value = true
  try {
    const { data } = await api.post('/client/consult', { question: question.value })
    consultRes.value = data
  } finally {
    consultLoading.value = false
  }
}

const submitContract = async () => {
  if (!contractForm.title || !contractForm.contract_text) return ElMessage.warning('请填写合同名称和正文')
  reviewLoading.value = true
  try {
    const { data } = await api.post('/client/contracts/review', contractForm)
    reviewRes.value = data
    ElMessage.success('合同初审完成，已同步至律师工作台待办')
  } finally {
    reviewLoading.value = false
  }
}

const submitDoc = async () => {
  if (!docForm.facts.trim()) return ElMessage.warning('请填写案情与诉求')
  docLoading.value = true
  try {
    const { data } = await api.post('/client/documents/generate', docForm)
    docContent.value = data.content
  } finally {
    docLoading.value = false
  }
}

const logout = () => {
  localStorage.clear()
  router.push('/login')
}
</script>
