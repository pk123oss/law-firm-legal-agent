<template>
  <div class="layer-flow">
    <NetworkScene :nodes="nodes" detail :active="index" :playing="playing" :layer="frame.index" @select="index = $event" />
    <section class="readout" :style="{ '--accent': stage.color }">
      <div class="mx-top">
        <div class="mx-row">
          <button aria-label="上一个层内节点" @click="index = (index + 5) % 6"><el-icon><ArrowLeft /></el-icon></button>
          <strong>{{ index+1 }} / 6　{{ stage.label }}</strong>
          <button aria-label="下一个层内节点" @click="index = (index + 1) % 6"><el-icon><ArrowRight /></el-icon></button>
        </div>
        <div v-if="index === 1" class="mx-row">
          <select aria-label="层内查询头" :value="query" @change="head = Number($event.target.value)">
            <option v-for="h in p.heads" :key="h" :value="h">Q {{ h }} → KV {{ kvFor(h) }}</option>
          </select>
          <button class="mx-link" @click="$emit('matrix',query)">查看此头的注意力 →</button>
        </div>
        <code v-else>{{ stage.shape }}</code>
      </div>
      <div class="values">
        <div v-for="[key,val] in stage.values" :key="key">
          <span>{{ key }}</span><code>{{ val.toFixed(4) }}</code>
        </div>
      </div>
      <p>{{ stage.text }}</p>
    </section>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { ArrowLeft, ArrowRight } from '@element-plus/icons-vue'
import NetworkScene from './NetworkScene.vue'
import p from './v4.json'

const props = defineProps({ frame: Object, position: Number, input: Number, playing: Boolean })
const head = defineModel('head', { type: Number })
defineEmits(['matrix'])
const index = defineModel('node', { type: Number })
const width = p.hidden / p.heads
const kvFor = h => Math.ceil(h * p.kvHeads / p.heads)
const query = computed(() => head.value || 1)
const nodes = computed(() => {
  const f = props.frame, i = props.position
  const q = query.value, kv = kvFor(q)
  const shape = '1 × '+f.rms.length+' × '+p.hidden
  const norm = (label,color,before,after) => ({
    label, color, shape, value: after,
    values: [['输入 RMS',before],['缩放后 RMS',after]],
    text: '由该位置的均方根归一化，再逐通道乘以本层的缩放权重。输出维度保持不变。'
  })
  const add = (label,color,left,right,total) => ({
    label, color, shape, value: total,
    values: [['残差支路',left],['计算支路',right],['相加后',total]],
    text: '两个向量逐通道相加，再测量合并后向量的 RMS。两条支路的方向也会影响结果。'
  })
  return [
    norm('注意力归一化','#51f5cf',props.input,f.attnNorm[i]),
    {
      label: '分组注意力', color: '#29caff', value: f.attn[i],
      values: [['Q '+q,f.q[i][q-1]],['K '+kv,f.k[i][kv-1]],['V '+kv,f.v[i][kv-1]],['多头输出',f.attn[i]]],
      text: '当前位置的投影 RMS，取自旋转位置编码前。Q 有 '+p.heads+' 个头，K 和 V 各有 '+p.kvHeads+' 个头，每头 '+width+' 维。'
    },
    add('残差相加','#5b8cff',props.input,f.attn[i],f.residual[i]),
    norm('前馈归一化','#b08bff',f.residual[i],f.ffnNorm[i]),
    {
      label: '门控前馈', color: '#ffa347', value: f.ffn[i],
      shape: p.hidden+' → '+p.ffn+' → '+p.hidden,
      values: [['门投影',f.gate[i]],['上投影',f.up[i]],['门控乘积',f.gated[i]],['下投影',f.ffn[i]]],
      text: '门投影经过 SiLU 激活后与上投影逐元素相乘，得到 '+p.ffn+' 维中间表示。下投影将它映射回 '+p.hidden+' 维。'
    },
    add('残差输出','#ffd587',f.residual[i],f.ffn[i],f.rms[i])
  ].map(node => ({ ...node, short: 'RMS '+node.value.toFixed(3) }))
})
const stage = computed(() => nodes.value[index.value])
</script>

<style scoped>
.layer-flow {
  flex: 1; display: flex; flex-direction: column; min-width: 0;
  background: radial-gradient(#5d84b328 1px,transparent 1px) 0 0 / 18px 18px,#0c1626;
}
.layer-flow :deep(.scene) { min-height: clamp(235px,22vw,410px); }
.readout { padding: 13px var(--edge); border-top: 1px solid var(--line); background: #122033; font-size: 13px; }
.readout strong { color: var(--accent); min-width: 115px; text-align: center; }
.readout button:not(.mx-link) { width: 26px; height: 26px; border: 1px solid #32485f; border-radius: 6px; }
.readout select { padding: 4px 8px; cursor: pointer; font: 12px var(--mono); }
.readout p { font-size: 12px; color: var(--dim); }
.values { display: flex; flex-wrap: wrap; gap: 8px 20px; margin: 10px 0 6px; }
.values div { display: flex; align-items: center; gap: 9px; font-size: 12px; color: #adc3e0; }
.values code { color: #ecf5ff; font: 15px var(--mono); }
.values div:last-child code { color: var(--accent); }
@media(max-width:600px) {
  .layer-flow :deep(.scene) { min-height: 230px; }
  .values { display: grid; grid-template-columns: 1fr 1fr; }
  .values code { font-size: 13px; }
}
</style>
