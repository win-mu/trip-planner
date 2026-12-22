<template>
  <div id="app">
    <a-layout style="min-height: 100vh">
      <a-layout-header style="background: #001529; padding: 0 50px">
        <div style="color: white; font-size: 24px; font-weight: bold">
          🌍 智能旅行助手
        </div>
      </a-layout-header>
      <a-layout-content style="padding: 24px">
        <router-view />
      </a-layout-content>
      <a-layout-footer style="text-align: center">
        智能旅行助手 ©2025 基于HelloAgents框架
      </a-layout-footer>
    </a-layout>
  </div>
</template>

<script setup lang="ts">
</script>

<style>
#app {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial,
    'Noto Sans', sans-serif;
}

/* 移动端适配：收窄框架内边距，避免横向滚动 */
@media (max-width: 768px) {
  #app .ant-layout-header {
    padding: 0 16px !important;
    height: 56px !important;
    line-height: 56px !important;
  }

  #app .ant-layout-header > div {
    font-size: 18px !important;
  }

  #app .ant-layout-content {
    padding: 12px !important;
  }

  #app .ant-layout-footer {
    padding: 12px !important;
    font-size: 12px;
  }
}
</style>

