import { onBeforeUnmount, onMounted, ref, shallowRef, markRaw } from 'vue'
import { streamPost } from '../api'
import model from './v4.json'

export const displayToken = token => token?.text?.replaceAll(' ', '␣').replaceAll('\n', '↵').replaceAll('\t', '⇥') || '—'
export function percent(p) {
  if (p > 0 && p < .0001) return '<0.01%'
  if (p > .9999 && p < 1 - 1e-12) return '>99.99%'
  return (p * 100).toFixed(2) + '%'
}

// The backend packs the unmasked lower triangle separately for each query head.
export function attentionRow(layer, row, head) {
  const offset = row * (row + 1) / 2
  if (head) return layer.causal[head - 1].slice(offset, offset + row + 1)
  const avg = Array(row + 1).fill(0)
  for (const plane of layer.causal) {
    for (let i = 0; i <= row; i++) avg[i] += plane[offset + i] / layer.causal.length
  }
  return avg
}

export function useExperiment(emit) {
  const result = shallowRef(null)
  const draft = ref('')
  const running = ref(false)
  const warning = ref('')
  const loading = ref(true)
  const position = ref(0)
  const previous = shallowRef(null)
  let example, controller

  function restore(record, pos = record.tokens.length - 1) {
    result.value = record
    position.value = pos
    draft.value = record.text
  }

  function reset() {
    if (running.value) return
    previous.value = null
    warning.value = ''
    if (example) restore(example)
  }

  onMounted(async () => {
    try {
      const { text, events } = (await import('./forward-example.json')).default
      example = { text, tokens: events[0].tokens, embedding: events[1].rms, layers: events.slice(2,-1),
        output: events.at(-1), sample: true }
      if (!result.value) {
        const prefill = draft.value
        restore(example)
        if (prefill) draft.value = prefill
      }
    } catch {
      warning.value = '无法载入示例，可直接输入短文本运行。'
    } finally {
      loading.value = false
    }
  })

  function undo() {
    if (!running.value && previous.value) {
      restore(previous.value.record, previous.value.position)
      previous.value = null
      warning.value = ''
    }
  }

  async function run(text, continuation = false) {
    if (running.value || !text.trim() || loading.value) return
    if (text.length > 160) {
      warning.value = '文本过长，请缩短到 160 个字符以内。'
      return
    }
    const before = result.value
    const saved = { position: position.value, record: before }
    const original = draft.value
    draft.value = text
    controller = new AbortController()
    const signal = controller.signal
    running.value = true
    warning.value = ''
    emit('busy', true)
    const data = { text, tokens: [], embedding: [], layers: [], output: null }
    let error
    try {
      await streamPost('/model/forward', { text }, event => {
        if (signal.aborted) return
        switch (event.type) {
          case 'error':
            error = event.message
            return
          case 'tokens':
            data.tokens = event.tokens
            position.value = data.tokens.length - 1
            break
          case 'embedding':
            data.embedding = event.rms
            break
          case 'layer':
            data.layers = [...data.layers, markRaw(event)]
            break
          case 'done':
            data.output = event
            break
        }
        result.value = { ...data }
      }, { signal, quiet: true })
      if (signal.aborted) throw new Error('已停止实验。')
      if (error || !data.output || data.layers.length !== model.layers) {
        throw new Error(error || '未收到完整实验数据，请重试。')
      }
      previous.value = continuation ? saved : null
      return true
    } catch (err) {
      result.value = before
      draft.value = original
      position.value = saved.position
      const message = signal.aborted ? '已停止实验。' :
        (err instanceof TypeError ? '无法连接逐层计算服务。' : err.message)
      warning.value = message + (before ? ' 下方保留上次完整结果。' : '')
    } finally {
      controller = null
      running.value = false
      emit('busy', false)
    }
  }

  function stop() { controller?.abort() }
  onBeforeUnmount(stop)
  return { result, draft, running, warning, loading, position, previous, reset, undo, run, stop }
}
