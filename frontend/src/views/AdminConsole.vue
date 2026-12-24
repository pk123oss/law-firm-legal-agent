<template>
  <el-container style="min-height: 100vh;">
    <el-header style="background: #3b2a1a; color: #fff; display: flex; align-items: center; justify-content: space-between;">
      <div style="font-size: 18px; font-weight: 600;">律所智能体 · 管理后台（知识库版本 & Agent 监控）</div>
      <div>
        <span style="margin-right: 16px; font-size: 14px;">{{ user?.full_name }}</span>
        <el-button size="small" @click="logout">退出</el-button>
      </div>
    </el-header>

    <el-main style="max-width: 1280px; width: 100%; margin: 0 auto;">
      <el-tabs type="border-card">
        <el-tab-pane label="知识库版本管理与向量化入库">
          <div style="display: flex; gap: 10px; margin-bottom: 14px;">
            <el-input v-model="newVer.version_tag" placeholder="新版本号（如 v1.1.0）" style="width: 180px;" />
            <el-input v-model="newVer.description" placeholder="版本更新说明" style="width: 320px;" />
            <el-button type="primary" :loading="ingesting" @click="triggerIngest">重新解析切片并向量化入库</el-button>
          </div>
          <el-table :data="versions" border size="small">
            <el-table-column prop="version_tag" label="版本号" width="120" />
            <el-table-column prop="description" label="更新说明" />
            <el-table-column prop="doc_count" label="文档数" width="90" />
            <el-table-column prop="chunk_count" label="切片数" width="90" />
            <el-table-column prop="is_active" label="当前生效" width="90" />
            <el-table-column prop="created_at" label="创建时间" width="180" />
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="智能体工作流监控与人工抽检">
          <el-table :data="logs" border size="small">
            <el-table-column prop="id" label="ID" width="60" />
            <el-table-column prop="workflow_name" label="工作流" width="130" />
            <el-table-column prop="node_name" label="执行节点" width="190" />
            <el-table-column prop="output_summary" label="输出摘要" />
            <el-table-column prop="duration_ms" label="耗时(ms)" width="90" />
            <el-table-column prop="inspection_status" label="抽检状态" width="100" />
            <el-table-column label="抽检操作" width="160">
              <template #default="{ row }">
                <el-button size="small" type="success" @click="inspect(row.id, 'approved')">合规</el-button>
                <el-button size="small" type="danger" @click="inspect(row.id, 'flagged')">标记</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="用户与安全风控">
          <el-table :data="users" border size="small">
            <el-table-column prop="id" label="ID" width="60" />
            <el-table-column prop="username" label="用户名" />
            <el-table-column prop="employee_id" label="工号" />
            <el-table-column prop="role" label="角色" />
            <el-table-column prop="full_name" label="姓名" />
          </el-table>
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
const versions = ref([])
const logs = ref([])
const users = ref([])
const ingesting = ref(false)
const newVer = reactive({ version_tag: 'v1.0.1', description: '增量更新本地法律知识库' })

const loadAll = async () => {
  const [v, l, u] = await Promise.all([
    api.get('/admin/kb/versions'),
    api.get('/admin/monitor/logs'),
    api.get('/admin/users')
  ])
  versions.value = v.data
  logs.value = l.data
  users.value = u.data
}

onMounted(loadAll)

const triggerIngest = async () => {
  ingesting.value = true
  try {
    const { data } = await api.post('/admin/kb/ingest', newVer)
    ElMessage.success(`入库完成：${data.doc_files} 份文档，${data.chunks} 个切片`)
    await loadAll()
  } finally {
    ingesting.value = false
  }
}

const inspect = async (id, status) => {
  await api.post(`/admin/monitor/logs/${id}/inspect`, { inspection_status: status })
  ElMessage.success('已更新抽检状态')
  await loadAll()
}

const logout = () => {
  localStorage.clear()
  router.push('/login')
}
</script>
