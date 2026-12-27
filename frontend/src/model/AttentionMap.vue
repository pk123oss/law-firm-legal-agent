<template>
  <div class="attention">
    <div class="map">
      <div class="mx-top">
        <h3>因果注意力</h3>
        <select v-model="head" aria-label="注意力头">
          <option :value="0">{{ model.heads }} 头平均</option>
          <option v-for="i in model.heads" :key="i" :value="i">查询头 {{ i }} · KV {{ Math.ceil(i / (model.heads/model.kvHeads)) }}</option>
        </select>
      </div>
      <div :class="['matrix',{ dense: count > 12 }]" :style="{ '--n': count }">
        <span>Q＼K</span>
        <span v-for="(token,j) in tokens" :key="j" :class="{ lit: col === j }" :title="displayToken(token)">
          {{ label(j) }}
        </span>
        <template v-for="(row,i) in rows" :key="i">
          <button class="tick" :class="{ lit: position === i }" :title="displayToken(tokens[i])" @click="position = i">{{ label(i) }}</button>
          <template v-for="(_,j) in tokens" :key="j">
            <i v-if="j > i" class="masked" title="未来位置已屏蔽"></i>
            <button v-else class="cell" :class="{ selected: i === position && j === col, line: i === position }"
                    :style="{ background: ramp(row[j]) }" :tabindex="i === position && j === col ? 0 : -1"
                    :aria-label="cellLabel(i,j)" :title="cellLabel(i,j)"
                    @keydown="move" @click="select(i,j)">
              <span v-if="count <= 5" :class="{ ink: row[j] > .34 }">{{ (row[j]*100).toFixed(1) }}%</span>
            </button>
          </template>
        </template>
      </div>
      <div class="mx-top legend">
        <span class="mx-row">0% <i></i>100%</span>
        <span class="mx-row"><i class="masked"></i>未来位置</span>
      </div>
    </div>
    <div class="inspect">
      <div class="mx-muted">{{ head ? '查询头 '+head : '全部查询头平均' }} · 位置 {{ position+1 }} 的注意力</div>
      <div class="pair">
        <div>{{ displayToken(tokens[position]) }}</div>
        <span>→</span>
        <div>{{ displayToken(tokens[col]) }}</div>
        <strong>{{ percent(rows[position][col]) }}</strong>
      </div>
      <div class="keys">
        <button v-for="item in top" :key="item.j" :aria-pressed="item.j === col" @click="select(position,item.j)">
          <code>{{ item.j+1 }}</code>
          <span>{{ displayToken(tokens[item.j]) }}</span>
          <i><b :style="{width: item.p*100+'%'}"></b></i>
          <code>{{ percent(item.p) }}</code>
        </button>
      </div>
      <div class="mx-separator"></div>
      <div class="mx-top mx-muted">
        <span>层输出 · 通道分组 RMS</span>
        <span>28 × 128</span>
      </div>
      <div class="channels">
        <i v-for="(value,i) in channels" :key="i" :style="{height: Math.max(2,value/maxChannel*100)+'%'}"
           :title="'通道 '+(i*128)+'–'+(i*128+127)+' · RMS '+value"></i>
      </div>
      <p>沿行读取所选 Token 对各位置的权重。点击色块检查位置对，或切换查询头比较。</p>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, ref } from 'vue'
import { attentionRow, displayToken, percent } from './experiment'
import model from './v4.json'

const props = defineProps({ frame: Object, tokens: Array })
const position = defineModel('position', { type: Number })
const head = defineModel('head', { type: Number })
const count = computed(() => props.tokens.length)
const rows = computed(() => props.tokens.map((_, i) => attentionRow(props.frame, i, head.value)))
const chosen = ref(null)
const top = computed(() => rows.value[position.value].map((p,j) => ({j,p})).sort((a,b) => b.p-a.p).slice(0,5))
const col = computed(() => chosen.value?.row === position.value ? chosen.value.column : top.value[0].j)
const channels = computed(() => props.frame.channels[position.value])
const maxChannel = computed(() => Math.max(...channels.value,1e-8))
function label(i) {
  const text = displayToken(props.tokens[i])
  if (count.value > 12) return (i === 0 || (i+1)%4 === 0 || i === count.value-1) ? i+1 : ''
  return text.length > 3 ? i+1 : text
}
function cellLabel(i,j) {
  return '位置 '+(i+1)+' '+displayToken(props.tokens[i])+' → 位置 '+(j+1)+' '+displayToken(props.tokens[j])+' · '+percent(rows.value[i][j])
}
function select(i,j) {
  position.value = i
  chosen.value = { row: i, column: j }
}
async function move(e) {
  const step = { ArrowLeft: [-1,0], ArrowRight: [1,0], ArrowUp: [0,-1], ArrowDown: [0,1] }[e.key]
  if (!step) return
  e.preventDefault()
  const matrix = e.target.closest('.matrix')
  const i = Math.max(0, Math.min(count.value-1, position.value + step[1]))
  select(i, Math.max(0, Math.min(i, col.value + step[0])))
  await nextTick()
  matrix.querySelector('.selected')?.focus()
}
// A square-root scale gives small nonzero scores more visual resolution.
function ramp(prob) {
  const x = Math.sqrt(Math.min(1,prob)) * 3
  const stops = [[27,44,76],[49,97,178],[36,174,190],[134,249,206]]
  const i = Math.min(2, Math.floor(x))
  return 'rgb('+stops[i].map((a,k) => Math.round(a+(stops[i+1][k]-a)*(x-i))).join(',')+')'
}
</script>

<style scoped>
.attention { flex: 1; display: grid; grid-template-columns: 1.3fr 1fr; gap: var(--edge); padding: var(--edge); min-width: 0; }
.map, .inspect { min-width: 0; display: flex; flex-direction: column; }
.map .mx-top { gap: 5px; }
.map select { cursor: pointer; padding: 5px 7px; font-size: 12px; }
.map h3 { font-size: 14px; }
.matrix {
  flex: 1; display: grid; grid-template-columns: 36px repeat(var(--n), minmax(0,1fr));
  grid-template-rows: 21px repeat(var(--n),minmax(0,1fr)); gap: 4px; margin: 13px 0;
  min-height: clamp(225px, 28vh, 360px); font-size: 12px; color: var(--dim);
}
.matrix > span, .tick { align-self: center; text-align: center; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.matrix .lit { color: var(--mint); font-weight: bold; }
.matrix.dense { gap: 1px; font: 10px var(--mono); grid-template-columns: 24px repeat(var(--n), minmax(0,1fr)); }
.matrix .cell, .masked { border-radius: 4px; }
.matrix.dense :is(.cell,.masked) { border-radius: 1px; }
.cell.line { box-shadow: 0 0 0 1px #85d4ff5c; }
.matrix .cell:hover, .matrix .cell.selected { outline: 2px solid #f4fffd; z-index: 1; }
.cell span { color: #f2f8ff; font-size: clamp(9px,1vw,14px); }
.cell .ink { color: #031829; }
.masked { background: repeating-linear-gradient(135deg, #23334a66 0, #23334a66 1px, #132034 1px, #132034 6px); }
.legend { font: 11px var(--mono); color: var(--dim); }
.legend .mx-row { gap: 6px; }
.legend i { width: 90px; height: 8px; background: linear-gradient(90deg,#1b2c4c,#3161b2 11%,#24aebe 44%,#86f9ce); border-radius: 3px; }
.legend i.masked { width: 12px; height: 12px; background: repeating-linear-gradient(135deg, #334864 0, #334864 1px, #132034 1px, #132034 5px); }
.inspect { border-left: 1px solid var(--line); padding-left: var(--edge); justify-content: center; }
.pair { display: flex; align-items: center; gap: 10px; font-size: 16px; margin: 12px 0; color: #e3eeff; }
.pair div { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pair span { color: var(--dim); }
.pair strong { margin-left: auto; color: var(--mint); font: bold 19px var(--mono); }
.keys { display: grid; gap: 4px; }
.keys button { display: grid; gap: 6px; font-size: 12px; color: #adbfdb; grid-template-columns: 16px minmax(35px,19%) 1fr 57px; padding: 3px 0; text-align: left; }
.keys code:first-child { color: var(--dim); }
.keys code:last-child { text-align: right; }
.keys span { overflow: hidden; text-overflow: ellipsis; }
.keys i, .keys b { height: 6px; display: block; background: #22324a; border-radius: 3px; }
.keys b { background: #699cff; }
.keys button[aria-pressed=true] { color: var(--mint); }
.keys button[aria-pressed=true] b { background: var(--mint); }
.channels { height: 38px; display: flex; gap: 2px; align-items: end; margin: 10px 0 12px; }
.channels i { flex: 1; border-radius: 2px; background: #aa97ff; }
.inspect p { color: var(--dim); font-size: 12px; line-height: 1.65; }
@media(max-width:1150px) {
  .attention { grid-template-columns: 1.15fr 1fr; }
  .matrix { gap: 2px; font-size: 10px; }
  .pair { gap: 6px; font-size: 14px; }
  .pair strong { font-size: 16px; }
}
@media(max-width:660px) {
  .attention { grid-template-columns: 1fr; }
  .matrix { min-height: 275px; }
  .inspect { border: none; border-top: 1px solid var(--line); padding: 16px 0 0; }
}
</style>
