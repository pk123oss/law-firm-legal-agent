<template>
  <div class="mx" ref="page">
    <header class="mx-bar">
      <div class="mx-wide mx-line">
        <h1><el-icon><Box /></el-icon>模型透视</h1>
        <nav aria-label="模型视图">
          <button v-for="item in tabs" :key="item.key" :aria-pressed="tab === item.key" @click="tab = item.key">
            <el-icon><component :is="item.icon" /></el-icon>{{ item.title }}
            <i v-if="item.key === 'runtime' && busy" class="mx-dot"></i>
            <i v-if="item.key === 'lab' && computing" class="mx-dot"></i>
          </button>
        </nav>
        <div class="mx-actions">
          <button class="mx-status" :class="{ online: overview.metadata }" :disabled="checking"
                  title="重新读取 Ollama 模型信息" @click="refresh">
            <i class="mx-dot"></i>{{ checking ? '读取中' : overview.metadata ? 'Ollama 已连接' : failed ? '后端未连接' : '模型不可用' }}
            <el-icon><Refresh /></el-icon>
          </button>
          <button class="mx-close" @click="$emit('exit')" title="返回工作台 (Esc)" aria-label="返回工作台">
            <el-icon><Close /></el-icon>
          </button>
        </div>
      </div>
    </header>
    <main class="mx-wide">
      <div v-if="!checking && !matches && tab !== 'lab'" class="mx-notice">
        {{ overview.metadata ? '当前模型 ' + overview.model + ' 与 v4 快照不一致。' :
        '未读取到当前模型元数据。' }} 结构和权重展示项目的 law-qwen:v4 快照，运行追踪以实际请求为准。
      </div>
      <section v-if="['structure','weights'].includes(tab)" class="mx-summary">
        <div class="mx-identity">
          <h2>{{ p.model }} <small>{{ p.quantization }}</small></h2>
          <div>Qwen2.5-7B · LoRA v4 · GGUF</div>
        </div>
        <div v-for="[name, val] in summary" :key="name" class="mx-stat">
          <span>{{ name }}</span><strong>{{ val }}</strong>
        </div>
      </section>
      <LayerLab v-if="visitedLab" v-show="tab === 'lab'" ref="lab" v-model:layer="layer" :trial="traces.demo"
                :active="tab === 'lab'" @busy="computing = $event" @structure="openStructure" @trial="reviewTrial" />
      <Architecture v-if="tab === 'structure'" v-model:layer="layer" :num-ctx="matches ? overview.num_ctx : 4096"
                    :request-length="requestLength" :start-detail="startDetail"
                    :start-node="startNode" @weights="tab = 'weights'" @lab="tab = 'lab'" />
      <Weights v-else-if="tab === 'weights'" v-model:layer="layer" @structure="openStructure(2,requestLength)" />
      <Runtime v-else-if="tab === 'runtime'" :traces="traces" :overview="overview" :focus-run="selectedRun"
               :computing="computing" :matches="matches" @select="selectedRun = $event"
               @simulate="simulate" @demo="$emit('demo', $event)" @lab="fromTrial" />
      <Benchmarks v-else-if="tab === 'report'" :data="overview.benchmarks" :checking="checking" />
    </main>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { Box, Close, Cpu, DataAnalysis, DataLine, Grid, Refresh, Share } from '@element-plus/icons-vue'
import api from '../api'
import p from './v4.json'
import Architecture from './Architecture.vue'
import LayerLab from './LayerLab.vue'
import Runtime from './Runtime.vue'
import Weights from './Weights.vue'
import Benchmarks from './Benchmarks.vue'
import './explorer.css'

const props = defineProps({ initialTab: String, focusRun: String, traces: Object })
defineEmits(['exit', 'demo'])
const tab = ref(props.initialTab)
const selectedRun = ref(props.focusRun)
const page = ref()
const lab = ref()
const computing = ref(false)
const visitedLab = ref(tab.value === 'lab')
watch(tab, key => {
  if (key === 'lab') visitedLab.value = true
  page.value.closest('dialog')?.scrollTo(0, 0)
})
async function fromTrial(text) {
  tab.value = 'lab'
  await nextTick()
  lab.value?.prefill(text)
}
function reviewTrial() {
  selectedRun.value = 'demo'
  tab.value = 'runtime'
}
const requestLength = ref(0)
const startNode = ref(2)
const startDetail = ref(false)
function simulate(tokens) {
  openStructure(4, tokens)
}
function openStructure(node, tokens, detail = false) {
  requestLength.value = tokens
  startNode.value = node
  startDetail.value = detail
  tab.value = 'structure'
}
const tabs = [
  { key: 'structure', title: '模型结构', icon: Share },
  { key: 'lab', title: '逐层实验', icon: Cpu },
  { key: 'weights', title: '权重分布', icon: Grid },
  { key: 'runtime', title: '运行追踪', icon: DataLine },
  { key: 'report', title: '模型评测', icon: DataAnalysis }
]
const layer = ref(14)
const overview = ref({})
const checking = ref(true)
const failed = ref(false)
const busy = computed(() => Object.values(props.traces).some(t => t.state === 'running'))
const matches = computed(() => overview.value.model === p.model && overview.value.metadata?.family === 'qwen2'
  && ['layers', 'parameters', 'hidden', 'quantization'].every(k => overview.value.metadata[k] === p[k]))
const summary = [
  ['参数量', (p.parameters / 1e9).toFixed(2) + ' B'], ['解码层数', p.layers],
  ['隐藏维度', p.hidden.toLocaleString('en-US')], ['Q / KV 头', p.heads + ' / ' + p.kvHeads],
  ['前馈维度', p.ffn.toLocaleString('en-US')], ['词表输出维度', p.vocab.toLocaleString('en-US')]
]
async function refresh() {
  checking.value = true
  failed.value = false
  try {
    overview.value = (await api.get('/model/overview', { timeout: 6000 })).data
  } catch {
    failed.value = true
    overview.value = {}
  } finally {
    checking.value = false
  }
}
onMounted(refresh)
</script>
