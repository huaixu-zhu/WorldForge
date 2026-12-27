<script setup>
import { computed } from 'vue'

const props = defineProps({
  width: { type: Number, default: 256 },
  height: { type: Number, default: 256 },
  hue: { type: Number, default: 250 },
  grid: { type: Boolean, default: true },
  faded: { type: Boolean, default: false },
})

const PALETTES = [
  {
    water: '#22313d',
    waterDeep: '#111b23',
    land: '#b08a52',
    land2: '#8a6b3c',
    coast: '#e0c795',
    peak: '#f0dcb4',
  },
  {
    water: '#123037',
    waterDeep: '#071419',
    land: '#3f7d58',
    land2: '#6d9a5e',
    coast: '#a9c994',
    peak: '#dfe9c2',
  },
  {
    water: '#171e38',
    waterDeep: '#0a0e1c',
    land: '#6d7f9c',
    land2: '#4a5870',
    coast: '#c2d1e6',
    peak: '#eef3fb',
  },
  {
    water: '#221e30',
    waterDeep: '#100e19',
    land: '#8a5d63',
    land2: '#b08268',
    coast: '#e0bda4',
    peak: '#f5ddca',
  },
]

/**
 * 每个色系对应一组简化的陆地轮廓，仅用于缩略图占位，
 * 不代表真实地图数据（真实渲染由 PixiJS 层负责）。
 */
const VARIANTS = [
  {
    shapes: [
      {
        d: 'M9,27 C17,14 33,10 45,17 C55,11 69,16 71,28 C80,32 82,43 74,49 C77,60 67,69 57,66 C51,77 35,80 29,70 C17,72 9,61 12,51 C5,44 4,33 9,27 Z',
        fill: 'land',
        coast: true,
      },
      {
        d: 'M30,33 C34,26 44,26 47,33 C44,40 34,40 30,33 Z',
        fill: 'peak',
        opacity: 0.8,
      },
      {
        d: 'M77,54 C85,49 95,54 94,63 C93,71 84,76 78,71 C72,67 72,59 77,54 Z',
        fill: 'land2',
        coast: true,
      },
      {
        d: 'M59,9 C66,5 74,8 74,15 C72,20 64,21 60,17 Z',
        fill: 'land',
        coast: true,
      },
      {
        d: 'M20,70 C25,67 30,71 28,76 C25,80 19,78 20,70 Z',
        fill: 'land2',
      },
    ],
    rivers: [
      'M38,31 C41,42 35,50 43,58 C49,65 47,73 45,79',
      'M78,57 C77,64 72,68 66,70',
    ],
  },
  {
    shapes: [
      {
        d: 'M7,48 C11,36 25,32 33,40 C40,35 51,39 50,49 C57,55 51,65 42,64 C37,73 25,72 21,65 C11,66 4,58 7,48 Z',
        fill: 'land',
        coast: true,
      },
      {
        d: 'M55,14 C63,9 73,13 71,22 C77,28 71,37 63,35 C57,41 48,36 50,28 C47,20 49,17 55,14 Z',
        fill: 'land2',
        coast: true,
      },
      {
        d: 'M28,52 C33,48 39,52 37,58 C35,63 28,62 27,57 Z',
        fill: 'peak',
        opacity: 0.7,
      },
      {
        d: 'M69,58 C77,52 87,56 86,64 C87,72 78,77 71,73 C65,69 64,62 69,58 Z',
        fill: 'land',
        coast: true,
      },
      {
        d: 'M39,79 C44,76 50,78 49,83 C48,88 41,88 39,85 Z',
        fill: 'land2',
      },
    ],
    rivers: ['M21,47 C28,51 31,58 38,62', 'M60,24 C62,31 58,36 52,38'],
  },
  {
    shapes: [
      {
        d: 'M8,18 C20,8 38,10 44,18 C52,10 66,10 76,18 C88,20 92,32 84,40 C92,48 88,60 76,62 C72,74 58,80 48,73 C38,82 24,78 22,68 C10,66 4,54 10,46 C4,36 3,24 8,18 Z',
        fill: 'land',
        coast: true,
      },
      {
        d: 'M26,16 C34,9 47,10 53,16 C46,23 34,24 26,16 Z',
        fill: 'peak',
        opacity: 0.85,
      },
      {
        d: 'M32,42 C38,37 46,40 45,47 C44,53 35,54 32,48 Z',
        fill: 'peak',
        opacity: 0.55,
      },
      {
        d: 'M79,73 C85,70 91,74 89,80 C86,85 79,83 78,78 Z',
        fill: 'land2',
        coast: true,
      },
      {
        d: 'M80,30 C85,27 90,31 88,36 C86,40 80,38 80,30 Z',
        fill: 'land2',
      },
    ],
    rivers: ['M40,26 C43,38 38,46 44,54 C49,61 46,68 42,74'],
  },
  {
    shapes: [
      {
        d: 'M5,54 C9,38 23,30 35,36 C43,26 57,28 61,38 C73,36 83,44 81,54 C87,62 79,72 67,70 C63,80 49,84 41,76 C31,82 17,78 17,68 C7,66 2,60 5,54 Z',
        fill: 'land',
        coast: true,
      },
      {
        d: 'M30,53 C35,48 42,51 41,57 C40,62 32,63 30,58 Z',
        fill: 'peak',
        opacity: 0.65,
      },
      {
        d: 'M69,15 C75,11 82,15 80,21 C77,26 70,24 69,15 Z',
        fill: 'land2',
        coast: true,
      },
      {
        d: 'M85,37 C90,34 95,38 93,43 C91,47 85,45 85,37 Z',
        fill: 'land2',
      },
      {
        d: 'M14,76 C19,73 24,77 22,82 C20,86 14,84 14,76 Z',
        fill: 'land2',
      },
    ],
    rivers: ['M33,38 C37,47 31,54 38,60 C44,66 42,73 40,79'],
  },
]

const paletteIndex = computed(() => {
  const normalized = ((props.hue % 360) + 360) % 360
  return Math.floor(normalized / 90) % PALETTES.length
})

const palette = computed(() => PALETTES[paletteIndex.value])
const variant = computed(() => VARIANTS[paletteIndex.value])

const style = computed(() => ({
  aspectRatio: `${props.width} / ${props.height}`,
  backgroundColor: palette.value.water,
  backgroundImage: `radial-gradient(ellipse 85% 75% at 50% 48%, ${palette.value.water} 0%, ${palette.value.waterDeep} 100%)`,
}))

function fillColor(shape) {
  return palette.value[shape.fill] ?? palette.value.land
}
</script>

<template>
  <div class="map-preview" :class="{ 'map-preview--faded': faded }" :style="style">
    <svg class="map-preview__art" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
      <path
        v-for="(shape, index) in variant.shapes"
        :key="index"
        :d="shape.d"
        :fill="fillColor(shape)"
        :opacity="shape.opacity ?? 1"
        :stroke="shape.coast ? palette.coast : 'none'"
        stroke-width="0.45"
        stroke-opacity="0.55"
        stroke-linejoin="round"
      />
      <path
        v-for="(river, index) in variant.rivers"
        :key="`river-${index}`"
        :d="river"
        fill="none"
        stroke="#9ad4f2"
        stroke-width="0.45"
        stroke-linecap="round"
        opacity="0.6"
      />
    </svg>

    <div class="map-preview__noise" />
    <div v-if="grid" class="map-preview__grid" />
    <div class="map-preview__sheen" />
    <slot />
  </div>
</template>

<style scoped>
.map-preview {
  position: relative;
  width: 100%;
  overflow: hidden;
  border-radius: inherit;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.05);
}

.map-preview--faded {
  filter: saturate(0.5) brightness(0.82);
}

.map-preview__art {
  position: absolute;
  inset: 0;
  display: block;
  width: 100%;
  height: 100%;
}

.map-preview__noise {
  position: absolute;
  inset: 0;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='140' height='140'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='140' height='140' filter='url(%23n)' opacity='0.5'/%3E%3C/svg%3E");
  mix-blend-mode: overlay;
  opacity: 0.2;
  pointer-events: none;
}

.map-preview__grid {
  position: absolute;
  inset: 0;
  background-image:
    repeating-linear-gradient(to right, rgba(255, 255, 255, 0.13) 0 1px, transparent 1px 7%),
    repeating-linear-gradient(to bottom, rgba(255, 255, 255, 0.13) 0 1px, transparent 1px 7%);
  opacity: 0.45;
  mask-image: radial-gradient(ellipse at center, #000 30%, transparent 92%);
  pointer-events: none;
}

.map-preview__sheen {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(120% 70% at 10% 0%, rgba(255, 255, 255, 0.1), transparent 55%),
    linear-gradient(180deg, transparent 58%, rgba(0, 0, 0, 0.32) 100%);
  pointer-events: none;
}
</style>
