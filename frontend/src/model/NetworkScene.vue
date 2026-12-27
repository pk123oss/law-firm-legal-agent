<template>
  <div class="scene" :class="{ paused: !playing }">
    <svg ref="svg" viewBox="0 0 1000 440" role="img" :aria-label="detail ? '解码层内部结构' : '模型计算图'"
         @pointerdown="start" @pointermove="drag" @pointerup="stop" @pointercancel="stop"
         @wheel.prevent="zoomBy($event.deltaY > 0 ? -0.12 : 0.12)">
      <defs>
        <pattern id="mx-grid" width="10" height="10" patternUnits="userSpaceOnUse">
          <path d="M0 10V0H10" stroke="#edfcff" stroke-width=".95" opacity=".52" fill="none" />
          <circle cx="1" cy="1" r="1.1" fill="white" opacity=".8" />
        </pattern>
        <pattern id="mx-cell" width="12" height="12" patternUnits="userSpaceOnUse">
          <rect x="1" y="1" width="8" height="8" rx="1" fill="#fff" opacity=".28"/>
        </pattern>
        <linearGradient id="mx-shine" x2="0" y2="1">
          <stop stop-color="#fff" stop-opacity=".21"/><stop offset=".32" stop-color="#fff" stop-opacity="0"/>
          <stop offset=".7" stop-color="#030931" stop-opacity=".34"/><stop offset="1" stop-color="#fff" stop-opacity=".15"/>
        </linearGradient>
        <linearGradient id="mx-stream">
          <stop stop-color="#58e1d7"/><stop offset=".5" stop-color="#759fff"/>
          <stop offset=".75" stop-color="#c29bff"/><stop offset="1" stop-color="#ffc176"/>
        </linearGradient>
        <filter id="mx-glow" x="-80%" y="-80%" width="260%" height="260%">
          <feGaussianBlur stdDeviation="5"/>
        </filter>
      </defs>
      <g :transform="cameraTransform">
        <g class="floor">
          <path v-for="line in floor" :key="line" :d="line" />
        </g>
        <g fill="none" stroke="url(#mx-stream)">
          <path v-for="(d,i) in wires" :key="i" :d="d" :opacity="i % 3 ? .36 : .7"
                :stroke-width="i % 3 ? 1 : 1.6"/>
          <path v-for="(d,i) in wires" :key="'dash'+i" class="flow" :d="d"
                :style="{ animationDelay: -i * .17 + 's' }"/>
        </g>

        <g v-for="(group,index) in meshes" :key="index" :style="{color: nodes[index].color}"
           class="mesh" @click="choose(index)">
          <g v-for="(s,j) in group" :key="j" class="plate" :class="{ highlight: s.stack && s.active }"
             @click.stop="choose(index, s.layer)">
            <g :transform="s.transform">
              <rect v-if="s.active" :width="s.depth" :height="s.height" fill="currentColor"
                    opacity=".48" filter="url(#mx-glow)" />
              <rect :width="s.depth" :height="s.height" fill="#061535" :opacity="s.stack ? .65 : .85" />
              <rect :width="s.depth" :height="s.height" fill="currentColor"
                    :opacity="s.active ? .72 : s.stack ? .25 : .54" />
              <rect :width="s.depth" :height="s.height" fill="url(#mx-shine)" />
              <rect :width="s.depth" :height="s.height" :fill="s.cells ? 'url(#mx-cell)' : 'url(#mx-grid)'"
                    :opacity="s.stack && !s.active ? .38 : .73" />
              <rect :width="s.depth" :height="s.height" fill="none" stroke="currentColor"
                    :stroke-width="s.active ? 3 : 1.6" />
            </g>
            <path :d="s.edge" fill="currentColor" :opacity="s.active ? 1 : .62" />
            <path :d="s.rim" stroke="white" fill="none" :opacity="s.active ? 1 : .34" stroke-width="1.2"/>
            <path v-if="s.stack" :d="s.lights" stroke="white" :stroke-width="s.active ? 3 : 1.8"
                  opacity=".72" fill="none" :stroke-dasharray="(3+j%4) + ' 9 2 21 2 6'" />
          </g>
        </g>
        <g v-if="!detail && active === 2" class="layer-pin" pointer-events="none"
           :transform="'translate('+selectedPoint.x+' '+selectedPoint.y+')'">
          <path d="M0 1V-29" stroke="#69ffea" stroke-width="1.5"/>
          <circle r="4" fill="#69ffea" stroke="#0b3150" stroke-width="1.5"/>
          <rect x="-39" y="-58" rx="6" width="78" height="29" fill="#123639" stroke="#439d95"/>
          <text text-anchor="middle" y="-38" fill="#78ffef" font-size="16" font-weight="600">第 {{ layer }} 层</text>
        </g>
        <g v-if="detail" class="skips">
          <path v-for="d in skips" :key="d" :d="d" stroke="#75efdf" fill="none" stroke-width="1.8"/>
          <path v-for="d in skips" :key="'skip'+d" :d="d" class="flow" stroke="#ddfffa" fill="none"/>
        </g>
        <g v-else fill="#ffcf90" @click="choose(5)" class="mesh">
          <circle v-for="(pt,i) in sampling" :key="i" :cx="pt.x" :cy="pt.y" :r="pt.r" :opacity="pt.opacity"/>
          <circle :cx="end.x" :cy="end.y" r="14" opacity=".64" filter="url(#mx-glow)"/>
          <circle :cx="end.x" :cy="end.y" r="6" stroke="#fff4d7" stroke-width="2"/>
        </g>
        <g fill="none" stroke="#e0fbff" pointer-events="none">
          <path v-for="(d,i) in front" :key="i" :d="d" class="flow"
                :style="{ animationDelay: -i * .34 + 's' }" opacity=".78"/>
        </g>
        <g v-if="detail" pointer-events="none" font-weight="600" text-anchor="middle" font-size="16">
          <g v-for="(mark,i) in operations" :key="i" :transform="mark.transform">
            <circle r="14" fill="#0b1f31" :stroke="mark.color" stroke-width="1.5"/>
            <text y="5" :fill="mark.color">{{ mark.name }}</text>
          </g>
        </g>
        <g v-for="(tag,i) in labels" :key="tag.title" class="label" :style="{color: nodes[i].color}"
           @click="choose(i)">
          <path :d="tag.line" stroke="currentColor" fill="none" :opacity="i === active ? 1 : .6"/>
          <circle :cx="tag.pin.x" :cy="tag.pin.y" r="3" fill="currentColor"/>
          <g :transform="'translate(' + tag.x + ',' + tag.y + ')'">
            <rect x="-68" y="-23" width="136" height="54" rx="8" fill="#0e1a2b" :opacity="i === active ? .97 : 0"
                  stroke="currentColor" stroke-opacity=".6"/>
            <text text-anchor="middle" :fill="i === active ? 'currentColor' : '#e3efff'" font-weight="600" font-size="19">{{ tag.title }}</text>
            <text class="label-sub" text-anchor="middle" y="21" fill="currentColor" font-family="Consolas, monospace" font-size="16">{{ tag.sub }}</text>
          </g>
        </g>
      </g>
    </svg>
    <div class="tools">
      <button class="mx-icon" title="放大" aria-label="放大" @click="zoomBy(.2)"><el-icon><Plus /></el-icon></button>
      <button class="mx-icon" title="缩小" aria-label="缩小" @click="zoomBy(-.2)"><el-icon><Minus /></el-icon></button>
      <button class="mx-icon" title="还原视角" aria-label="还原视角" @click="reset"><el-icon><Aim /></el-icon></button>
    </div>
    <span class="gesture mx-muted">{{ zoom > 1 ? '拖动平移' : '拖动旋转' }} · 滚轮缩放 · 点击查看节点</span>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Aim, Minus, Plus } from '@element-plus/icons-vue'
import p from './v4.json'

const props = defineProps({ detail: Boolean, active: Number, layer: Number, nodes: Array, playing: Boolean })
const emit = defineEmits(['select'])
const svg = ref()
const yaw = ref(.54)
const pitch = ref(.26)
const zoom = ref(1)
const pan = ref({ x: 0, y: 0 })
const clamp = (n, low, high) => Math.min(high, Math.max(low, n))
const cameraTransform = computed(() => 'translate(' + (500 + pan.value.x) + ' ' + (220 + pan.value.y) +
  ') scale(' + zoom.value + ') translate(-500 -220)')
function reset() {
  yaw.value = .54
  pitch.value = .26
  zoom.value = 1
  pan.value = { x: 0, y: 0 }
}
function zoomBy(d) {
  zoom.value = clamp(zoom.value + d, .8, 2.4)
  if (zoom.value <= 1) pan.value = { x: 0, y: 0 }
}
watch(() => props.detail, reset)
let gesture, moved
function start(event) {
  moved = false
  gesture = { x: event.clientX, y: event.clientY, yaw: yaw.value, pitch: pitch.value, pan: pan.value }
  event.target.setPointerCapture(event.pointerId)
}
function drag(event) {
  if (!gesture) return
  const dx = event.clientX - gesture.x
  const dy = event.clientY - gesture.y
  if (!moved && Math.abs(dx) + Math.abs(dy) < 4) return
  moved = true
  if (zoom.value > 1) {
    const ratio = 1000 / svg.value.clientWidth
    const lim = zoom.value - 1
    pan.value = { x: clamp(gesture.pan.x + dx * ratio, -500*lim, 500*lim),
      y: clamp(gesture.pan.y + dy * ratio, -220*lim, 220*lim) }
  } else {
    yaw.value = clamp(gesture.yaw + dx * .004, .38, .82)
    pitch.value = clamp(gesture.pitch + dy * .003, -.18, .35)
  }
}
function stop() { gesture = null }
function choose(index, layer) {
  if (!moved) emit('select', index, layer)
}

// Orthographic projection of the tensor planes. X is the forward path, Z is depth.
const camera = computed(() => {
  const a = yaw.value, b = pitch.value
  return { xx: Math.cos(a) / .86, xy: Math.sin(a) * Math.sin(b) / .86,
    zx: Math.sin(a), zy: -Math.cos(a) * Math.sin(b), yy: Math.cos(b) }
})
function project(x, y = 0, z = 0) {
  const c = camera.value
  return { x: 500 + (x - 500) * c.xx + z * c.zx, y: 220 + (x - 500) * c.xy + z * c.zy + y * c.yy }
}
function point(...args) {
  const v = project(...args)
  return v.x.toFixed(1) + ',' + v.y.toFixed(1)
}
const range = n => Array.from({ length: n }, (_, i) => i)
const floor = computed(() => [
  ...range(31).map(i => 'M' + point(30+i*32, 138, -230) + 'L' + point(30+i*32, 138, 230)),
  ...range(13).map(i => 'M' + point(20, 138, i*36-216) + 'L' + point(980, 138, i*36-216))
])
function plate(x, height, depth, active, y = 0, layer = 0, cells = false) {
  const c = camera.value
  const origin = project(x, y - height/2, -depth/2)
  const top = point(x, y-height/2, -depth/2)
  const bottom = point(x, y+height/2, -depth/2)
  const far = point(x, y-height/2, depth/2)
  const side = active ? 6 : 3
  return {
    active, layer, stack: !!layer, cells, height, depth,
    transform: 'matrix(' + [c.zx, c.zy, 0, c.yy, origin.x, origin.y].join(' ') + ')',
    edge: 'M'+far+'h-'+side+'L'+point(x-side, y-height/2, -depth/2)+'V'+project(x,y+height/2,-depth/2).y+'L'+bottom+'L'+top+'Z',
    rim: 'M'+far+'L'+top+'L'+bottom,
    lights: 'M'+top+'L'+bottom
  }
}
const layerX = i => 314 + i * 10.7
const selectedPoint = computed(() => project(layerX(props.layer - 1), -94, -67))
const operations = computed(() => [
  ...['Q','K','V'].map((name,i) => ({
    name, color: '#87dcff', transform: 'translate('+point(218,(i-1)*68)+')'
  })),
  ...[396,914].map(x => ({ name: '+', color: '#75efdf', transform: 'translate('+point(x)+')' }))
])
const meshes = computed(() => {
  const on = i => props.active === i
  if (props.detail) return [
    [plate(84,120,85,on(0))],
    [-68,0,68].flatMap((y,i) => range(i ? 2 : 5).map(j => plate(208+j*12,53,86,on(1),y,0,true))),
    [plate(396,111,79,on(2))],
    [plate(536,120,85,on(3))],
    [plate(665,160,120,on(4)),plate(709,238,136,on(4),0,0,true),plate(754,160,120,on(4))],
    [plate(914,111,79,on(5))]
  ]
  return [
    range(6).map(i => plate(69,16,76,on(0), (i-2.5)*24,0,true)),
    range(3).map(i => plate(176+i*14,168,122,on(1),0,0,true)),
    range(p.layers).map(i => {
      const gap = !on(2) || i+1 === props.layer ? 0 : i+1 < props.layer ? -13 : 13
      return plate(layerX(i)+gap, 188, 134, on(2) && i+1 === props.layer, 0, i+1)
    }),
    [plate(706,124,90,on(3))],
    [plate(815,218,108,on(4),0,0,true),plate(833,218,108,on(4),0,0,true)],
    []
  ]
})
const skips = computed(() => [[36,396],[454,914]].map(([a,b]) =>
  'M'+point(a)+'L'+point(a,135)+'L'+point(b,135)+'L'+point(b,0)))
function wire(i, total) {
  const u = (i / (total-1) - .5) * 2
  const y = u*62
  const z = Math.sin(i*7)*19
  if (props.detail) {
    const qkv = (i%3 - 1)*68 + u*21
    return 'M'+point(36,y*.62,z)+'L'+point(84,y*.62,z)+'C'+point(140,y*.62,z)+' '+point(154,qkv,z)+' '+point(223,qkv,z)+
      'S'+point(327,y*.64,z)+' '+point(396,y*.64,z)+'L'+point(536,y*.64,z)+
      'C'+point(610,y*.64,z)+' '+point(621,y*1.5,z)+' '+point(710,y*1.5,z)+'S'+point(814,y*.64,z)+' '+point(944,y*.64,z)
  }
  return 'M'+point(69,y,z)+'C'+point(150,y,z)+' '+point(183,y*1.3,z)+' '+point(314,y*1.3,z)+
    'L'+point(603,y*1.3,z)+'C'+point(662,y*1.3,z)+' '+point(660,y*.83,z)+' '+point(706,y*.83,z)+
    'S'+point(785,y*1.6,z)+' '+point(830,y*1.6,z)+'C'+point(880,y*1.6,z)+' '+point(899,0)+' '+point(946)
}
const wires = computed(() => range(22).map(i => wire(i,22)))
const front = computed(() => range(6).map(i => wire(i,6)))
const end = computed(() => project(946))
const sampling = computed(() => range(42).map(i => ({
  ...project(862+(i%7)*10, Math.sin(i*8.71)*(7-i%7)*10), r: 1.3+i%3*.53, opacity: .4+i%5*.12
})))
const labels = computed(() => {
  const positions = props.detail
    ? [[84,327,64],[232,39,104],[396,395,136],[536,70,70],[710,47,134],[914,152,63]]
    : [[69,289,78],[183,35,96],[462,392,111],[695,118,74],[824,54,122],[946,171,16]]
  return positions.map(([x,y,h],i) => {
    const pin = project(x,y < 220 ? -h : h)
    const labelX = clamp(pin.x,76,924)
    const labelY = y < 220 ? clamp(Math.min(y, pin.y-40),31,175) : clamp(Math.max(y,pin.y+35),270,399)
    return { x: labelX, y: labelY, pin,
      line: 'M'+pin.x+','+pin.y+' L'+labelX+','+(labelY+(y<220 ? 33 : -25)),
      title: props.nodes[i].label, sub: props.nodes[i].short }
  })
})
</script>

<style scoped>
.scene {
  flex: 1;
  min-height: 0;
  position: relative;
  display: flex;
  align-items: stretch;
  background: radial-gradient(ellipse at 44% 53%, #244ca33b, transparent 59%);
  user-select: none;
}
svg { display: block; min-width: 0; flex: 1; width: 100%; touch-action: none; cursor: grab; }
svg:active { cursor: grabbing; }
.floor { stroke: #558cc9; opacity: .135; fill: none; stroke-width: .8; }
.flow { stroke-width: 2.4; stroke-dasharray: 5 12 15 215; animation: mx-flow 2s linear infinite; }
.paused .flow { animation-play-state: paused; }
@keyframes mx-flow { to { stroke-dashoffset: -247; } }
.mesh, .label { cursor: pointer; }
.plate.highlight { color: #5bffdf; }
.plate:hover, .label:hover { color: #c1fff9; }
.gesture, .tools { position: absolute; bottom: 12px; }
.gesture { left: 18px; pointer-events: none; }
.tools { display: flex; gap: 6px; right: 15px; }
.tools .mx-icon { background: #101e31; }
@media(max-width:600px) {
  .label text { font-size: 27px; }
  .label .label-sub { display: none; }
  .layer-pin text { font-size: 21px; }
  .label rect { y: -32px; height: 46px; width: 162px; x: -81px; }
  .gesture { font-size: 10px; left: 10px; }
  .tools { right: 8px; }
}
</style>
