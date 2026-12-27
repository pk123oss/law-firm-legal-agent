<template>
  <aside class="mx-card predictions">
    <div class="mx-top">
      <h3>下一词预测</h3>
      <code class="matrix-size">1 × {{ model.vocab }}</code>
    </div>
    <p class="mx-muted">第 {{ model.layers }} 层之后 · 末位置投影</p>
    <div v-if="running || !output" class="progress">
      <el-icon class="is-loading"><Loading /></el-icon>
      <strong>{{ stage }}</strong>
      <div><i :style="{width: (result.output ? 0 : result.layers.length / (model.layers+1))*100+'%'}"></i></div>
      <span>计算完成后显示词表概率</span>
    </div>
    <template v-else>
      <div class="best">
        <span>首选</span><strong>{{ displayToken(output.candidates[0]) }}</strong>
        <code>{{ percent(score.probabilities[0]) }}</code>
      </div>
      <div class="mx-top temperature">
        <span>温度 T</span>
        <div class="mx-seg">
          <button v-for="(s,i) in output.scores" :key="s.temperature" :aria-pressed="temp === i"
                  :aria-label="'温度 '+s.temperature" @click="temp = i">{{ s.temperature.toFixed(1) }}</button>
        </div>
      </div>
      <div class="list">
        <div class="cols mx-muted"><span>候选 Token</span><span>Logit</span><span>概率</span></div>
        <button v-for="(token,i) in output.candidates" :key="token.id" class="cols"
                :aria-pressed="i === chosen" @click="chosen = i"
                :title="displayToken(token)+' · ID '+token.id+' · '+percent(score.probabilities[i])">
          <span>{{ displayToken(token) }}</span><code>{{ token.logit.toFixed(2) }}</code>
          <code>{{ percent(score.probabilities[i]) }}</code>
          <i><b :style="{width: score.probabilities[i]*100+'%'}"></b></i>
        </button>
      </div>
      <div class="mx-top mx-muted">
        <span>其余词项 {{ percent(other) }}</span>
        <span title="全词表概率分布的信息熵。值越小，分布越集中。">熵 {{ score.entropy.toFixed(2) }} bits</span>
      </div>
      <button class="mx-button mx-primary append" :disabled="!!reason" @click="$emit('append',token.text)">
        <span>{{ reason || '接上「'+displayToken(token)+'」再算一步' }}</span>
        <el-icon v-if="!reason"><ArrowRight /></el-icon>
      </button>
      <p class="mx-muted">在完整词表上计算 Softmax。温度仅改变此处的概率分布，续写时会重新分词。</p>
    </template>
  </aside>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { ArrowRight, Loading } from '@element-plus/icons-vue'
import { displayToken, percent } from './experiment'
import model from './v4.json'

const props = defineProps({ result: Object, running: Boolean, stage: String, modified: Boolean })
defineEmits(['append'])
const temp = ref(2)
const chosen = ref(0)
const output = computed(() => props.result.output)
const score = computed(() => output.value.scores[temp.value])
const token = computed(() => output.value.candidates[chosen.value])
const other = computed(() => Math.max(0, 1 - score.value.probabilities.reduce((a,b) => a+b,0)))
const reason = computed(() => {
  if (props.modified) return '输入已变更，请先运行实验'
  if (token.value.split) return '字节片段无法单独续写'
  if (token.value.id >= 151643) return '特殊 Token 不参与续写'
  if (props.result.tokens.length >= 32) return '已达到实验长度上限'
  return ''
})
watch(output, () => { chosen.value = 0 })
</script>

<style scoped>
.predictions { display: flex; flex-direction: column; padding: var(--edge); }
.matrix-size { color: var(--blue); font-size: 13px; }
.predictions p { line-height: 1.65; font-size: 12px; color: var(--dim); margin-top: 6px; }
.progress { flex: 1; display: grid; justify-items: center; gap: 13px; align-content: center; min-height: 160px; color: var(--mint); }
.progress span { font-size: 12px; color: var(--dim); }
.progress div { width: 80%; background: var(--muted); height: 5px; border-radius: 3px; }
.progress div i { display: block; border-radius: inherit; height: 100%; background: var(--mint); transition: width .1s; }
.best { display: flex; align-items: center; gap: 10px; margin: 18px 0; padding: 12px; border-radius: 8px; background: linear-gradient(100deg,#133838,#152836); color: var(--mint); font-size: 12px; }
.best strong { font-size: 21px; color: #edfaff; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.best code { margin-left: auto; font-weight: bold; font-size: 21px; }
.temperature { font-size: 13px; color: #bdcce1; gap: 6px; }
.temperature button { padding: 5px 8px; font: 13px var(--mono); }
.temperature button[aria-pressed=true] { color: var(--mint); }
.list { flex: 1; margin: 14px 0 12px; display: flex; flex-direction: column; gap: 2px; }
.cols { display: grid; grid-template-columns: minmax(0,1fr) 58px 70px; gap: 6px; align-items: center; padding: 1px 10px; text-align: right; }
.cols span:first-child { overflow: hidden; text-overflow: ellipsis; text-align: left; }
button.cols { flex: 1; color: #b7cbe6; padding: 6px 10px; font-size: 13px; border-radius: 6px; }
button.cols:hover { background: var(--muted); }
button.cols[aria-pressed=true] { background: #153138; color: var(--mint); }
.cols i { grid-column: 1/-1; height: 4px; display: block; background: #223149; border-radius: 5px; }
.cols b { display: block; background: #75a8ff; transition: width .2s; border-radius: inherit; height: 100%; }
[aria-pressed=true] b { background: var(--mint); }
.append { width: 100%; margin: 16px 0 4px; min-height: 38px; }
.append span { overflow: hidden; text-overflow: ellipsis; }
@media(max-height:830px) and (min-width:901px) {
  .best { margin: 10px 0; padding: 8px 12px; }
  .list { margin: 8px 0; }
  button.cols { padding: 4px 10px; gap: 4px; font-size: 12px; }
}
</style>
