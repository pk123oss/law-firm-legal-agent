<template>
  <div class="mx-side">
    <section class="mx-card viewport">
      <div class="mx-top scene-head">
        <div class="mx-seg">
          <button :aria-pressed="!detail" @click="switchView(false)"><el-icon><Box /></el-icon>模型全景</button>
          <button :aria-pressed="detail" @click="switchView(true)"><el-icon><Operation /></el-icon>单层拆解</button>
        </div>
        <div class="mx-row">
          <button class="mx-button lab" @click="$emit('lab')"><el-icon><Cpu /></el-icon>逐层实验</button>
          <button class="mx-button" @click="playing = !playing">
            <el-icon><VideoPause v-if="playing"/><VideoPlay v-else /></el-icon>{{ playing ? '暂停流动' : '播放数据流' }}
          </button>
        </div>
      </div>
      <NetworkScene :detail="detail" :layer="layer" :nodes="nodes" :active="active" :playing="playing" @select="select" />
      <div class="pipeline">
        <button v-for="(node,i) in nodes" :key="node.label" :aria-pressed="active === i"
                :style="{ '--node': node.color }" @click="select(i)">
          <span>0{{ i+1 }}</span>{{ node.label }}
        </button>
      </div>
    </section>
    <aside class="mx-card mx-pad inspect" :style="{ '--node': current.color }">
      <div class="mx-top">
        <span class="mx-row"><i class="mx-dot"></i>{{ detail ? '层内计算' : '节点详情' }}</span>
        <code>0{{ active+1 }} / 06</code>
      </div>
      <h2>{{ current.title }}</h2>
      <p>{{ current.text }}</p>
      <div v-if="detail || active === 2" class="mx-top layer">
        <button class="mx-icon" :disabled="layer <= 1" aria-label="上一层" @click="layer--"><el-icon><ArrowLeft /></el-icon></button>
        <label>第 <select v-model="layer" aria-label="选择解码层">
          <option v-for="n in p.layers" :key="n" :value="n">{{ n }}</option>
        </select> / {{ p.layers }} 层</label>
        <button class="mx-icon" :disabled="layer >= p.layers" aria-label="下一层" @click="layer++"><el-icon><ArrowRight /></el-icon></button>
      </div>
      <div class="shapes">
        <div class="mx-top"><span>输入</span><code>{{ current.input }}</code></div>
        <div class="mx-top"><span>输出</span><code>{{ current.output }}</code></div>
      </div>
      <div class="mx-list">
        <div v-for="[name,value] in current.facts" :key="name" class="mx-top">
          <span>{{ name }}</span><b>{{ value }}</b>
        </div>
      </div>
      <div class="norm-preview" v-if="detail || active === 2">
        <div class="mx-top">
          <span class="mx-muted">本层 RMSNorm 权重 · 绝对值均值</span>
          <button class="mx-link" @click="$emit('weights')">分布 ↗</button>
        </div>
        <div v-for="[key, label] in normLabels" :key="key" class="norm-row">
          <span>{{ label }}</span>
          <div class="bins">
            <i v-for="(value,i) in p.norms[key][layer-1]" :key="i"
               :style="{height: (value / normMax * 100) + '%'}"
               :title="'通道 '+128*i+'–'+(128*i+127)+' · '+value" />
          </div>
          <code>{{ normMean(key) }}</code>
        </div>
      </div>
      <div class="inspect-bottom">
        <button v-if="detail" class="mx-button" @click="$emit('weights')">查看本层权重 <el-icon><ArrowRight /></el-icon></button>
        <button v-else-if="active === 2" class="mx-button" @click="switchView(true)">拆解第 {{ layer }} 层 <el-icon><ArrowRight /></el-icon></button>
        <button v-else class="mx-button" @click="select((active+1)%nodes.length)">
          {{ active === 5 ? '回到输入' : '下一步 · ' + nodes[active+1].label }} <el-icon><ArrowRight /></el-icon>
        </button>
      </div>
    </aside>
  </div>

  <section class="mx-card mx-pad simulator">
    <div class="controls">
      <div class="mx-top">
        <h3>维度推演</h3>
        <div class="mx-seg">
          <button :aria-pressed="!decode" @click="decode = false">预填充</button>
          <button :aria-pressed="decode" @click="decode = true">逐词生成</button>
        </div>
      </div>
      <div class="slider">
        <span>序列长度</span>
        <input type="range" min="1" :max="numCtx" v-model.number="length" aria-label="序列长度"/>
        <input type="number" min="1" :max="numCtx" :value="length" aria-label="精确序列长度"
               @change="setLength" @keydown.enter="$event.target.blur()" />
        <span>Tokens</span>
      </div>
    </div>
    <div class="derived" v-for="[name,val] in derived" :key="name">
      <div class="mx-muted">{{ name }}</div>
      <strong>{{ val }}</strong>
    </div>
  </section>
  <div class="mx-top footnote mx-muted">
    <span>按单条序列推演，维度顺序为批次 × 位置 × 特征。{{ decode ? '本步只处理最后一个 Token，序列长度含缓存。' : '预填充展示完整逻辑形状，实际引擎可只计算末位置的 Logits。' }}</span>
    <button class="mx-link" @click="$emit('lab')">结构图为示意，查看逐层实算数据 →</button>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { ArrowLeft, ArrowRight, Box, Cpu, Operation, VideoPause, VideoPlay } from '@element-plus/icons-vue'
import NetworkScene from './NetworkScene.vue'
import p from './v4.json'

const props = defineProps({ numCtx: Number, requestLength: Number, startNode: Number, startDetail: Boolean })
defineEmits(['weights','lab'])
const layer = defineModel('layer', { type: Number })
const detail = ref(props.startDetail)
const playing = ref(!window.matchMedia('(prefers-reduced-motion: reduce)').matches)
const active = ref(props.startNode)
const length = ref(Math.min(props.requestLength || 128, props.numCtx))
const decode = ref(false)

function setLength(event) {
  length.value = Math.min(props.numCtx, Math.max(1, Math.trunc(Number(event.target.value)) || 1))
  event.target.value = length.value
}
function switchView(inner) {
  if (inner === detail.value) return
  detail.value = inner
  active.value = inner ? 1 : 2
}
function select(index, num) {
  if (num) layer.value = num
  active.value = index
}
const d = p.hidden / p.heads
const step = computed(() => decode.value ? 1 : length.value)
const batch = computed(() => '1 × ' + step.value)
const hidden = computed(() => batch.value + ' × ' + p.hidden)
const logits = computed(() => batch.value + ' × ' + p.vocab)
const derived = computed(() => [
  ['隐藏状态', hidden.value], ['输出分数 · Logits', logits.value],
  ['KV 缓存估算 · FP16', (length.value * p.layers * 2 * p.kvHeads * d * 2 / 2**20).toFixed(2) + ' MiB']
])
const colors = ['#51f5cf', '#29caff', '#5b8cff', '#b08bff', '#ffa347', '#ffd587']
function node(label, short, title, text, input, output, facts) {
  return { label, short, title, text, input, output, facts }
}
const nodes = computed(() => {
  const input = batch.value, state = hidden.value, out = logits.value
  const norm = (label, name) => node(label, 'RMSNorm', name,
    '按每个位置的均方根缩放特征，再乘以可学习的权重。序列长度和隐藏维度均保持不变。',
    state, state, [['缩放权重', p.hidden], ['数值稳定项 ε', '1e−6']])
  const add = (label, name) => node(label, 'Residual', name,
    '将子层的计算结果与进入该子层前的隐藏状态逐元素相加，保留原始信息。图中下方线路表示跳跃连接。',
    state + '（两路）', state, [['合并方式', 'x + F(x)'], ['新增参数', 0]])
  const items = detail.value ? [
    norm('注意力归一化', '注意力前归一化'),
    node('分组注意力', 'GQA + RoPE', '分组查询注意力',
      '上、中、下三组分别表示 Q、K、V。Q 和 K 加入旋转位置编码，每 7 个查询头共享一组 K、V，按因果掩码聚合信息。',
      state, state, [['Q 投影 · 每位置', p.heads + ' × ' + d], ['K / V 各自投影', p.kvHeads + ' × ' + d],
        ['每头注意力分数', step.value + ' × ' + length.value]]),
    add('残差相加', '注意力残差连接'),
    norm('前馈归一化', '前馈网络前归一化'),
    node('门控前馈', 'SwiGLU', '门控前馈网络',
      '两路投影分别提取特征和计算门值，SiLU 激活后逐元素相乘，再通过下投影恢复隐藏维度。',
      state, state, [['门控 / 上投影', p.hidden + ' × ' + p.ffn], ['中间表示', input + ' × ' + p.ffn],
        ['下投影', p.ffn + ' × ' + p.hidden]]),
    add('残差输出', '前馈残差连接')
  ] : [
    node('输入序列', 'Token IDs', '输入与分词',
      '聊天模板组织系统提示、上下文与用户文本。分词器把文本编码为词表索引。一个汉字不一定对应一个 Token。',
      decode.value ? '新 Token' : '提示文本', input,
      [['批次大小', 1], ['请求上下文上限', props.numCtx], ['模型上下文上限', p.context]]),
    node('词嵌入', 'Embedding', '词嵌入查表',
      '按每个 Token 的索引查出向量，得到模型的初始隐藏状态。咨询检索使用的 384 维向量仅用于查找资料。',
      input, state, [['词表大小', p.vocab], ['向量宽度', p.hidden], ['嵌入参数量', (p.vocab*p.hidden).toLocaleString('en-US')]]),
    node('解码器', 'Decoder × ' + p.layers, 'Transformer 解码层',
      '每层先用分组查询注意力汇集上下文，再由门控前馈网络变换特征。两次残差连接保持输入与输出形状一致。',
      state, state, [['查询头 / KV 头', p.heads + ' / ' + p.kvHeads], ['单头维度', d], ['前馈中间维度', p.ffn]]),
    norm('归一化', '最终归一化'),
    node('词表投影', 'LM Head', '输出投影 · Logits',
      '将每个位置的隐藏状态投影到词表，为每个候选 Token 生成一个未归一化分数。生成下一词时使用最后一个位置。',
      state, out, [['投影矩阵', p.hidden + ' × ' + p.vocab], ['单步候选分数', p.vocab]]),
    node('采样', 'Next token', '采样与回送',
      '采样器根据最后位置的分数和生成参数选出一个 Token，追加到序列后继续解码，直到满足停止条件。',
      '1 × ' + p.vocab, '1 × 1', [['单步输出', '1 Token'], ['下步新增位置', 1]])
  ]
  return items.map((item, i) => ({...item, color: colors[i]}))
})
const current = computed(() => nodes.value[active.value])
const normLabels = [['attn', '注意力前'], ['ffn', '前馈前']]
const normMax = Math.max(...p.norms.attn.flat(), ...p.norms.ffn.flat())
function normMean(key) {
  const row = p.norms[key][layer.value-1]
  return (row.reduce((a,b) => a+b, 0) / row.length).toFixed(4)
}
</script>

<style scoped>
.viewport {
  display: flex;
  flex-direction: column;
  position: relative;
  overflow: hidden;
  background-color: #0c1626;
  background-image: radial-gradient(#5d84b328 .8px, transparent .9px);
  background-size: 18px 18px;
  min-height: clamp(480px, 60vh, 710px);
}
.scene-head { padding: 17px 18px 0; }
.scene-head .mx-button { background: #132135; }
.scene-head .lab { background: #143333; color: var(--mint); border-color: #235553; }
.pipeline { display: flex; border-top: 1px solid var(--line); background: #0f1b2c; padding: 0 10px; }
.pipeline button {
  flex: 1; min-height: 60px; position: relative; color: #b3c1d7; font-size: 13px;
}
.pipeline button + button::before { content: '›'; color: #455873; position: absolute; left: -2px; font-size: 18px; }
.pipeline span { font: 12px var(--mono); color: var(--node); }
.pipeline button[aria-pressed=true] { color: white; background: linear-gradient(0deg, #70a6ff1f, transparent); }
.pipeline button[aria-pressed=true]::after { content: ''; position: absolute; inset: auto 10% 0; background: var(--node); height: 3px; }
.inspect { display: flex; flex-direction: column; }
.inspect > .mx-top:first-child { color: var(--dim); font-size: 13px; }
.inspect .mx-dot { color: var(--node); }
.inspect h2 { font-size: 20px; margin: 16px 0 8px; }
.layer { margin-top: 15px; color: #bed0e7; font-size: 13px; }
.layer select { padding: 5px 7px; margin: 0 3px; cursor: pointer; }
.shapes { background: #0a1321; padding: 13px 14px; font-size: 13px; color: var(--dim); border-radius: 8px; margin: 17px 0; }
.shapes .mx-top + .mx-top { margin-top: 12px; }
.shapes code { color: #ddeaff; font-size: 15px; }
.shapes .mx-top:last-child code { color: var(--node); }
.norm-preview { font-size: 12px; margin-top: 20px; padding-top: 14px; border-top: 1px solid var(--line); }
.norm-row { display: grid; grid-template-columns: 53px 1fr 48px; gap: 8px; align-items: end; margin-top: 12px; color: var(--dim); }
.norm-row code { text-align: right; color: #d5e6fc; }
.bins { height: 30px; display: flex; align-items: end; gap: 2px; background: linear-gradient(transparent,#5897fc0a); }
.bins i { flex: 1; background: var(--blue); border-radius: 1px; }
.norm-row:last-child .bins i { background: var(--mint); }
.inspect-bottom { margin-top: auto; padding-top: 19px; }
.inspect .mx-button { width: 100%; padding: 10px; color: var(--mint); border-color: #285156; background: #123036; }
.inspect .mx-button:hover { background: #174246; }
.simulator { margin-top: 16px; display: grid; grid-template-columns: minmax(300px,1.65fr) repeat(3,1fr); align-items: center; gap: 20px; }
.slider { display: flex; gap: 10px; align-items: center; font-size: 12px; color: var(--dim); margin-top: 12px; }
.slider input[type=range] { flex: 1; min-width: 50px; }
.slider input[type=number] { width: 65px; padding: 4px; color: white; text-align: center; }
.derived { padding-left: clamp(12px,2vw,40px); border-left: 1px solid var(--line); }
.derived strong { display: block; margin-top: 9px; color: #e2eeff; font: 600 clamp(14px,1.18vw,19px) var(--mono); }
.derived:nth-child(3) strong { color: var(--mint); }
.footnote { margin: 14px 2px 0; }
@media(max-width:1190px) {
  .pipeline button { flex-direction: column; gap: 3px; }
  .simulator { gap: 12px; }
  .pipeline button { font-size: 12px; }
}
@media(min-width:901px) and (max-height:960px) {
  .norm-preview { display: none; }
}
@media(min-width:901px) and (max-height:820px) {
  .viewport { min-height: 414px; }
  .scene-head { padding-top: 11px; }
  .pipeline button { min-height: 48px; }
  .inspect { padding: 15px 18px; }
  .inspect h2 { margin: 9px 0 4px; }
  .inspect p { line-height: 1.65; }
  .inspect .layer { margin-top: 10px; }
  .inspect .shapes { margin: 12px 0; padding: 11px 12px; }
  .shapes .mx-top + .mx-top { margin-top: 7px; }
  .inspect .mx-list { gap: 8px; }
  .inspect-bottom { padding-top: 13px; }
  .simulator { margin-top: 12px; padding: 12px 17px; }
}
@media(max-width:1000px) {
  .simulator { grid-template-columns: repeat(3,1fr); gap: 18px 6px; }
  .controls { grid-column: span 3; }
}
@media(max-width:900px) {
  .viewport { min-height: 0; }
  .scene { min-height: 260px; padding-bottom: 34px; }
}
@media(max-width:590px) {
  .scene-head .lab { display: none; }
  .scene-head { padding: 10px 8px 0; gap: 4px; }
  .scene-head .mx-button { font-size: 12px; padding: 6px 8px; }
  .scene-head .mx-seg .el-icon { display: none; }
  .pipeline { display: grid; grid-template-columns: repeat(3, 1fr); }
  .pipeline button { flex-direction: row; gap: 6px; min-height: 41px; }
  .derived { padding-left: 5px; }
  .derived strong { font-size: 12px; }
  .simulator { grid-template-columns: 1fr 1fr; }
  .controls { grid-column: span 2; }
  .derived:last-child { grid-column: span 2; }
}
</style>
