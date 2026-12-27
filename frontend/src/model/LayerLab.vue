<template>
  <section class="lab">
    <form class="mx-top launch" @submit.prevent="start()">
      <div>
        <h2>逐层实验</h2>
        <span class="mx-muted">law-qwen:v4 · 本地 GGUF</span>
      </div>
      <div class="entry">
        <input v-model="draft" maxlength="160" :disabled="running" aria-label="实验输入" @input="warning = ''"
               placeholder="输入短文本，观察模型怎样预测下一个 Token" />
        <button type="button" :disabled="loading || running" @click="resetExample">还原示例</button>
      </div>
      <button v-if="running" type="button" class="mx-button stop" @click="stop"><el-icon><VideoPause /></el-icon>停止计算</button>
      <button v-else type="submit" class="mx-button mx-primary" :disabled="loading || !draft.trim()">
        <el-icon><CaretRight /></el-icon>运行实验
      </button>
    </form>
    <div class="instructions mx-muted">
      直接计算原文，最多 32 个 Token。独立于咨询流程，不附加法条、历史或聊天模板。
      <button v-if="previous && !running" class="mx-link" @click="back">撤回上次续写</button>
    </div>
    <div v-if="warning" role="alert" class="mx-notice">{{ warning }}</div>
    <p v-else-if="modified" class="mx-notice">输入已变更，点击“运行实验”更新下方结果。</p>
    <div v-if="loading || (!result && running)" class="mx-card mx-pad">{{ loading ? '正在载入实验记录…' : '正在载入分词器…' }}</div>
    <template v-else-if="result">
      <div v-if="trial?.question === draft && result.text === draft && trial.metrics.prompt_eval_count" class="compare mx-top">
        <div class="mx-row">
          <span>问题原文 <b>{{ result.tokens.length }} Tokens</b></span>
          <span>加入系统提示、{{ trial.context_chars.toLocaleString('en-US') }} 字参考法条及聊天模板</span>
          <span>{{ trial.model }} 试跑上报 <b>{{ trial.metrics.prompt_eval_count.toLocaleString('en-US') }} Tokens</b></span>
        </div>
        <button class="mx-link" @click="$emit('trial')">回看试跑 →</button>
      </div>
      <section class="tokens mx-card">
        <div class="token-title">
          <h3>输入序列</h3>
          <span class="mx-muted">{{ result.tokens.length }} Tokens</span>
        </div>
        <div ref="tokenRow" class="token-row">
          <button v-for="(t,i) in result.tokens" :key="i" :aria-pressed="i === position"
                  :title="'位置 '+(i+1)+' · Token ID '+t.id + (t.split ? ' · 字节片段' : '')" @click="position = i">
            <span>{{ displayToken(t) }}</span>
            <code>{{ t.id }}</code>
          </button>
        </div>
        <div class="run-info" aria-live="polite">
          <span v-if="running"><i class="mx-dot"></i>{{ stage }}</span>
          <span v-else-if="result.sample">示例实算记录</span>
          <span v-else>本次实算 · {{ (result.output.ms / 1000).toFixed(2) }} s</span>
          <code>1 × {{ result.tokens.length }} × {{ model.hidden }}</code>
        </div>
      </section>
      <div class="mx-side">
        <div class="mx-card layers">
          <div class="mx-top layer-head">
            <div class="mx-row">
              <h3>解码层 <code>{{ current || '—' }} / {{ model.layers }}</code></h3>
              <div class="buttons">
                <button aria-label="实验上一层" :disabled="running || current <= 1" @click="seek(current - 1)"><el-icon><ArrowLeft /></el-icon></button>
                <button :disabled="running || !current" class="player" @click="toggle">
                  <el-icon><VideoPause v-if="replaying" /><VideoPlay v-else /></el-icon>{{ replaying ? '暂停' : '回放' }}
                </button>
                <button aria-label="实验下一层" :disabled="running || current >= model.layers" @click="seek(current + 1)"><el-icon><ArrowRight /></el-icon></button>
              </div>
              <button class="rate" :disabled="running" title="切换回放速度" @click="changeSpeed">{{ speed }}×</button>
            </div>
            <div class="mx-seg">
              <button v-for="(label,key) in views" :key="key" :aria-pressed="view === key" @click="view = key">{{ label }}</button>
            </div>
          </div>
          <div class="activation">
            <div class="mx-top mx-muted">
              <span>位置 {{ position + 1 }} · {{ displayToken(result.tokens[position]) }} 的隐藏状态 RMS</span>
              <div class="mx-row">
                <span v-if="frame?.ms != null">本层 {{ frame.ms.toFixed(1) }} ms</span>
                <code>{{ frame ? frame.rms[position].toFixed(4) : '—' }}</code>
              </div>
            </div>
            <div class="depth-bars" aria-label="各层隐藏状态均方根">
              <button v-for="n in model.layers" :key="n" :disabled="running || n > result.layers.length"
                      :aria-label="'查看第 '+n+' 层'" :aria-pressed="current === n"
                      :title="result.layers[n-1] ? '第 '+n+' 层 · RMS '+result.layers[n-1].rms[position].toFixed(5) : '等待计算'"
                      @click="seek(n)">
                <span><i :style="{height: (magnitudes[n-1] || 0) / peak * 100 + '%'}"></i></span>
                <code>{{ n }}</code>
              </button>
            </div>
          </div>
          <div v-if="!frame" class="waiting"><el-icon class="is-loading"><Loading /></el-icon>{{ stage }}</div>
          <AttentionMap v-else-if="view === 'attention'" :frame="frame" :tokens="result.tokens"
                        v-model:position="position" v-model:head="head" />
          <LayerFlow v-else-if="view === 'detail' && active" :frame="frame" :position="position" :input="layerInput"
                     :playing="replaying || running" v-model:node="detailNode" v-model:head="head" @matrix="inspectHead" />
          <div v-else-if="active" class="lab-scene">
            <NetworkScene :nodes="sceneNodes" :detail="false" :active="2" :layer="current"
                          :playing="(replaying || running) && active" @select="pickNode" />
          </div>
          <div v-if="frame" class="mx-top measures">
            <div v-for="[key,value] in stats" :key="key" :title="key+'的均方根'">
              <span>{{ key }}</span><code>{{ value.toFixed(4) }}</code>
            </div>
            <button v-if="view !== 'detail'" class="mx-link" @click="view = 'detail'">拆解第 {{ current }} 层 <el-icon><ArrowRight /></el-icon></button>
            <button v-else class="mx-link" @click="toStructure(detailNode,true)">查看维度推演 <el-icon><ArrowRight /></el-icon></button>
          </div>
        </div>
        <Prediction :key="resetCount" :result="result" :running="running" :stage="stage" :modified="modified" @append="append" />
      </div>
      <p class="caption">每层柱高表示所选位置在 3,584 个通道上的均方根（RMS）。{{ view === 'attention' ? '注意力权重描述模型对各位置的分配，不能据此判断法律依据。' : '节点数值为当前分词位置的 RMS，三维板块和流线为结构示意。' }}{{ result.tokens.some(t => t.split) ? '带 # 的编号表示单独解码时不完整的字节片段。' : '' }}</p>
    </template>
  </section>
</template>

<script setup>
import { computed, ref, watch, onBeforeUnmount } from 'vue'
import { ArrowLeft, ArrowRight, VideoPause, VideoPlay, CaretRight, Loading } from '@element-plus/icons-vue'
import AttentionMap from './AttentionMap.vue'
import LayerFlow from './LayerFlow.vue'
import Prediction from './Prediction.vue'
import NetworkScene from './NetworkScene.vue'
import { displayToken, useExperiment } from './experiment'
import model from './v4.json'

const props = defineProps({ active: Boolean, trial: Object })
const emit = defineEmits(['structure','busy','trial'])
const layer = defineModel('layer', { type: Number })
const { result, draft, running, warning, loading, position, previous, reset, undo, run, stop } = useExperiment(emit)
const modified = computed(() => !!result.value && !running.value && draft.value !== result.value.text)
// While streaming, follow the worker locally. Browsing another tab must not move its layer selector.
const current = computed(() => running.value && !result.value?.output
  ? result.value?.layers.length || 0 : Math.min(layer.value, result.value?.layers.length || 0))
const frame = computed(() => result.value?.layers[current.value-1])
const stage = computed(() => {
  const count = result.value?.layers.length
  if (result.value?.output || !count) return '分词与嵌入…'
  return count < model.layers ? '已完成 '+count+' / '+model.layers+' 层' : '正在投影到词表…'
})
const magnitudes = computed(() => result.value.layers.map(f => f.rms[position.value]))
const peak = computed(() => Math.max(...magnitudes.value, 1e-8))
const layerInput = computed(() => (result.value.layers[current.value-2]?.rms || result.value.embedding)[position.value])
const stats = computed(() => {
  const i = position.value
  return [['层输入', layerInput.value],
    ['注意力输出',frame.value.attn[i]],['前馈输出',frame.value.ffn[i]],['层输出',frame.value.rms[i]]]
})
const head = ref(0)
const detailNode = ref(1)
const resetCount = ref(0)
const views = { attention: '注意力矩阵', scene: '三维数据流', detail: '层内计算' }
const view = ref('attention')
const sceneNodes = computed(() => [
  ['输入序列', result.value.tokens.length+' Tokens','#51f5cf'],
  ['词嵌入', 'D = '+model.hidden,'#29caff'],
  ['解码器','RMS '+frame.value.rms[position.value].toFixed(3),'#5b8cff'],
  ['归一化','RMSNorm','#b08bff'],['词表投影',model.vocab+' logits','#ffa347'],
  ['下一词','Top 8','#ffd587']
].map(([label,short,color])=>({label,short,color})))
const tokenRow = ref(null)
function revealToken() {
  const row = tokenRow.value
  const selected = row?.children[position.value]
  if (!selected || !props.active) return
  if (selected.offsetLeft < row.scrollLeft || selected.offsetLeft + selected.offsetWidth > row.scrollLeft + row.clientWidth) {
    row.scrollLeft = selected.offsetLeft - (row.clientWidth - selected.offsetWidth)/2
  }
}
watch([position, () => result.value?.tokens, () => props.active], revealToken, { flush: 'post' })
watch(tokenRow, (row, _, cleanup) => {
  if (!row) return
  const observer = new ResizeObserver(revealToken)
  observer.observe(row)
  cleanup(() => observer.disconnect())
})

const replaying = ref(false)
const speed = ref(1)
let timer
function pause() {
  clearInterval(timer)
  replaying.value = false
}
function seek(n) {
  if (running.value) return
  pause()
  layer.value = n
}
function play() {
  pause()
  replaying.value = true
  timer = setInterval(() => {
    if (layer.value < model.layers) layer.value++
    if (layer.value === model.layers) pause()
  }, 650 / speed.value)
}
function toggle() {
  if (replaying.value) return pause()
  if (layer.value === model.layers) layer.value = 1
  play()
}
function changeSpeed() {
  speed.value = speed.value === 1 ? 2 : speed.value === 2 ? .5 : 1
  if (replaying.value) play()
}
function toStructure(index, detail = false) {
  if (current.value) layer.value = current.value
  emit('structure', index, result.value.tokens.length, detail)
}
function inspectHead(query) {
  head.value = query
  view.value = 'attention'
}
function pickNode(index, num) {
  if (num) seek(num)
  else if (index === 2) view.value = 'detail'
  else toStructure(index)
}
async function start(text = draft.value, continuation = false) {
  pause()
  if (await run(text, continuation) && props.active) layer.value = model.layers
}
function append(piece) {
  start(result.value.text + piece, true)
}
function back() { pause(); undo() }
function resetExample() {
  pause()
  reset()
  head.value = 0
  detailNode.value = 1
  resetCount.value++
}
watch(() => props.active, visible => { if (!visible) pause() })
onBeforeUnmount(pause)
defineExpose({ prefill(text) { if (!running.value) { warning.value = ''; draft.value = text } } })
</script>

<style scoped>
.lab { --edge: clamp(15px,1.4vw,24px); }
.launch { margin: 20px 0 6px; gap: 14px; }
.launch h2 { display: inline-block; margin-right: 14px; vertical-align: middle; }
.entry {
  display: flex; background: #101d2e; border: 1px solid #2c4059; border-radius: 8px;
  padding: 0 13px 0 0; flex: 1; min-width: 230px; align-items: center;
}
.entry:focus-within { border-color: var(--mint); }
.entry input:not([type=range]) { flex: 1; min-width: 0; background: none; border: none; font-size: 15px; padding: 10px 13px; outline: none; }
.entry button { font-size: 12px; color: var(--blue); min-height: 34px; padding-left: 8px; }
.launch > .mx-button { padding: 10px 18px; font-size: 14px; }
.stop { color: #ffc77e; }
.instructions { margin: 0 0 15px; }
.instructions button { margin-left: 10px; }
.compare { margin-bottom: 13px; padding: 11px var(--edge); background: #14253b; border-radius: 9px; font-size: 13px; }
.compare span { color: #adbed9; }
.compare b { color: var(--mint); margin-left: 4px; }
.compare span + span::before { content: '→'; margin-right: 10px; color: var(--blue); }
.lab .mx-notice { font-size: 13px; margin: 0 0 12px; color: #ffbc78; }
.tokens { padding: 13px var(--edge); display: flex; align-items: center; gap: 18px; margin-bottom: 15px; }
.token-title, .run-info { white-space: nowrap; }
.token-title h3 { margin-bottom: 2px; font-size: 14px; }
.token-row { flex: 1; display: flex; position: relative; gap: 7px; min-width: 0; overflow-x: auto; padding: 2px; }
.token-row button {
  display: grid; gap: 2px; flex: 0 0 auto; padding: 5px 11px; min-width: 58px;
  background: #18283d; color: #deebfc; border: 1px solid #29435f; border-radius: 7px;
}
.token-row code { color: var(--dim); font-size: 11px; }
.token-row button[aria-pressed=true] { background: #153636; border-color: #45bdaa; }
.token-row button[aria-pressed=true] :is(span,code) { color: var(--mint); }
.token-row button:hover { border-color: var(--blue); }
.run-info { display: grid; gap: 5px; justify-items: end; font-size: 12px; color: var(--mint); }
.run-info span { display: flex; gap: 7px; align-items: center; }
.run-info code { font-size: 13px; color: #bcd1e9; }
.layers { display: flex; flex-direction: column; overflow: hidden; }
.layer-head { padding: var(--edge) var(--edge) 0; }
.layer-head h3 code { color: var(--mint); margin: 0 4px; }
.buttons { border: 1px solid #2c4058; display: flex; border-radius: 7px; overflow: hidden; }
.buttons button { min-width: 30px; height: 30px; color: #b9cfe8; font-size: 12px; }
.buttons button:not(:disabled):hover { background: #1b3951; }
.buttons .player { padding: 0 9px; background: #17293d; color: #e0ecff; }
.layer-head .rate { font: 13px var(--mono); min-width: 29px; color: var(--dim); }
.activation { padding: 13px var(--edge) 15px; border-bottom: 1px solid var(--line); }
.activation .mx-top code { color: var(--mint); font-size: 14px; }
.depth-bars { display: flex; gap: clamp(2px,.45vw,9px); margin-top: 8px; }
.depth-bars button { flex: 1; flex-direction: column; min-width: 0; gap: 4px; font: 11px var(--mono); color: var(--dim); }
.depth-bars span { width: 100%; height: clamp(40px,6vh,78px); display: flex; align-items: end; background: #1b2b40; border-radius: 3px; }
.depth-bars i { width: 100%; border-radius: 3px; min-height: 1px; background: #5689dd; }
.depth-bars button[aria-pressed=true] { color: var(--mint); }
.depth-bars button[aria-pressed=true] i, .depth-bars button:not(:disabled):hover i { background: var(--mint); }
.depth-bars button[aria-pressed=true] span { outline: 1px solid var(--mint); background: #184049; }
.depth-bars button:disabled { opacity: 1; }
.measures { background: #0c1624; padding: 13px var(--edge); border-top: 1px solid var(--line); font-size: 12px; }
.measures div { display: grid; gap: 2px; color: var(--dim); }
.measures code { color: #e0eaff; font-size: 15px; }
.lab-scene, .waiting { flex: 1; min-height: 365px; display: flex; }
.lab-scene { background: radial-gradient(#5d84b328 1px,transparent 1px) 0 0 / 18px 18px,#0c1626; }
.waiting { gap: 10px; align-items: center; justify-content: center; color: var(--mint); }
.lab .caption { margin-top: 12px; font-size: 12px; color: var(--dim); }
@media(max-width:1080px) {
  .layer-head { gap: 8px; }
  .layer-head .mx-row { gap: 5px; }
  .layer-head .mx-seg button { padding: 5px 9px; }
  .token-row button { padding: 5px 8px; }
}
@media(max-width:800px) {
  .launch > div:first-child { width: 100%; }
  .tokens { flex-wrap: wrap; gap: 8px; }
  .token-title { flex: 1; }
  .token-row { order: 3; flex-basis: 100%; }
  .token-title h3 { display: inline-block; margin-right: 8px; }
  .run-info { display: flex; gap: 12px; }
}
@media(max-width:590px) {
  .launch { gap: 8px; margin-top: 14px; }
  .entry { min-width: 150px; padding-right: 6px; }
  .entry input:not([type=range]) { font-size: 13px; padding: 11px 7px; }
  .entry button { font-size: 11px; }
  .launch > .mx-button { padding: 10px; font-size: 12px; }
  .depth-bars button { font-size: 9px; }
  .depth-bars button:nth-child(even):not(:last-child) code, .depth-bars button:nth-last-child(2) code { visibility: hidden; }
  .run-info { flex-direction: column; gap: 4px; align-items: end; }
  .layer-head h3 { font-size: 14px; }
  .lab-scene, .waiting { min-height: 245px; }
}
</style>
