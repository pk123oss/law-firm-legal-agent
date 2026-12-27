<template>
  <div class="mx-title">
    <h2>模型评测对比</h2>
    <p>项目离线实验 · 101 条验证数据，25 条生成样本。推理速度和峰值显存来自评测服务器，与本机运行指标分开统计。</p>
  </div>
  <div v-if="data?.length" class="mx-side">
    <section class="mx-card mx-pad">
      <div class="mx-row">
        <button v-for="(m,k) in metrics" :key="k" class="mx-button" :aria-pressed="metric === k"
                @click="metric = k">{{ m.name }} {{ m.low ? '↓' : '↑' }}</button>
      </div>
      <div class="chart">
        <button v-for="row in ranked" :key="row.model" class="bar" :aria-pressed="selection === row.model"
                @click="selection = row.model">
          <span>{{ row.model }}</span>
          <span class="track"><i :style="{ width: 100 * row[metric]/maximum + '%' }"></i></span>
          <code>{{ format(row,metric) }}</code>
        </button>
      </div>
      <p>{{ metrics[metric].hint }} 点击条形可查看该模型的全部指标。</p>
    </section>
    <aside class="mx-card mx-pad">
      <div class="mx-muted">选中模型</div>
      <h2>{{ selected.model }}</h2>
      <div class="mx-separator"></div>
      <div class="mx-list">
        <div v-for="(m,k) in metrics" :key="k" class="mx-top">{{ m.name }}<b>{{ format(selected,k) }}</b></div>
      </div>
      <div class="mx-separator"></div>
      <p>数据来源</p><code>result/eval_8models_report.json</code>
    </aside>
  </div>
  <div v-else class="mx-card mx-pad">{{ checking ? '正在读取评测记录…' : '没有可用的评测报告，请检查后端连接和评测文件。' }}</div>
</template>

<script setup>
import { computed, ref } from 'vue'
const props = defineProps({ data: Array, checking: Boolean })
const metrics = {
  citation_recall: { name: '法条引用召回率', unit: '%', hint: '衡量参考答案中的法条被模型引用的比例。' },
  rouge_l_f1: { name: 'ROUGE-L F1', unit: '%', hint: '通过最长公共子序列衡量生成文本和参考答案的重合程度。' },
  val_loss: { name: '验证损失', digits: 4, low: true, hint: '验证集上的平均损失，越低越好。' },
  ppl: { name: '困惑度', digits: 2, low: true, hint: '衡量模型对验证集文本的预测难度，越低越好。' },
  tokens_per_sec: { name: '推理速度', unit: ' tok/s', hint: '评测时每秒生成的 Token 数。' },
  peak_vram_gb: { name: '峰值显存', unit: ' GB', digits: 2, low: true, hint: '服务器评测期间记录的显存峰值。' }
}
const metric = ref('citation_recall')
const selection = ref('7B-LoRA-v4')
const selected = computed(() => props.data.find(m => m.model === selection.value) || props.data[0])
const ranked = computed(() => [...props.data].sort((a,b) =>
  (a[metric.value]-b[metric.value]) * (metrics[metric.value].low ? 1 : -1)))
const maximum = computed(() => Math.max(...props.data.map(row => row[metric.value])) || 1)
function format(row,key) {
  const m = metrics[key]
  return row[key].toFixed(m.digits ?? 1) + (m.unit || '')
}
</script>

<style scoped>
.mx-button[aria-pressed=true] { color: var(--mint); background: #163638; border-color: #327066; }
.chart { margin: 24px 0; }
.chart .bar {
  display: grid; grid-template-columns: 160px 1fr 94px; text-align: left; gap: 18px; padding: 16px 8px;
  width: 100%; color: #bcd0e9; font-size: 14px; border-bottom: 1px solid var(--line);
}
.bar[aria-pressed=true] { color: var(--mint); }
.bar:hover { background: #182940; }
.bar code { text-align: right; color: inherit; }
.track { height: 12px; border-radius: 3px; background: #1a2a40; }
.track i { display: block; background: linear-gradient(90deg,#386cbe,#74a6ff); height: 100%; border-radius: 3px; transition: width .3s; }
.bar[aria-pressed=true] i { background: linear-gradient(90deg,#1c998b,var(--mint)); }
.mx-list { gap: 24px; }
aside h2 { margin-top: 12px; }
aside code { font-size: 12px; color: var(--dim); }
@media(max-width:650px) {
  .chart .bar { grid-template-columns: 1fr auto; gap: 8px; }
  .track { grid-area: 2/1/3/3; }
}
</style>
