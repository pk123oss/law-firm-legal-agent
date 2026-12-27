<template>
  <div class="mx-side">
    <section class="mx-card mx-pad">
      <div class="mx-top">
        <h3>RMSNorm 缩放权重</h3>
        <div class="mx-seg">
          <button :aria-pressed="module === 'attn'" @click="module = 'attn'">注意力前</button>
          <button :aria-pressed="module === 'ffn'" @click="module = 'ffn'">前馈网络前</button>
        </div>
      </div>
      <p>每行对应一个解码层，每格是连续 128 个通道的权重绝对值均值。点击色块查看数值。</p>
      <div class="heat">
        <div v-for="(row,i) in rows" :key="i" class="heat-row" :class="{ selected: layer === i+1 }">
          <span>{{ String(i+1).padStart(2, '0') }}</span>
          <button v-for="(cell,j) in row" :key="j" :style="{background: color(cell)}"
                  :class="{ chosen: layer === i+1 && column === j }"
                  :title="'第 '+(i+1)+' 层 · 通道 '+(j*128)+'–'+(j*128+127)+' · '+cell"
                  :aria-label="'第 '+(i+1)+' 层第 '+(j+1)+' 组'"
                  :tabindex="layer === i+1 && column === j ? 0 : -1"
                  @click="layer = i+1; column = j" @keydown="move" />
        </div>
        <div class="axis"><span>0</span><span>隐藏通道索引</span><span>{{ p.hidden-1 }}</span></div>
      </div>
      <div class="mx-top legend">
        <span>解码层 01 – {{ p.layers }}</span>
        <div class="mx-row">{{ low.toFixed(3) }}<div class="gradient"></div>{{ high.toFixed(3) }}</div>
      </div>
    </section>
    <aside class="mx-card mx-pad">
      <div class="mx-top"><h3>第 {{ layer }} 层</h3><button class="mx-link" @click="$emit('structure')">返回结构图 ↗</button></div>
      <code class="tensor">blk.{{ layer-1 }}.{{ module }}_norm.weight</code>
      <div class="value">{{ selected[column].toFixed(6) }}</div>
      <span class="mx-muted">通道 {{ column*128 }} – {{ column*128 + 127 }} · 权重绝对值均值</span>
      <div class="bars">
        <button v-for="(n,i) in selected" :key="i" :title="n.toFixed(6)" :aria-label="'第 '+(i+1)+' 组'"
                :style="{height: n / Math.max(...selected)*100 + '%', background: i === column ? 'var(--mint)' : '#437ec6'}"
                @click="column = i"></button>
      </div>
      <div class="mx-top mx-muted">本层 28 组 <span>峰值 {{ Math.max(...selected).toFixed(4) }}</span></div>
      <div class="mx-separator"></div>
      <h3>GGUF 张量构成</h3>
      <div class="types"><i v-for="(count, key) in p.types" :key="key" :style="{flex: count,background: types[key]}"></i></div>
      <div class="mx-list">
        <div class="mx-top" v-for="(count,key) in p.types" :key="key">
          <span class="mx-row"><i class="mx-dot" :style="{color:types[key]}"></i>{{ key }}</span><b>{{ count }} 个</b>
        </div>
        <div class="mx-top">总张量 <b>{{ Object.values(p.types).reduce((a,b)=>a+b) }} 个</b></div>
        <div class="mx-top">模型文件 <b>{{ (p.bytes/2**30).toFixed(2) }} GiB</b></div>
      </div>
    </aside>
  </div>
  <p class="source">来源 · {{ p.file }} 的 F32 归一化权重快照。色阶按所选模块的全部层线性映射，与当前问题无关。</p>
</template>

<script setup>
import { computed, ref, nextTick } from 'vue'
import p from './v4.json'
defineEmits(['structure'])
const layer = defineModel('layer', { type: Number })
const column = ref(0)
const module = ref('attn')
const rows = computed(() => p.norms[module.value])
const selected = computed(() => rows.value[layer.value-1])
const low = computed(() => Math.min(...rows.value.flat()))
const high = computed(() => Math.max(...rows.value.flat()))
const types = { Q4_K: '#647dfa', Q6_K: '#cc99ff', F32: '#53d8c8' }
function color(value) {
  const t = (value - low.value) / (high.value - low.value || 1)
  const colors = [[30,51,93],[58,127,208],[79,230,206],[255,225,122]]
  const i = Math.min(2, Math.floor(t*3))
  return 'rgb('+colors[i].map((a,k) => Math.round(a+(colors[i+1][k]-a)*(t*3-i))).join(',')+')'
}
async function move(e) {
  const direction = { ArrowLeft: [-1,0], ArrowRight: [1,0], ArrowUp: [0,-1], ArrowDown: [0,1] }[e.key]
  if (!direction) return
  e.preventDefault()
  const heat = e.target.closest('.heat')
  column.value = Math.max(0, Math.min(selected.value.length-1, column.value + direction[0]))
  layer.value = Math.max(1, Math.min(p.layers, layer.value + direction[1]))
  await nextTick()
  heat.querySelector('.chosen').focus()
}
</script>

<style scoped>
p { margin: 10px 0; }
.heat { margin: 18px 0 12px; }
.heat-row { display: grid; grid-template-columns: 29px repeat(28,1fr); gap: 3px; margin-bottom: 3px; }
.heat-row span, .axis, .legend { font: 12px var(--mono); color: var(--dim); }
.heat-row button { border-radius: 2px; min-height: clamp(11px,1.65vh,20px); }
.heat-row button:hover, .heat-row button.chosen { outline: 2px solid white; z-index: 1; }
.selected span { color: var(--mint); }
.axis { display: flex; justify-content: space-between; margin: 10px 0 0 32px; }
.legend { border-top: 1px solid var(--line); padding-top: 13px; }
.gradient { background: linear-gradient(to right,#1e335d,#3a7fd0,#4fe6ce,#ffe17a); width: 118px; height: 9px; }
.tensor { display: block; margin-top: 12px; color: var(--dim); }
.value { font: 32px var(--mono); margin: 16px 0 2px; color: var(--mint); }
.bars { display: flex; height: 95px; align-items: end; gap: 3px; margin: 22px 0 6px; }
.bars button { flex: 1; border-radius: 2px 2px 0 0; }
.types { display: flex; gap: 3px; height: 8px; margin: 16px 0; border-radius: 3px; overflow: hidden; }
.mx .source { color: var(--dim); font-size: 12px; margin-top: 16px; }
@media(max-width:600px) {
  .heat-row { gap: 1px; margin-bottom: 1px; }
  .heat-row button { border-radius: 1px; }
}
</style>
