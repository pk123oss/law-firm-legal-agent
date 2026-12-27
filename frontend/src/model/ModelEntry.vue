<template>
  <button type="button" class="model-entry" @click="open()">
    <el-icon :size="17"><Box /></el-icon>模型透视
    <span v-if="running" aria-label="运行中"></span>
  </button>
  <Teleport to="body">
    <dialog v-if="visible" ref="dialog" class="model-dialog" aria-label="模型透视" @close="visible = false">
      <ModelExplorer :initial-tab="tab" :focus-run="focusRun" :traces="traces" @demo="demo" @exit="dialog.close()" />
    </dialog>
  </Teleport>
</template>

<script setup>
import { computed, defineAsyncComponent, nextTick, ref } from 'vue'
import { Box } from '@element-plus/icons-vue'
import { useTraces } from './trace'

const ModelExplorer = defineAsyncComponent(() => import('./ModelExplorer.vue'))
const { traces, run } = useTraces()
const running = computed(() => Object.values(traces).some(t => t.state === 'running'))
const tab = ref('structure')
const focusRun = ref('')
const dialog = ref()
const visible = ref(false)

async function open(kind) {
  tab.value = kind ? 'runtime' : 'structure'
  focusRun.value = kind || ''
  visible.value = true
  await nextTick()
  dialog.value?.showModal()
}
function demo(question) {
  if (traces.demo?.state === 'running') return
  run('demo', '/client/consult/preview', { question }).catch(() => {})
}

defineExpose({ open, run })
</script>

<style>
.model-entry {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  margin-right: 14px;
  padding: 7px 13px;
  background: #70dfef12;
  color: #b9f5ff;
  font-weight: 600;
  border-radius: 8px;
  border: 1px solid #7ae4f74a;
  cursor: pointer;
  white-space: nowrap;
}
.model-entry:hover { background: #70dfef2b; border-color: #7ae4f7; }
.model-entry span { width: 6px; height: 6px; border-radius: 50%; background: #47e6ab; }
.model-dialog {
  background: #090f1a;
  width: 100%;
  max-width: none;
  height: 100%;
  max-height: none;
  margin: 0;
  padding: 0;
  border: 0;
  color: #e7f1ff;
  overscroll-behavior: contain;
}
body:has(.model-dialog[open]) { overflow: hidden; }
@media (max-width: 800px) {
  .lt-topbar { padding: 0 12px !important; }
  .lt-topbar .lt-brand-sub, .lt-topbar .lt-user-pill { display: none; }
  .lt-topbar .lt-brand-title { font-size: 14px; }
  .model-entry { padding: 6px 8px; margin-right: 8px; }
}
@media (max-width: 520px) {
  .lt-topbar .lt-brand-logo { display: none; }
}
</style>
