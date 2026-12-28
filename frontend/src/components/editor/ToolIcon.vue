<script setup>
import { computed } from 'vue'

const props = defineProps({
  name: { type: String, default: 'select' },
  size: { type: [Number, String], default: 20 },
})

const size = computed(() => `${props.size}px`)
</script>

<template>
  <svg
    class="tool-icon"
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.6"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <template v-if="name === 'select'">
      <path d="M5.2 3.4 19 11.2l-6.1 1.4-2.7 5.9z" />
    </template>
    <template v-else-if="name === 'brush'">
      <path d="M14.5 3.8 20.2 9 11 18.2H5.8v-5.1z" />
      <path d="M12.6 5.7 18.3 11" />
      <path d="M5.8 18.2c-.5 1.4-1.4 2.1-3 2.2.3-1.6 1-2.4 2-3" />
    </template>
    <template v-else-if="name === 'eraser'">
      <path d="M9.5 4.6 4.2 9.9a2 2 0 0 0 0 2.8l4.1 4.1h6.2l4.9-4.9a2 2 0 0 0 0-2.8l-4.6-4.5a2 2 0 0 0-2.8 0z" />
      <path d="M8.4 12.9 15 19.4" />
      <path d="M5 20.5h14" />
    </template>
    <template v-else-if="name === 'water'">
      <path d="M3 8.6c1.9 0 2.7 1.6 4.5 1.6S10.1 8.6 12 8.6s2.7 1.6 4.5 1.6S19.1 8.6 21 8.6" />
      <path d="M3 14.2c1.9 0 2.7 1.6 4.5 1.6s2.6-1.6 4.5-1.6 2.7 1.6 4.5 1.6 2.6-1.6 4.5-1.6" />
      <path d="M3 19.6c1.9 0 2.7-1.4 4.5-1.4" opacity=".55" />
    </template>
    <template v-else-if="name === 'forest'">
      <path d="M12 3 16.4 9h-2.3l3.4 5.2H6.5L9.9 9H7.6z" />
      <path d="M12 14.2V21" />
      <path d="M9.2 21h5.6" />
    </template>
    <template v-else-if="name === 'mountain'">
      <path d="M2.8 19.4 9 8.2l3.8 6.6 1.9-2.9 6.5 7.5z" />
      <path d="M6.9 12.8 8.4 15" opacity=".6" />
    </template>
    <template v-else-if="name === 'city'">
      <path d="M3.5 20.4h17" />
      <path d="M5.6 20.4V10.6h4.2v9.8" />
      <path d="M13.6 20.4V5.4h4.8v15" />
      <path d="M7.4 13.2h.9M7.4 16.2h.9M15.4 8.4h1.1M15.4 11.6h1.1" />
    </template>
    <template v-else-if="name === 'urban'">
      <path d="M3.5 20.4h17" />
      <path d="M5.6 20.4V10.6h4.2v9.8" />
      <path d="M13.6 20.4V5.4h4.8v15" />
      <path d="M7.4 13.2h.9M7.4 16.2h.9M15.4 8.4h1.1M15.4 11.6h1.1" />
    </template>
    <template v-else-if="name === 'land'">
      <path d="M3 20.4h18" />
      <path d="M4.4 20.4c1.6-4.2 3.4-6.3 5.4-6.3s3.8 2.1 5.4 6.3" />
      <path d="M12.3 14.1V7.4" />
      <path d="M9.4 8.2 12.3 4l2.9 4.2" />
    </template>
    <template v-else-if="name === 'vector'">
      <path d="M4.6 6.4 12 3.4l7.4 3v9.4L12 20.6l-7.4-3.4z" />
      <circle cx="4.6" cy="6.4" r="1.1" />
      <circle cx="19.4" cy="6.4" r="1.1" />
      <circle cx="12" cy="20.6" r="1.1" />
    </template>
    <template v-else-if="name === 'river'">
      <path d="M4 5.6c3.6 0 4.2 3.2 8 3.2s4.4-3.2 8-3.2" />
      <path d="M20 18.4c-3.6 0-4.2-3.2-8-3.2s-4.4 3.2-8 3.2" />
      <path d="M7 11.4v1.4" opacity=".6" />
    </template>
    <template v-else>
      <circle cx="12" cy="12" r="7" />
    </template>
  </svg>
</template>

<style scoped>
.tool-icon {
  display: block;
  flex: none;
}
</style>
