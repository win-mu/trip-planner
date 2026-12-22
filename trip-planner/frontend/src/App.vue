<template>
  <div id="app">
    <a-layout style="min-height: 100vh">
      <a-layout-header class="app-header">
        <div class="header-inner">
          <div class="brand" @click="goHome">
            <span class="brand-full">🌍 智能旅行助手</span>
            <span class="brand-short">🌍 旅行助手</span>
          </div>
          <nav class="nav-links">
            <router-link to="/" class="nav-link" :class="{ active: route.path === '/' }">
              ✈️ 新行程
            </router-link>
            <router-link
              to="/history"
              class="nav-link"
              :class="{ active: route.path === '/history' }"
            >
              🕘 我的行程
            </router-link>
          </nav>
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
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()
const goHome = () => router.push('/')
</script>

<style>
#app {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial,
    'Noto Sans', sans-serif;
}

#app .app-header {
  background: #001529;
  padding: 0 50px;
  height: 64px;
  line-height: 64px;
}

.header-inner {
  max-width: 1400px;
  margin: 0 auto;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.brand {
  color: #fff;
  font-size: 22px;
  font-weight: bold;
  cursor: pointer;
  white-space: nowrap;
}

.brand-short {
  display: none;
}

.nav-links {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 100%;
}

.nav-link {
  color: rgba(255, 255, 255, 0.72);
  padding: 6px 14px;
  border-radius: 8px;
  font-size: 14px;
  line-height: 1.4;
  white-space: nowrap;
  text-decoration: none;
  transition: all 0.2s ease;
}

.nav-link:hover {
  color: #fff;
  background: rgba(255, 255, 255, 0.1);
}

.nav-link.active {
  color: #fff;
  background: rgba(255, 255, 255, 0.18);
  font-weight: 600;
}

/* 移动端适配：收窄框架内边距，避免横向滚动 */
@media (max-width: 768px) {
  #app .app-header {
    padding: 0 12px !important;
    height: 56px !important;
    line-height: 56px !important;
  }

  .brand {
    font-size: 16px !important;
  }

  .brand-full {
    display: none;
  }

  .brand-short {
    display: inline;
  }

  .nav-links {
    gap: 4px;
  }

  .nav-link {
    padding: 4px 8px;
    font-size: 13px;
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
