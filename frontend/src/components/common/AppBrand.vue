<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()

const props = defineProps({
  badge: { type: String, default: 'V1.0' },
  to: { type: String, default: '/' },
})

const isCurrent = computed(() => route.path === props.to)
</script>

<template>
  <router-link :to="to" class="brand" :class="{ 'brand--static': isCurrent }">
    <span class="brand__mark">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path d="M3.5 18.5 9 6.5l3.6 7 2.4-4 5.5 9z" fill="currentColor" opacity=".95" />
        <path d="M9 6.5 12.6 13.5 15 9.5l2.2 3.6" stroke="#0b0d12" stroke-width="1" opacity=".35" />
      </svg>
    </span>
    <span class="brand__text">
      <span class="brand__name">WorldForge</span>
      <span class="brand__badge">{{ badge }}</span>
    </span>
  </router-link>
</template>

<style scoped>
.brand__text {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.brand--static {
  pointer-events: none;
}
</style>
