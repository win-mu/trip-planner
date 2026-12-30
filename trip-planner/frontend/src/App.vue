<template>
  <div class="app-shell">
    <!-- 左侧栏（桌面端）/ 顶栏（移动端） -->
    <aside class="app-sidebar">
      <div class="brand" @click="goHome">
        <span class="brand-mark">✦</span>
        <div class="brand-text">
          <strong>智能旅行助手</strong>
          <span>AI TRIP PLANNER</span>
        </div>
      </div>

      <nav class="side-groups">
        <div class="side-group">
          <div class="side-group-label">Workspace</div>
          <div class="side-nav-card">
            <router-link to="/" class="side-item" :class="{ active: route.path === '/' }">
              <span class="side-glyph">✈</span>
              <span class="side-label">新行程</span>
            </router-link>
            <router-link
              to="/history"
              class="side-item"
              :class="{ active: route.path === '/history' }"
            >
              <span class="side-glyph">◷</span>
              <span class="side-label">我的行程</span>
            </router-link>
          </div>
        </div>
        <a href="/portal" class="side-portal-link" aria-label="返回工作台" title="返回工作台">
          <span class="side-portal-arrow" aria-hidden="true">←</span>
          <span class="side-portal-label">返回工作台</span>
          <span class="side-portal-short" aria-hidden="true">工作台</span>
        </a>
      </nav>

      <div class="side-foot-card">
        <span class="side-foot-dot"></span>
        <div class="side-foot-text">
          <strong>本地存储</strong>
          <span>行程仅保存在当前设备浏览器，不上传服务器</span>
        </div>
      </div>

      <div class="side-copyright">© 2025 智能旅行助手 · HelloAgents</div>
    </aside>

    <!-- 主内容区 -->
    <main class="app-main">
      <router-view />
    </main>

    <!-- 手机端专属：马卡龙底部 App TabBar（≤768px 显示） -->
    <nav class="trip-mobile-tabbar" aria-label="手机端主导航">
      <router-link to="/" class="tm-tab" :class="{ active: route.path === '/' }">
        <span class="tm-icon" aria-hidden="true">✈</span>
        <span>新行程</span>
      </router-link>
      <router-link to="/history" class="tm-tab" :class="{ active: route.path === '/history' }">
        <span class="tm-icon" aria-hidden="true">◷</span>
        <span>我的行程</span>
      </router-link>
      <a href="/portal" class="tm-tab">
        <span class="tm-icon" aria-hidden="true">⌂</span>
        <span>工作台</span>
      </a>
    </nav>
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
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC',
    'Hiragino Sans GB', 'Microsoft YaHei', Roboto, 'Helvetica Neue', Arial, sans-serif;
  background: var(--bg);
  color: var(--text);
}

.app-shell {
  min-height: 100vh;
  background: transparent;
}

/* ============ 左侧栏 ============ */
.app-sidebar {
  position: fixed;
  top: 0;
  left: 0;
  bottom: 0;
  width: 264px;
  padding: 22px 16px 18px;
  background: rgba(255, 255, 255, 0.78);
  backdrop-filter: blur(14px);
  border-right: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 22px;
  overflow-y: auto;
  z-index: 100;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 4px 6px;
  cursor: pointer;
  user-select: none;
}

.brand-mark {
  width: 40px;
  height: 40px;
  border-radius: 13px;
  background: linear-gradient(135deg, #b9ecc9 0%, #c3b2ef 100%);
  color: #2c3a4a;
  display: grid;
  place-items: center;
  font-size: 20px;
  font-weight: 800;
  flex-shrink: 0;
  box-shadow: 0 6px 16px rgba(150, 120, 170, 0.18);
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
  min-width: 0;
}

.brand-text strong {
  font-size: 16px;
  font-weight: 700;
  color: var(--text);
  letter-spacing: 0.2px;
}

.brand-text span {
  font-size: 10px;
  letter-spacing: 0.14em;
  color: var(--faint);
  margin-top: 3px;
}

.side-groups {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.side-group-label {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--faint);
  padding: 0 8px;
  margin-bottom: 8px;
}

.side-nav-card {
  background: rgba(255, 255, 255, 0.72);
  border: 1px solid var(--line);
  border-radius: 18px;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.side-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 12px;
  color: var(--text-2);
  text-decoration: none;
  font-size: 14px;
  font-weight: 500;
  line-height: 1.3;
  transition: background 0.18s ease, color 0.18s ease;
  position: relative;
}

.side-glyph {
  width: 22px;
  text-align: center;
  font-size: 16px;
  color: var(--accent-text);
  flex-shrink: 0;
}

.side-item:hover {
  background: var(--card-3);
  color: var(--text);
}

.side-item.active {
  background: var(--accent-soft);
  color: var(--text);
  font-weight: 700;
}

.side-item.active::after {
  content: '';
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent-2);
  margin-left: auto;
  box-shadow: 0 0 0 4px rgba(134, 211, 160, 0.2);
}

.side-portal-link {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  border-radius: 12px;
  border: 1px solid transparent;
  color: var(--muted);
  text-decoration: none;
  font-size: 13px;
  font-weight: 500;
  line-height: 1.3;
  transition: background 0.18s ease, color 0.18s ease, border-color 0.18s ease;
}

.side-portal-link:hover {
  background: rgba(255, 255, 255, 0.72);
  border-color: var(--line);
  color: var(--text);
}

.side-portal-arrow {
  width: 22px;
  text-align: center;
  font-size: 14px;
  flex-shrink: 0;
}

.side-portal-short {
  display: none;
}

.side-foot-card {
  margin-top: auto;
  display: flex;
  gap: 10px;
  align-items: flex-start;
  padding: 14px;
  background: rgba(255, 255, 255, 0.72);
  border: 1px solid var(--line);
  border-radius: 16px;
}

.side-foot-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--accent-2);
  margin-top: 5px;
  flex-shrink: 0;
  box-shadow: 0 0 0 4px rgba(134, 211, 160, 0.2);
}

.side-foot-text {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.side-foot-text strong {
  font-size: 13px;
  color: var(--text);
}

.side-foot-text span {
  font-size: 11.5px;
  line-height: 1.55;
  color: var(--muted);
}

.side-copyright {
  font-size: 11px;
  color: var(--faint);
  text-align: center;
  line-height: 1.6;
}

/* ============ 主内容区 ============ */
.app-main {
  margin-left: 264px;
  min-height: 100vh;
  padding: 28px 32px 48px;
  background: transparent;
}

/* ============ 移动端：侧栏收成顶栏 ============ */
@media (max-width: 992px) {
  .app-sidebar {
    position: sticky;
    top: 0;
    left: auto;
    bottom: auto;
    width: 100%;
    height: auto;
    flex-direction: row;
    align-items: center;
    gap: 12px;
    padding: 10px 14px;
    border-right: none;
    border-bottom: 1px solid var(--line);
    overflow: visible;
  }

  .brand {
    padding: 0;
    gap: 8px;
    flex-shrink: 0;
  }

  .brand-mark {
    width: 32px;
    height: 32px;
    border-radius: 10px;
    font-size: 16px;
  }

  .brand-text strong {
    font-size: 14px;
  }

  .brand-text span {
    display: none;
  }

  .side-groups {
    flex-direction: row;
    align-items: center;
    gap: 6px;
    margin-left: auto;
    min-width: 0;
  }

  .side-portal-link {
    padding: 7px 10px;
    font-size: 12.5px;
    gap: 4px;
    border-radius: 10px;
    white-space: nowrap;
    flex-shrink: 0;
  }

  .side-portal-arrow {
    width: auto;
    font-size: 12.5px;
  }

  .side-group-label,
  .side-foot-card,
  .side-copyright {
    display: none;
  }

  .side-nav-card {
    flex-direction: row;
    padding: 4px;
    border-radius: 14px;
    gap: 2px;
  }

  .side-item {
    padding: 8px 12px;
    font-size: 13px;
    gap: 6px;
    border-radius: 10px;
    white-space: nowrap;
  }

  .side-glyph {
    width: auto;
    font-size: 13px;
  }

  .side-item.active::after {
    display: none;
  }

  .app-main {
    margin-left: 0;
    padding: 16px 12px 36px;
  }
}

@media (max-width: 768px) {
  .app-sidebar {
    padding: 9px 14px;
    background: rgba(255, 255, 255, 0.88);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
  }

  .side-nav-card {
    display: none;
  }

  .side-portal-link {
    padding: 7px 12px;
    border-radius: 999px;
    background: rgba(158, 223, 180, 0.22);
    border: 1px solid rgba(134, 211, 160, 0.45);
    color: var(--text);
    font-size: 12.5px;
    font-weight: 600;
    touch-action: manipulation;
  }

  .side-portal-label {
    display: none;
  }

  .side-portal-short {
    display: inline;
  }

  .app-main {
    margin-left: 0;
    padding: 14px 12px calc(84px + env(safe-area-inset-bottom));
  }

  .trip-mobile-tabbar {
    display: flex;
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 120;
    padding: 6px 10px calc(6px + env(safe-area-inset-bottom));
    gap: 6px;
    background: rgba(255, 255, 255, 0.92);
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    border-top: 1px solid var(--line);
    box-shadow: 0 -8px 28px rgba(44, 58, 74, 0.08);
  }

  .tm-tab {
    flex: 1;
    min-height: 48px;
    border-radius: 14px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 2px;
    font-size: 11.5px;
    font-weight: 600;
    color: var(--muted);
    text-decoration: none;
    touch-action: manipulation;
    transition: background 0.16s ease, color 0.16s ease, transform 0.12s ease;
  }

  .tm-icon {
    font-size: 17px;
    line-height: 1.1;
  }

  .tm-tab.active {
    background: var(--accent-soft);
    color: var(--text);
    box-shadow: inset 0 0 0 1px rgba(134, 211, 160, 0.45);
  }

  .tm-tab:active {
    transform: scale(0.96);
  }
}

@media (min-width: 769px) {
  .trip-mobile-tabbar {
    display: none;
  }
}
</style>
