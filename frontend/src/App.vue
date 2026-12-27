<script setup>
// 根组件：只承载路由视图，页面级布局由各视图自行组织
</script>

<template>
  <router-view v-slot="{ Component }">
    <transition name="wf-fade" mode="out-in">
      <component :is="Component" />
    </transition>
  </router-view>
</template>

<style>
.wf-fade-enter-active,
.wf-fade-leave-active {
  transition: opacity 0.16s ease;
}

.wf-fade-enter-from,
.wf-fade-leave-to {
  opacity: 0;
}
</style>
