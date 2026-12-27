<template>
  <div class="mx-top mx-title">
    <div>
      <h2>运行追踪</h2>
      <p>保留当前工作台各任务最近一次请求的指标，刷新后清空。</p>
    </div>
    <div class="mx-seg">
      <button v-for="kind in kinds" :key="kind" :aria-pressed="focus === kind" @click="focus = kind; $emit('select',kind)">
        {{ names[kind] }}<i v-if="traces[kind]?.state === 'running'" class="mx-dot"></i>
      </button>
    </div>
  </div>
  <form v-if="focus === 'demo'" class="mx-card demo" @submit.prevent="run">
    <label for="demo-query">本地试跑</label>
    <input id="demo-query" v-model="question" maxlength="500" :disabled="running" placeholder="输入测试问题" />
    <button class="mx-button mx-primary" :disabled="running || !question.trim()">
      <el-icon><VideoPlay /></el-icon>{{ running ? '生成中' : '运行一次' }}
    </button>
    <span class="mx-muted">不写入咨询历史</span>
  </form>
  <section v-if="!trace" class="mx-card mx-pad">
    <h3>一次咨询如何生成回答</h3>
    <div class="steps">
      <div v-for="[label,hint] in example" :key="label">
        <strong>{{ label }}</strong><span>{{ hint }}</span>
      </div>
    </div>
    <p>点击“运行一次”查看检索向量、法条得分和实际耗时。生成结束后，拖动时间轴可回看回答的形成过程。</p>
  </section>
  <div v-else class="mx-side">
    <section class="mx-card mx-pad">
      <div class="mx-top">
        <h3>{{ names[focus] }} · {{ trace.model || overview.model || '请求中' }}</h3>
        <span class="state" :class="trace.state">{{ states[trace.state] }}</span>
      </div>
      <p v-if="focus === 'demo' && trace.question !== question.trim()" class="warn">下方为上次试跑结果，问题是「{{ trace.question }}」</p>
      <div class="steps" v-if="focus !== 'contract'">
        <div v-for="[title,text] in steps" :key="title">
          <strong>{{ title }}</strong><span>{{ text }}</span>
        </div>
      </div>
      <p v-if="trace.state === 'fallback'" class="warn">{{ fallback }}</p>
      <p v-if="trace.state === 'error'" class="warn">未收到完成事件，请检查服务连接、输入内容或登录状态。</p>
      <StreamTimeline v-if="trace.arrivals?.length" :key="trace.started" :trace="trace" />
      <template v-if="focus === 'contract'">
        <p>合同正文 {{ fmt(trace.input_chars, ' 字') }} · 按 LangGraph 实际执行顺序展示，未发现风险时直接汇总报告。</p>
        <div class="node" v-for="n in trace.nodes" :key="n.key">
          <div class="mx-top">
            <strong>{{ n.node_name.split('(')[0] }}</strong>
            <span class="mx-muted">{{ n.status !== 'success' ? '规则回退' : n.key === 'compile_report' ? '本地汇总' : '模型调用' }} · {{ n.duration_ms }} ms</span>
          </div>
          <p>{{ n.input_summary }} → {{ n.output_summary }}</p>
          <p v-if="n.rule_count === 0" class="warn">本次未加载合同风险规则，无法执行本地规则比对。请检查知识库中的合同风险条款审查清单。</p>
          <code v-if="n.metrics">输入 {{ fmt(n.metrics.prompt_eval_count) }} · 输出 {{ fmt(n.metrics.eval_count) }} Tokens</code>
        </div>
        <p v-if="running">等待下一节点返回…</p>
      </template>
      <template v-else-if="trace.vector">
        <div class="mx-top">
          <h3>检索向量 · {{ trace.vector.length }} 维</h3>
          <span class="mx-muted">负值 <i class="negative"></i> 零 <i></i> 正值 <i class="positive"></i></span>
        </div>
        <div class="vector" v-memo="[trace.vector]">
          <span v-for="(v,i) in trace.vector" :key="i" :class="{positive: v>0, negative: v<0}"
                :style="{opacity: v ? .4 + .6*Math.abs(v)/max : 1}" :title="'维度 '+i+' · '+v"></span>
        </div>
        <p>字符与相邻字符对经特征哈希和 L2 归一化，{{ nonzero }} 个非零分量。检索库共 {{ fmt(overview.chunks) }} 个切片。</p>
        <div class="mx-separator"></div>
        <div class="mx-top"><h3>混合检索结果</h3><span class="mx-muted">余弦相似度 + 0.08 × 关键词命中数</span></div>
        <div class="hit" v-for="(hit,i) in trace.refs" :key="i">
          <span :class="{ side: hit.category === 'cases' }">{{ hit.category === 'laws' ? '入模' : '旁列' }}</span>
          <div>{{ hit.source }} {{ hit.category === 'laws' ? hit.article_no : '' }}</div>
          <code>{{ hit.score.toFixed(4) }}</code>
        </div>
        <p>法条 {{ trace.context_chars }} 字和 {{ trace.history_messages }} 条历史消息进入提示词，类案仅供界面参考。</p>
        <button v-if="focus === 'demo' && trace.question?.length <= 160" class="mx-link" :disabled="computing"
                @click="$emit('lab', trace.question)">{{ computing ? '逐层实验计算中' : '用问题原文做逐层实验 →' }}</button>
      </template>
      <template v-else-if="focus === 'doc' && trace.template">
        <h3>{{ trace.template }}</h3>
        <p>截取模板前 1,500 字以内的内容，和案情、系统指令共同组成模型输入。生成的文书在起草页查看。</p>
      </template>
    </section>
    <aside class="mx-card mx-pad">
      <div class="mx-top"><h3>请求指标</h3><span class="mx-muted">本次实测</span></div>
      <div class="speed">{{ speed ?? '—' }} <small>tok/s</small></div>
      <p>生成速率 · 按模型解码耗时计算</p>
      <div class="mx-separator"></div>
      <div class="mx-list">
        <div class="mx-top" v-for="[name,value] in measures" :key="name">{{ name }}<b>{{ value }}</b></div>
      </div>
      <button v-if="matches && trace.model === overview.model && trace.metrics.prompt_eval_count > 0
                && trace.metrics.prompt_eval_count <= overview.num_ctx"
              class="mx-button simulate" @click="$emit('simulate', trace.metrics.prompt_eval_count)">
        按本次输入推演维度 →
      </button>
      <div class="mx-separator"></div>
      <p>{{ focus === 'contract' ? '模型指标合计已返回计数的节点，规则和本地汇总不产生 Token。' :
        '首段计时从后端收到请求开始。片段数按流式事件统计，每个片段可能包含多个 Token。' }}</p>
      <p>Token 与解码耗时来自 Ollama 完成事件。未返回的指标显示为 —。</p>
    </aside>
  </div>
</template>

<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { VideoPlay } from '@element-plus/icons-vue'
import StreamTimeline from './StreamTimeline.vue'
const props = defineProps({ traces: Object, overview: Object, focusRun: String, matches: Boolean, computing: Boolean })
const emit = defineEmits(['demo','simulate','lab','select'])
const names = { demo: '试跑', consult: '法律咨询', doc: '文书起草', contract: '合同审查' }
const states = { running: '执行中', fallback: '已触发回退', done: '已完成', error: '请求中断' }
const kinds = computed(() => Object.keys(names).filter(k => k === 'demo' || props.traces[k]))
const focus = ref(props.focusRun || Object.values(props.traces).sort((a,b) => b.started - a.started)[0]?.kind || 'demo')
const trace = computed(() => props.traces[focus.value])
const running = computed(() => trace.value?.state === 'running')
const question = ref(props.traces.demo?.question || '劳动合同约定一年，试用期可以定为六个月吗？请简要回答。')
function run() {
  const text = question.value.trim()
  if (!text || running.value) return
  emit('demo', text)
}
const fallback = computed(() => ({
  contract: '部分步骤采用了本地规则，请以各节点状态为准。',
  doc: '模型未正常完成，已使用模板填充。模板内容不计入模型输出。'
}[focus.value] || '推理服务未完成回答。检索结果仍可查看，回退提示不计入模型输出。'))
const now = ref(Date.now())
let timer
watch(running, (active) => {
  clearInterval(timer)
  now.value = Date.now()
  if (active) timer = setInterval(() => { now.value = Date.now() }, 250)
}, { immediate: true })
onUnmounted(() => clearInterval(timer))
const max = computed(() => Math.max(...trace.value.vector.map(Math.abs)) || 1)
const nonzero = computed(() => trace.value.vector.filter(Boolean).length)
const fmt = (value, unit = '') => value == null ? '—' : value.toLocaleString('en-US') + unit
const example = [['问题输入','中文特征哈希'],['知识检索','法条与类案'],['提示组装','法条与问题'],['模型生成','流式解码']]
const steps = computed(() => {
  const t = trace.value
  return [[focus.value === 'doc' ? '案情输入' : '问题输入',fmt(t.input_chars,' 字')],
    focus.value === 'doc' ? ['模板载入',fmt(t.context_chars,' 字')] : ['知识检索',fmt(t.retrieval_ms, ' ms')],
    ['模型输入',fmt(t.metrics.prompt_eval_count,' Tokens')], ['流式生成',t.chars+' 字符']]
})
const counts = computed(() => {
  if (focus.value !== 'contract') return trace.value.metrics
  const all = {}
  for (const node of trace.value.nodes) {
    for (const [k,v] of Object.entries(node.metrics || {})) all[k] = (all[k] || 0) + v
  }
  return all
})
const speed = computed(() => {
  const m = counts.value
  return m.eval_duration > 0 && m.eval_count != null ? (m.eval_count * 1e9/m.eval_duration).toFixed(1) : null
})
const measures = computed(() => {
  const t = trace.value, m = counts.value
  const ms = n => n == null ? '—' : (n/1e6).toFixed(1) + ' ms'
  return [
    ['请求耗时',fmt(running.value ? Math.max(0,now.value-t.started) : t.elapsed,' ms')],
    ...(t.kind === 'contract' ? [['完成节点', t.nodes.length]] : [
      [m.first_text_ms == null && t.firstMs != null ? '首段到达浏览器' : '首段响应', fmt(m.first_text_ms ?? t.firstMs, ' ms')], ['输出片段', t.fragments]]),
    ['输入 Token',fmt(m.prompt_eval_count)], ['输出 Token',fmt(m.eval_count)],
    ['模型加载',ms(m.load_duration)], ['提示词计算',ms(m.prompt_eval_duration)],
    ['解码耗时',ms(m.eval_duration)], ['模型总耗时',ms(m.total_duration)]
  ]
})
</script>

<style scoped>
.demo { display: flex; flex-wrap: wrap; align-items: center; gap: 15px; padding: 16px 20px; margin-bottom: 16px; }
.demo input { flex: 1; min-width: 210px; padding: 9px 12px; background: #0a1321; }
.steps { display: grid; grid-template-columns: repeat(4,1fr); gap: 22px; margin: 20px 0 24px; }
.steps div { display: grid; gap: 5px; position: relative; background: #16273b; border-radius: 7px; padding: 14px; }
.steps div + div::before { content: '→'; position: absolute; top: 34%; left: -18px; color: var(--dim); }
.steps span, .node code { color: #8cbfff; font-size: 13px; }
.speed { font: 600 40px var(--mono); color: var(--mint); margin-top: 22px; }
.speed small { font-size: 17px; }
.simulate { margin-top: 18px; color: var(--mint); width: 100%; }
.mx .state, .hit > span { color: var(--mint); font-size: 12px; }
.mx .warn, .mx .fallback, .mx .error { color: #ffc07b; overflow-wrap: anywhere; }
.vector { display: grid; grid-template-columns: repeat(48,1fr); gap: 3px; margin: 12px 0; }
.vector span, .mx-muted i { display: inline-block; height: 11px; background: #243247; border-radius: 2px; }
.mx-muted i { width: 10px; margin: 0 4px; }
.mx .negative { background: #ae8bff; }
.mx .positive { background: #52e5cc; }
.hit { display: grid; grid-template-columns: auto 1fr auto; gap: 10px; align-items: center; margin: 13px 0; font-size: 13px; }
.hit > span { background: #163337; border-radius: 4px; padding: 2px 6px; }
.hit .side { color: #b9a6ff; background: #292643; }
.node { padding: 14px; background: #0b1524; border-radius: 9px; margin-top: 15px; line-height: 1.9; white-space: pre-wrap; overflow-wrap: anywhere; }
.mx-list { gap: 17px; }
@media(max-width:680px) {
  .steps { grid-template-columns: 1fr 1fr; }
  .steps div:nth-child(3)::before { display: none; }
  .vector { grid-template-columns: repeat(24,1fr); }
  .demo input { order: 4; flex-basis: 100%; }
}
</style>
