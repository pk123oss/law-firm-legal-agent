import { reactive, shallowReactive } from 'vue'
import { streamPost } from '../api'

// Each workflow replaces its last trace. Only the explicit test run keeps text in this view.
export function useTraces() {
  const traces = reactive({})
  async function run(kind, path, body, onEvent) {
    const start = performance.now()
    const trace = reactive({
      kind, state: 'running', metrics: {}, nodes: [], refs: [], fragments: 0,
      arrivals: shallowReactive([]),
      chars: 0, started: Date.now(), preview: '', question: kind === 'demo' ? body.question : undefined
    })
    traces[kind] = trace
    try {
      await streamPost(path, body, (event) => {
        if (event.trace) Object.assign(trace, event.trace)
        if (event.type === 'references') {
          trace.refs = [...event.cited_articles, ...event.similar_cases]
            .map(({ category, source, article_no, score }) => ({ category, source, article_no, score }))
        } else if (event.type === 'progress' && event.log) {
          trace.nodes.push({ ...event.log, key: event.node })
        } else if (event.type === 'delta' && !event.fallback) {
          const ms = Math.round(performance.now() - start)
          trace.fragments++
          trace.chars += [...event.content].length
          if (kind === 'demo') trace.preview += event.content
          // Offsets let us scrub the demo without duplicating any text.
          trace.arrivals.push({ ms, chars: trace.chars, end: trace.preview.length })
          trace.firstMs ??= ms
        } else if (event.type === 'done') {
          trace.metrics = event.metrics || {}
          trace.elapsed = event.elapsed_ms
          trace.state = (event.status && event.status !== 'success') ||
            trace.nodes.some(n => n.status !== 'success') ? 'fallback' : 'done'
        }
        onEvent?.(event)
      })
    } finally {
      if (trace.state === 'running') trace.state = 'error'
    }
  }
  return { traces, run }
}
