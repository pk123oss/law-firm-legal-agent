<template>
  <el-container class="portal-shell">
    <el-header class="lt-topbar client-topbar">
      <div class="lt-brand">
        <div class="lt-brand-logo">⚖</div>
        <div>
          <div class="lt-brand-title">律所智能体 · 客户法律服务中心</div>
          <div class="lt-brand-sub">私有化法律大模型 · RAG 法条溯源 · LangGraph 合同审查</div>
        </div>
      </div>
      <div class="topbar-actions">
        <ModelEntry ref="explorer" />
        <div class="lt-user-pill">
          <span class="lt-pulse-dot"></span>
          <span>{{ user?.full_name || '客户' }}</span>
        </div>
        <el-button size="small" plain class="logout-btn" @click="logout">退出登录</el-button>
      </div>
    </el-header>

    <el-main class="portal-main">
      <!-- 顶部场景导航卡片 -->
      <div class="nav-pills lt-fade-up">
        <button
          v-for="tab in navTabs"
          :key="tab.name"
          type="button"
          class="nav-pill-btn"
          :class="{ active: activeTab === tab.name }"
          @click="switchTab(tab.name)"
        >
          <span class="nav-pill-icon">{{ tab.icon }}</span>
          <div class="nav-pill-text">
            <div class="nav-pill-title">{{ tab.label }}</div>
            <div class="nav-pill-desc">{{ tab.desc }}</div>
          </div>
        </button>
      </div>

      <!-- 1. 智能法律咨询 -->
      <transition name="page-fade" mode="out-in">
        <div v-if="activeTab === 'consult'" key="consult" class="workspace-grid lt-fade-up">
          <div class="lt-card chat-panel">
            <div class="panel-header">
              <div class="panel-header-left">
                <span class="panel-title">💬 AI 律师多轮咨询</span>
                <el-tag v-if="currentSessionId" size="small" effect="plain" round>
                  会话 #{{ currentSessionId }}
                </el-tag>
              </div>
              <div class="panel-header-right">
                <el-select v-model="consultDomain" size="small" style="width: 112px;">
                  <el-option v-for="d in domains" :key="d" :label="d" :value="d" />
                </el-select>
                <el-button size="small" :disabled="consultLoading" @click="newConsultSession">新对话</el-button>
              </div>
            </div>

            <!-- 消息流 -->
            <div ref="chatScrollRef" class="chat-feed">
              <div v-if="!consultMessages.length" class="chat-empty">
                <div class="empty-emblem">⚖️</div>
                <h3>您好，我是您的专属 AI 法律顾问</h3>
                <p>支持结合本地现行法条与典型判例为您实时解答，您可以直接提问或点击下方常见场景：</p>
                <div class="starter-grid">
                  <button
                    v-for="s in starterPrompts"
                    :key="s.title"
                    type="button"
                    class="starter-card"
                    @click="useStarter(s)"
                  >
                    <div class="starter-tag">{{ s.domain }}</div>
                    <div class="starter-q">{{ s.title }}</div>
                  </button>
                </div>
              </div>

              <div v-for="(msg, idx) in consultMessages" :key="idx" class="chat-row" :class="msg.role">
                <div class="chat-avatar">{{ msg.role === 'user' ? '我' : '⚖' }}</div>
                <div class="chat-bubble-wrap">
                  <div class="chat-bubble" :class="[msg.role, { 'lt-cursor': msg.streaming }]">
                    {{ msg.content || (msg.streaming ? '正在检索法条并组织严谨回复...' : '') }}
                  </div>
                  <div v-if="msg.role === 'assistant' && !msg.streaming && msg.content" class="bubble-actions">
                    <el-button link size="small" @click="copyText(msg.content)">复制解答</el-button>
                  </div>
                </div>
              </div>
            </div>

            <!-- 输入区 -->
            <div class="chat-composer">
              <el-input
                v-model="question"
                type="textarea"
                :rows="3"
                resize="none"
                placeholder="输入您的法律问题（按 Ctrl + Enter 快速发送）..."
                @keydown.ctrl.enter.prevent="submitConsult"
              />
              <div class="composer-bar">
                <el-button link type="primary" :icon="DataLine" @click="explorer.open(hasConsultTrace ? 'consult' : '')">
                  {{ hasConsultTrace ? '查看本次推理数据' : '查看大模型结构与数据流' }}
                </el-button>
                <el-button type="primary" :loading="consultLoading" @click="submitConsult">
                  {{ consultLoading ? 'AI 律师作答中...' : '发送咨询' }}
                </el-button>
              </div>
            </div>
          </div>

          <!-- 右侧：法条溯源与相似案例 -->
          <div class="lt-card evidence-panel">
            <div class="panel-header">
              <span class="panel-title">📚 法条原文溯源 & 类案参考</span>
              <el-tag v-if="consultRefs.cited_articles.length" size="small" type="success" round>
                已匹配 {{ consultRefs.cited_articles.length }} 条依据
              </el-tag>
            </div>
            <div class="evidence-body">
              <div v-if="!consultRefs.cited_articles.length && !consultRefs.similar_cases.length" class="evidence-empty">
                <el-empty description="发送问题后，此处将实时展示匹配的现行法条原文与相似判例" :image-size="76" />
              </div>

              <div v-for="(law, i) in consultRefs.cited_articles" :key="'l'+i" class="ref-card lt-fade-up">
                <div class="ref-card-head">
                  <el-tag size="small" effect="dark" color="#1f3c7a" style="border: none;">
                    {{ law.source }} · {{ law.article_no }}
                  </el-tag>
                </div>
                <p class="ref-card-text">{{ law.content }}</p>
              </div>

              <el-divider v-if="consultRefs.similar_cases.length">相似判例参考</el-divider>

              <div v-for="(c, i) in consultRefs.similar_cases" :key="'c'+i" class="ref-card case lt-fade-up">
                <div class="ref-card-head">
                  <el-tag size="small" type="warning" effect="light">{{ c.source }}</el-tag>
                </div>
                <p class="ref-card-text">{{ c.content }}</p>
              </div>
            </div>
          </div>
        </div>

        <!-- 2. 合同上传与智能初审 -->
        <div v-else-if="activeTab === 'contract'" key="contract" class="lt-fade-up">
          <div class="lt-card section-card">
            <div class="section-head">
              <div>
                <h3>🔍 LangGraph 四阶段合同智能审查</h3>
                <p>上传合同文件或粘贴条款文本，系统将依次完成条款提取、风险识别、修改建议与初审报告生成</p>
              </div>
            </div>

            <el-form label-position="top">
              <el-row :gutter="16">
                <el-col :xs="24" :sm="12">
                  <el-form-item label="合同名称">
                    <el-input v-model="contractForm.title" placeholder="例如：XX科技公司劳动合同 / 房屋租赁合同" clearable />
                  </el-form-item>
                </el-col>
                <el-col :xs="24" :sm="12">
                  <el-form-item label="合同类型">
                    <el-select v-model="contractForm.contract_type" style="width: 100%;">
                      <el-option label="劳动合同" value="劳动合同" />
                      <el-option label="民间借贷合同" value="民间借贷合同" />
                      <el-option label="房屋租赁合同" value="房屋租赁合同" />
                      <el-option label="商品买卖合同" value="商品买卖合同" />
                      <el-option label="通用合同" value="通用合同" />
                    </el-select>
                  </el-form-item>
                </el-col>
              </el-row>

              <el-row :gutter="16">
                <el-col :xs="24" :md="10">
                  <el-form-item label="方式一：拖拽或选择合同文件（.txt / .md / .docx / .pdf）">
                    <div
                      class="upload-dropzone"
                      :class="{ dragging: isDragging, 'has-file': !!selectedFile }"
                      @dragover.prevent="isDragging = true"
                      @dragleave.prevent="isDragging = false"
                      @drop.prevent="onFileDrop"
                      @click="fileInputRef?.click()"
                    >
                      <input
                        ref="fileInputRef"
                        type="file"
                        accept=".txt,.md,.docx,.pdf"
                        style="display: none;"
                        @change="onFileSelect"
                      />
                      <div class="drop-icon">{{ selectedFile ? '📄' : '☁️' }}</div>
                      <div v-if="selectedFile" class="drop-file-info">
                        <div class="drop-filename">{{ selectedFile.name }}</div>
                        <div class="drop-filesize">{{ (selectedFile.size / 1024).toFixed(1) }} KB · 点击可更换文件</div>
                      </div>
                      <div v-else class="drop-placeholder">
                        <div class="drop-main">点击或拖拽合同文件到此处</div>
                        <div class="drop-sub">支持 Word、PDF、Markdown 及纯文本</div>
                      </div>
                    </div>
                    <el-button
                      type="success"
                      style="margin-top: 10px; width: 100%;"
                      :disabled="!selectedFile"
                      :loading="reviewLoading"
                      @click="uploadContractFile"
                    >
                      {{ reviewLoading ? '智能体逐节点审查中...' : '上传文件并开始 AI 初审' }}
                    </el-button>
                  </el-form-item>
                </el-col>

                <el-col :xs="24" :md="14">
                  <el-form-item label="方式二：直接粘贴合同正文条款">
                    <el-input
                      v-model="contractForm.contract_text"
                      type="textarea"
                      :rows="7"
                      placeholder="粘贴合同条款文本，系统将实时执行 LangGraph 四阶段闭环审查..."
                    />
                  </el-form-item>
                  <div style="display: flex; justify-content: flex-end; gap: 10px;">
                    <el-button @click="fillSampleContract">填入示例风险合同</el-button>
                    <el-button type="primary" :loading="reviewLoading" @click="submitContract">
                      {{ reviewLoading ? '智能体逐节点审查中...' : '提交文本 AI 初审' }}
                    </el-button>
                  </div>
                </el-col>
              </el-row>
            </el-form>
          </div>

          <!-- 实时节点进度 -->
          <div v-if="reviewLoading || reviewLogs.length" class="lt-card section-card lt-fade-up" style="margin-top: 16px;">
            <div class="section-head compact">
              <div style="display: flex; align-items: center; gap: 8px;">
                <span v-if="reviewLoading" class="lt-pulse-dot amber"></span>
                <strong>LangGraph 合同审查工作流实时进度</strong>
                <el-button link type="primary" :icon="DataLine" @click="explorer.open('contract')">节点数据</el-button>
              </div>
              <el-tag size="small" :type="reviewLoading ? 'warning' : 'success'">
                {{ reviewLoading ? '执行中' : '已完成' }}
              </el-tag>
            </div>
            <el-steps :active="reviewStep" finish-status="success" align-center style="margin: 18px 0;">
              <el-step title="条款提取" description="Extract Clauses" />
              <el-step title="风险识别" description="Identify Risks" />
              <el-step title="修改建议" description="Suggestions" />
              <el-step title="初审报告" description="Final Report" />
            </el-steps>
            <div class="pipeline-logs">
              <div v-for="(msg, idx) in reviewLogs" :key="idx" class="pipeline-log-item">
                <span class="log-index">{{ idx + 1 }}</span>
                <span>{{ msg }}</span>
              </div>
            </div>
            <el-alert v-if="noRiskRules" type="warning" :closable="false" style="margin-top: 12px"
                      title="本次审查未加载本地风险规则，请人工核对合同条款。" />
          </div>

          <!-- 初审报告 -->
          <div v-if="reviewRes" class="lt-card section-card lt-fade-up" style="margin-top: 16px;">
            <div class="section-head">
              <div>
                <h3>📋 合同 AI 初审报告</h3>
                <p>{{ reviewRes.report.overall_assessment }}</p>
              </div>
              <div class="kpi-pills">
                <el-tag type="danger" effect="dark" size="large" round>
                  共识别 {{ reviewRes.report.total_risks }} 项风险
                </el-tag>
              </div>
            </div>

            <el-table :data="reviewRes.report.risk_items" border stripe style="margin-top: 12px;">
              <el-table-column prop="clause_summary" label="条款主题" width="160" />
              <el-table-column label="风险等级" width="100" align="center">
                <template #default="{ row }">
                  <el-tag :type="riskTagType(row.risk_level)" size="small" effect="dark">
                    {{ row.risk_level }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="risk_reason" label="风险分析" />
              <el-table-column prop="legal_basis" label="法条依据" width="240" />
            </el-table>

            <el-divider v-if="reviewRes.report.suggestions?.length">AI 修改建议方案</el-divider>
            <el-table v-if="reviewRes.report.suggestions?.length" :data="reviewRes.report.suggestions" border stripe>
              <el-table-column prop="clause_summary" label="条款主题" width="160" />
              <el-table-column prop="revised_clause" label="建议修改后条款" />
              <el-table-column prop="rationale" label="修改理由" width="280" />
            </el-table>
          </div>
        </div>

        <!-- 3. 法律文书生成 -->
        <div v-else-if="activeTab === 'doc'" key="doc" class="workspace-grid lt-fade-up">
          <div class="lt-card section-card">
            <div class="section-head">
              <div>
                <h3>📄 法律文书流式起草</h3>
                <p>选择文书类型并输入案情事实，实时生成规范文书初稿</p>
              </div>
              <el-button size="small" @click="fillSampleDoc">填入示例案情</el-button>
            </div>

            <el-form label-position="top">
              <el-form-item label="选择文书类型（共 12 类律所标准模板）">
                <el-select v-model="docForm.doc_type" filterable style="width: 100%;">
                  <el-option v-for="t in templates" :key="t.name" :label="t.name" :value="t.name" />
                </el-select>
              </el-form-item>
              <el-form-item label="案件事实与核心诉求">
                <el-input
                  v-model="docForm.facts"
                  type="textarea"
                  :rows="5"
                  placeholder="请填写当事人信息、纠纷发生时间、涉案金额、基本经过与核心诉求..."
                />
              </el-form-item>
              <div style="display: flex; flex-wrap: wrap; gap: 10px; align-items: center;">
                <el-button type="primary" :loading="docLoading" @click="submitDoc">
                  {{ docLoading ? '正在流式起草文书...' : '生成文书初稿' }}
                </el-button>
                <el-button v-if="docContent && !docLoading" type="success" @click="downloadDoc">下载文书 (.md)</el-button>
                <el-button v-if="docContent && !docLoading" @click="copyText(docContent)">一键复制全文</el-button>
                <span v-if="docContent" class="char-counter">已生成 {{ docContent.length }} 字</span>
                <el-button v-if="docContent || docLoading" link type="primary" :icon="DataLine" @click="explorer.open('doc')">推理数据</el-button>
              </div>
            </el-form>

            <div v-if="docContent || docLoading" class="doc-preview lt-fade-up">
              <div class="doc-preview-bar">
                <span>文书初稿预览</span>
                <el-tag size="small" :type="docLoading ? 'warning' : 'success'">
                  {{ docLoading ? '流式生成中' : '已完成' }}
                </el-tag>
              </div>
              <div class="doc-preview-body" :class="{ 'lt-cursor': docLoading }">
                {{ docContent || '正在结合标准模板起草文书...' }}
              </div>
            </div>
          </div>

          <div class="lt-card evidence-panel">
            <div class="panel-header">
              <span class="panel-title">🗂️ 所需文件与证据材料清单</span>
            </div>
            <div class="evidence-body">
              <div v-if="selectedTemplateChecklist" class="checklist-box">{{ selectedTemplateChecklist }}</div>
              <el-empty v-else description="选择文书类型后展示对应证据清单" :image-size="72" />
            </div>
          </div>
        </div>

        <!-- 4. 个人中心 -->
        <div v-else key="history" class="lt-fade-up">
          <el-row :gutter="16">
            <el-col :xs="24" :md="12">
              <div class="lt-card section-card">
                <div class="section-head compact">
                  <strong>📑 我的合同审查与律师定稿</strong>
                  <el-button size="small" @click="loadHistory">刷新</el-button>
                </div>
                <el-table :data="myContracts" border stripe size="small" style="margin-top: 12px;">
                  <el-table-column prop="title" label="合同名称" />
                  <el-table-column label="状态" width="115" align="center">
                    <template #default="{ row }">
                      <el-tag :type="row.status === 'finalized' ? 'success' : 'warning'" size="small">
                        {{ row.status === 'finalized' ? '律师已定稿' : 'AI初审中' }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="操作" width="90" align="center">
                    <template #default="{ row }">
                      <el-button size="small" type="primary" link @click="viewContractDetail(row.id)">查看详情</el-button>
                    </template>
                  </el-table-column>
                </el-table>
              </div>
            </el-col>

            <el-col :xs="24" :md="12">
              <div class="lt-card section-card">
                <div class="section-head compact">
                  <strong>💬 历史法律咨询（点击可恢复对话）</strong>
                </div>
                <el-table
                  :data="mySessions"
                  border
                  stripe
                  size="small"
                  style="margin-top: 12px; margin-bottom: 16px; cursor: pointer;"
                  @row-click="openSession"
                >
                  <el-table-column prop="title" label="咨询主题" />
                  <el-table-column prop="domain" label="领域" width="80" />
                  <el-table-column prop="created_at" label="时间" width="155" />
                </el-table>

                <div class="section-head compact">
                  <strong>📄 历史文书生成（点击可预览）</strong>
                </div>
                <el-table
                  :data="myDocs"
                  border
                  stripe
                  size="small"
                  style="margin-top: 10px; cursor: pointer;"
                  @row-click="previewHistoryDoc"
                >
                  <el-table-column prop="doc_type" label="文书类型" />
                  <el-table-column prop="created_at" label="时间" width="155" />
                </el-table>
              </div>
            </el-col>
          </el-row>

          <div v-if="contractDetailModal" class="lt-card section-card lt-fade-up" style="margin-top: 16px;">
            <div class="section-head compact">
              <strong>{{ contractDetailModal.title }} · 律师复核定稿结果</strong>
              <el-button size="small" @click="contractDetailModal = null">收起</el-button>
            </div>
            <el-alert
              v-if="contractDetailModal.lawyer_comment"
              type="success"
              :closable="false"
              style="margin: 12px 0;"
              :title="'律师复核意见：' + contractDetailModal.lawyer_comment"
            />
            <pre class="history-pre">{{ contractDetailModal.lawyer_final_text || '暂未完成律师人工复核，以下为 AI 初审报告：\n' + JSON.stringify(contractDetailModal.ai_report, null, 2) }}</pre>
          </div>

          <div v-if="historyDocModal" class="lt-card section-card lt-fade-up" style="margin-top: 16px;">
            <div class="section-head compact">
              <strong>{{ historyDocModal.doc_type }} · 历史文书内容</strong>
              <div>
                <el-button size="small" @click="copyText(historyDocModal.content)">复制</el-button>
                <el-button size="small" @click="historyDocModal = null">收起</el-button>
              </div>
            </div>
            <pre class="history-pre" style="margin-top: 12px;">{{ historyDocModal.content }}</pre>
          </div>
        </div>
      </transition>
    </el-main>
  </el-container>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import { DataLine } from '@element-plus/icons-vue'
import ModelEntry from '../model/ModelEntry.vue'

const router = useRouter()
const explorer = ref()
const hasConsultTrace = ref(false)
const user = JSON.parse(localStorage.getItem('user') || 'null')
const activeTab = ref('consult')

const navTabs = [
  { name: 'consult', icon: '💬', label: '智能法律咨询', desc: 'RAG 法条溯源 · 流式解答' },
  { name: 'contract', icon: '🔍', label: '合同智能审查', desc: 'LangGraph 四阶段风控' },
  { name: 'doc', icon: '📄', label: '法律文书起草', desc: '12类模板 · 附证据清单' },
  { name: 'history', icon: '🗂️', label: '个人中心', desc: '历史记录 · 律师终稿' }
]

const domains = ['综合', '劳动用工', '民间借贷', '房屋租赁', '买卖合同']
const consultDomain = ref('综合')
const starterPrompts = [
  { domain: '劳动用工', title: '劳动合同约定1年，试用期签6个月合法吗？' },
  { domain: '民间借贷', title: '民间借贷约定年利率24%，法院会支持多少？' },
  { domain: '房屋租赁', title: '房东未提前通知单方解除租房合同怎么维权？' },
  { domain: '买卖合同', title: '对方收货后逾期45天不付款，能主张哪些违约责任？' }
]

const question = ref('')
const currentSessionId = ref(null)
const consultLoading = ref(false)
const consultMessages = ref([])
const consultRefs = reactive({ cited_articles: [], similar_cases: [] })
const chatScrollRef = ref(null)

const contractForm = reactive({ title: '', contract_type: '劳动合同', contract_text: '' })
const selectedFile = ref(null)
const fileInputRef = ref(null)
const isDragging = ref(false)
const reviewLoading = ref(false)
const reviewStep = ref(0)
const reviewLogs = ref([])
const noRiskRules = ref(false)
const reviewRes = ref(null)

const templates = ref([])
const docForm = reactive({ doc_type: '民事起诉状_民间借贷纠纷', facts: '' })
const docLoading = ref(false)
const docContent = ref('')

const myContracts = ref([])
const mySessions = ref([])
const myDocs = ref([])
const contractDetailModal = ref(null)
const historyDocModal = ref(null)

const selectedTemplateChecklist = computed(() => {
  const t = templates.value.find((item) => item.name === docForm.doc_type)
  return t?.checklist || t?.preview || ''
})

onMounted(async () => {
  try {
    const { data } = await api.get('/client/documents/templates')
    templates.value = data
    if (data.length && !data.some((d) => d.name === docForm.doc_type)) {
      docForm.doc_type = data[0].name
    }
  } catch {}
})

const scrollChatToBottom = async () => {
  await nextTick()
  if (chatScrollRef.value) {
    chatScrollRef.value.scrollTop = chatScrollRef.value.scrollHeight
  }
}

const switchTab = (name) => {
  activeTab.value = name
  if (name === 'history') loadHistory()
}

const newConsultSession = () => {
  hasConsultTrace.value = false
  currentSessionId.value = null
  consultMessages.value = []
  consultRefs.cited_articles = []
  consultRefs.similar_cases = []
}

const useStarter = (s) => {
  consultDomain.value = s.domain
  question.value = s.title
  submitConsult()
}

const submitConsult = async () => {
  const q = question.value.trim()
  if (!q || consultLoading.value) return ElMessage.warning('请输入咨询问题')
  question.value = ''
  consultMessages.value.push({ role: 'user', content: q, streaming: false })
  const aiMsg = reactive({ role: 'assistant', content: '', streaming: true })
  consultMessages.value.push(aiMsg)
  consultLoading.value = true
  await scrollChatToBottom()

  try {
    hasConsultTrace.value = true
    await explorer.value.run('consult', '/client/consult/stream', {
      question: q,
      session_id: currentSessionId.value,
      domain: consultDomain.value
    }, async (ev) => {
      if (ev.type === 'references') {
        currentSessionId.value = ev.session_id
        consultRefs.cited_articles = ev.cited_articles || []
        consultRefs.similar_cases = ev.similar_cases || []
      } else if (ev.type === 'delta') {
        aiMsg.content += ev.content
        await scrollChatToBottom()
      }
    })
  } catch {} finally {
    aiMsg.streaming = false
    consultLoading.value = false
  }
}

const onFileSelect = (e) => {
  const f = e.target.files?.[0] || null
  if (f) {
    selectedFile.value = f
    if (!contractForm.title) contractForm.title = f.name
  }
}

const onFileDrop = (e) => {
  isDragging.value = false
  const f = e.dataTransfer?.files?.[0]
  if (f) {
    selectedFile.value = f
    if (!contractForm.title) contractForm.title = f.name
  }
}

const fillSampleContract = () => {
  contractForm.title = '房屋租赁合同（示例）'
  contractForm.contract_type = '房屋租赁合同'
  contractForm.contract_text =
    '甲方（出租方）：北京某物业管理有限公司；乙方（承租方）：张三。\n' +
    '1. 租期一年，租金每月6000元，押三付一。\n' +
    '2. 无论任何原因乙方提前退租，押金概不退还，且需另行支付三个月租金作为违约金。\n' +
    '3. 甲方有权随时单方解除合同且无需提前通知或承担任何责任。'
}

const _runContractStream = async (path, payload) => {
  reviewLoading.value = true
  reviewStep.value = 0
  reviewLogs.value = []
  noRiskRules.value = false
  reviewRes.value = null
  try {
    await explorer.value.run('contract', path, payload, (ev) => {
      if (ev.type === 'progress') {
        if (ev.log?.rule_count === 0) noRiskRules.value = true
        reviewStep.value = ev.step || 0
        reviewLogs.value.push(ev.label)
      } else if (ev.type === 'done') {
        reviewStep.value = 4
        reviewRes.value = ev.result
        ElMessage.success('合同初审完成，已同步至律师工作台待办')
      }
    })
  } catch {} finally {
    reviewLoading.value = false
  }
}

const uploadContractFile = async () => {
  if (!selectedFile.value) return
  const fd = new FormData()
  fd.append('file', selectedFile.value)
  fd.append('title', contractForm.title || selectedFile.value.name)
  fd.append('contract_type', contractForm.contract_type)
  await _runContractStream('/client/contracts/upload/stream', fd)
}

const submitContract = async () => {
  if (!contractForm.title || !contractForm.contract_text) return ElMessage.warning('请填写合同名称和正文')
  await _runContractStream('/client/contracts/review/stream', contractForm)
}

const riskTagType = (level) => {
  if (!level) return 'info'
  if (level.includes('高')) return 'danger'
  if (level.includes('中')) return 'warning'
  return 'success'
}

const fillSampleDoc = () => {
  docForm.facts =
    '委托方北京星辰科技有限公司于2026年1月向上海远航贸易有限公司交付软件系统并开具增值税专用发票，合同约定验收后15日内支付货款18万元，现已逾期45天仍未支付，要求对方收到本函后7日内结清全部货款并承担逾期违约金。'
}

const submitDoc = async () => {
  if (!docForm.facts.trim()) return ElMessage.warning('请填写案情与诉求')
  docLoading.value = true
  docContent.value = ''
  try {
    await explorer.value.run('doc', '/client/documents/generate/stream', docForm, (ev) => {
      if (ev.type === 'delta') docContent.value += ev.content
      else if (ev.type === 'done') ElMessage.success('文书初稿生成完毕')
    })
  } catch {} finally {
    docLoading.value = false
  }
}

const copyText = async (txt) => {
  await navigator.clipboard.writeText(txt)
  ElMessage.success('已复制到剪贴板')
}

const downloadDoc = () => {
  const blob = new Blob([docContent.value], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${docForm.doc_type}.md`
  a.click()
  URL.revokeObjectURL(url)
}

const loadHistory = async () => {
  try {
    const [cRes, sRes, dRes] = await Promise.all([
      api.get('/client/contracts'),
      api.get('/client/consult/sessions'),
      api.get('/client/documents/history')
    ])
    myContracts.value = cRes.data
    mySessions.value = sRes.data
    myDocs.value = dRes.data
  } catch {}
}

const viewContractDetail = async (id) => {
  try {
    const { data } = await api.get(`/client/contracts/${id}`)
    contractDetailModal.value = data
  } catch {}
}

const openSession = async (row) => {
  if (consultLoading.value) return ElMessage.info('请等待本次咨询结束')
  try {
    const { data } = await api.get(`/client/consult/sessions/${row.id}`)
    hasConsultTrace.value = false
    currentSessionId.value = data.id
    consultMessages.value = (data.messages || []).map((m) => ({
      role: m.role,
      content: m.content,
      streaming: false
    }))
    const lastAi = [...(data.messages || [])].reverse().find((m) => m.role === 'assistant')
    consultRefs.cited_articles = lastAi?.cited_articles || []
    consultRefs.similar_cases = lastAi?.similar_cases || []
    activeTab.value = 'consult'
    await scrollChatToBottom()
  } catch {}
}

const previewHistoryDoc = (row) => {
  historyDocModal.value = row
}

const logout = () => {
  localStorage.clear()
  router.push('/login')
}
</script>

<style scoped>
.portal-shell {
  min-height: 100vh;
  background: var(--lt-surface);
}

.client-topbar {
  background: linear-gradient(90deg, #0e182e 0%, #1b2a4a 100%);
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

.portal-main {
  max-width: 1320px;
  width: 100%;
  margin: 0 auto;
  padding: 20px 24px 36px;
}

.nav-pills {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  margin-bottom: 18px;
}

.nav-pill-btn {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 14px;
  border: 1px solid var(--lt-border);
  background: #ffffff;
  cursor: pointer;
  text-align: left;
  transition: all 0.2s cubic-bezier(0.22, 1, 0.36, 1);
  box-shadow: var(--lt-shadow-sm);
}

.nav-pill-btn:hover {
  transform: translateY(-2px);
  box-shadow: var(--lt-shadow-md);
  border-color: #c2cde2;
}

.nav-pill-btn.active {
  background: linear-gradient(135deg, #162646 0%, #243c6b 100%);
  border-color: #162646;
  color: #ffffff;
  box-shadow: 0 10px 24px rgba(22, 38, 70, 0.22);
}

.nav-pill-icon {
  font-size: 22px;
}

.nav-pill-title {
  font-size: 14px;
  font-weight: 700;
}

.nav-pill-desc {
  font-size: 12px;
  opacity: 0.72;
  margin-top: 2px;
}

.workspace-grid {
  display: grid;
  grid-template-columns: 1.45fr 1fr;
  gap: 16px;
  align-items: start;
}

.chat-panel {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 205px);
  min-height: 540px;
  overflow: hidden;
}

.evidence-panel {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 205px);
  min-height: 540px;
  overflow: hidden;
}

.panel-header {
  padding: 14px 18px;
  border-bottom: 1px solid var(--lt-border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #fafbfd;
}

.panel-header-left,
.panel-header-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.panel-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--lt-text-primary);
}

.chat-feed {
  flex: 1;
  overflow-y: auto;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  background: #fcfdff;
}

.chat-empty {
  margin: auto;
  text-align: center;
  max-width: 520px;
  padding: 16px;
}

.empty-emblem {
  font-size: 38px;
  margin-bottom: 8px;
}

.chat-empty h3 {
  margin: 0 0 6px;
  font-size: 18px;
}

.chat-empty p {
  margin: 0 0 18px;
  font-size: 13px;
  color: var(--lt-text-secondary);
}

.starter-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.starter-card {
  text-align: left;
  padding: 12px;
  border-radius: 10px;
  border: 1px solid var(--lt-border);
  background: #ffffff;
  cursor: pointer;
  transition: all 0.18s ease;
}

.starter-card:hover {
  border-color: #1f3c7a;
  background: #f4f7fc;
  transform: translateY(-2px);
}

.starter-tag {
  display: inline-block;
  font-size: 11px;
  font-weight: 600;
  color: #1f3c7a;
  background: #e8effc;
  padding: 2px 7px;
  border-radius: 999px;
  margin-bottom: 6px;
}

.starter-q {
  font-size: 12.5px;
  line-height: 1.45;
  color: var(--lt-text-primary);
}

.chat-row {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  animation: ltFadeUp 0.25s ease both;
}

.chat-row.user {
  flex-direction: row-reverse;
}

.chat-avatar {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 700;
  flex-shrink: 0;
  background: #e8effc;
  color: #1f3c7a;
}

.chat-row.assistant .chat-avatar {
  background: linear-gradient(135deg, #1b2a4a 0%, #273c68 100%);
  color: #dfb65d;
}

.chat-bubble-wrap {
  max-width: 82%;
}

.chat-bubble {
  padding: 12px 15px;
  border-radius: 12px;
  white-space: pre-wrap;
  font-size: 14px;
  line-height: 1.72;
}

.chat-bubble.user {
  background: linear-gradient(135deg, #1b2a4a 0%, #263f73 100%);
  color: #ffffff;
  border-top-right-radius: 4px;
}

.chat-bubble.assistant {
  background: #ffffff;
  border: 1px solid var(--lt-border);
  color: var(--lt-text-primary);
  border-top-left-radius: 4px;
  box-shadow: var(--lt-shadow-sm);
}

.bubble-actions {
  margin-top: 4px;
  padding-left: 4px;
}

.chat-composer {
  padding: 12px 16px;
  border-top: 1px solid var(--lt-border);
  background: #ffffff;
}

.composer-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 8px;
}

.composer-hint {
  font-size: 12px;
  color: var(--lt-text-muted);
}

.evidence-body {
  flex: 1;
  overflow-y: auto;
  padding: 14px 16px;
}

.evidence-empty {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.ref-card {
  padding: 12px;
  border-radius: 10px;
  background: #f8fafd;
  border: 1px solid #e6ebf5;
  margin-bottom: 10px;
}

.ref-card.case {
  background: #fffcf5;
  border-color: #f3e5c2;
}

.ref-card-text {
  margin: 8px 0 0;
  font-size: 12.5px;
  line-height: 1.65;
  color: var(--lt-text-secondary);
  white-space: pre-wrap;
}

.section-card {
  padding: 20px 22px;
}

.section-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 16px;
}

.section-head.compact {
  align-items: center;
  margin-bottom: 0;
}

.section-head h3 {
  margin: 0 0 4px;
  font-size: 17px;
}

.section-head p {
  margin: 0;
  font-size: 13px;
  color: var(--lt-text-secondary);
}

.upload-dropzone {
  border: 2px dashed #cbd5e1;
  border-radius: 12px;
  padding: 26px 16px;
  text-align: center;
  cursor: pointer;
  background: #f9fbfe;
  transition: all 0.2s ease;
}

.upload-dropzone:hover,
.upload-dropzone.dragging {
  border-color: #1f3c7a;
  background: #eef4ff;
}

.upload-dropzone.has-file {
  border-color: #22c55e;
  background: #f3fbf6;
}

.drop-icon {
  font-size: 28px;
  margin-bottom: 6px;
}

.drop-filename {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--lt-text-primary);
}

.drop-filesize,
.drop-sub {
  font-size: 12px;
  color: var(--lt-text-muted);
  margin-top: 4px;
}

.drop-main {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--lt-text-secondary);
}

.pipeline-logs {
  background: #f8fafd;
  border-radius: 10px;
  padding: 12px 14px;
  border: 1px solid var(--lt-border);
}

.pipeline-log-item {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  color: #1e3a8a;
  padding: 4px 0;
}

.log-index {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: #dbeafe;
  color: #1e40af;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 700;
}

.char-counter {
  font-size: 12px;
  color: var(--lt-text-muted);
}

.doc-preview {
  margin-top: 18px;
  border: 1px solid var(--lt-border);
  border-radius: 12px;
  overflow: hidden;
}

.doc-preview-bar {
  padding: 10px 14px;
  background: #f8fafd;
  border-bottom: 1px solid var(--lt-border);
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
  font-weight: 600;
}

.doc-preview-body {
  padding: 16px;
  white-space: pre-wrap;
  font-size: 13.5px;
  line-height: 1.8;
  max-height: 440px;
  overflow-y: auto;
  background: #ffffff;
}

.checklist-box {
  white-space: pre-wrap;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--lt-text-secondary);
}

.history-pre {
  white-space: pre-wrap;
  background: #f8fafd;
  border: 1px solid var(--lt-border);
  padding: 14px;
  border-radius: 10px;
  font-size: 13px;
  line-height: 1.7;
  max-height: 400px;
  overflow-y: auto;
}

@media (max-width: 960px) {
  .nav-pills {
    grid-template-columns: 1fr 1fr;
  }
  .workspace-grid {
    grid-template-columns: 1fr;
  }
  .chat-panel,
  .evidence-panel {
    height: auto;
    min-height: 420px;
  }
}
</style>
