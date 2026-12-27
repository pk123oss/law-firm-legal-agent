<template>
  <section class="timeline">
    <div class="mx-top">
      <h3>流式输出</h3>
      <div class="mx-row">
        <span v-if="live" class="mx-row receiving"><i class="mx-dot"></i>接收中</span>
        <template v-else-if="span">
          <button class="mx-link" @click="toggle">
            <el-icon><VideoPause v-if="playing"/><VideoPlay v-else /></el-icon>{{ playing ? '暂停' : '回放输出' }}
          </button>
          <button v-if="cursor !== null" @click="seek(null)">回到末尾</button>
        </template>
      </div>
    </div>
    <div class="chart">
      <svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">
        <path :d="curve+' V100 H0 Z'" fill="#4386e02a"/>
        <path :d="curve" fill="none" stroke="#76b5ff" stroke-width="1.6" vector-effect="non-scaling-stroke"/>
      </svg>
      <div class="marker" :style="{left: x+'%'}">
        <i :style="{bottom: y+'%'}"></i>
      </div>
      <input v-if="!live && span" aria-label="回看流式输出" type="range" min="0" :max="span" :value="time"
             :aria-valuetext="(first + time)+' 毫秒，累计 '+point.chars+' 字符'"
             @input="seek(Number($event.target.value))" />
    </div>
    <div class="mx-top axis mx-muted">
      <span>首段 {{ first }} ms</span>
      <span>浏览器接收时间</span>
      <span>{{ last.ms }} ms</span>
    </div>
    <div class="mx-top count">
      <span>{{ first+time }} ms　·　第 {{ index+1 }} / {{ arrivals.length }} 段</span>
      <b>累计 {{ point.chars }} 字符</b>
    </div>
    <div v-if="trace.kind === 'demo'" class="preview" ref="preview">{{ trace.preview.slice(0,point.end) }}</div>
    <div class="mx-muted">横轴从首段到末段，纵轴为累计字符数。{{ live ? '完成后可回放。' : span ? '拖动曲线查看任意时刻。' : '片段在同一毫秒内到达。' }}</div>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { VideoPause, VideoPlay } from '@element-plus/icons-vue'

const props = defineProps({ trace: Object })
const live = computed(() => props.trace.state === 'running')
const arrivals = computed(() => props.trace.arrivals)
const first = computed(() => arrivals.value[0].ms)
const last = computed(() => arrivals.value.at(-1))
const span = computed(() => last.value.ms - first.value)
const cursor = ref(null)
const playing = ref(false)
const time = computed(() => cursor.value ?? span.value)
const index = computed(() => {
  if (cursor.value === null) return arrivals.value.length-1
  // SSE events in a buffered packet can share a timestamp.
  return arrivals.value.findLastIndex(p => p.ms <= first.value + time.value)
})
const point = computed(() => arrivals.value[index.value])
const x = computed(() => span.value ? time.value / span.value * 100 : 100)
const y = computed(() => point.value.chars / last.value.chars * 100)
const curve = computed(() => {
  // Bound the SVG path size to the plot width. Keep the exact events for the cursor.
  const bins = new Map()
  for (const p of arrivals.value) {
    const px = span.value ? Math.round((p.ms-first.value)*1000/span.value) : 1000
    bins.set(px, (100-p.chars*100/last.value.chars).toFixed(2))
  }
  let path = 'M0 100'
  for (const [px,py] of bins) path += ' H'+px+' V'+py
  return path
})
let timer
function seek(ms) {
  clearInterval(timer)
  playing.value = false
  cursor.value = ms
}
function toggle() {
  if (playing.value) return seek(cursor.value)
  cursor.value = time.value >= span.value ? 0 : time.value
  const origin = performance.now() - cursor.value
  playing.value = true
  timer = setInterval(() => {
    const elapsed = Math.round(performance.now() - origin)
    if (elapsed >= span.value) seek(null)
    else cursor.value = elapsed
  }, 32)
}
const preview = ref()
watch(index, () => {
  if (preview.value && (live.value || cursor.value !== null)) preview.value.scrollTop = preview.value.scrollHeight
}, { flush: 'post' })
onBeforeUnmount(() => clearInterval(timer))
</script>

<style scoped>
.timeline { padding-bottom: 20px; margin-bottom: 22px; border-bottom: 1px solid var(--line); }
.timeline button, .receiving { font-size: 13px; }
.receiving { color: var(--mint); }
.chart {
  position: relative; margin: 17px 6px 9px; height: 78px;
  background: linear-gradient(#27405a70 1px,transparent 1px) 0 0 / 100% 25%,
              linear-gradient(90deg,#27405a70 1px,transparent 1px) 0 0 / 10% 100%;
}
.chart svg { display: block; width: 100%; height: 100%; overflow: visible; }
.chart input[type=range] { position: absolute; inset: 0 -8px; width: calc(100% + 16px); height: 100%; opacity: 0; cursor: ew-resize; }
.chart:focus-within { outline: 1px solid var(--mint); outline-offset: 6px; }
.marker { position: absolute; top: 0; height: 100%; width: 1px; background: #64dac4; }
.marker i { position: absolute; width: 9px; height: 9px; background: var(--mint); box-shadow: 0 0 9px #68fff798; transform: translate(-50%,50%); border-radius: 50%; }
.axis { gap: 4px; font-size: 11px; }
.count { margin: 14px 0 8px; font-size: 13px; gap: 6px; }
.count b { color: var(--mint); font-weight: 500; }
.preview {
  margin-bottom: 10px; padding: 12px 15px; font-size: 14px; white-space: pre-wrap;
  overflow-wrap: anywhere; line-height: 1.8; background: #091321; border-radius: 8px;
  max-height: 180px; overflow-y: auto;
}
</style>
