<template>
  <div class="result-container">
    <!-- 页面头部 -->
    <div class="page-header">
      <a-button class="back-button" size="large" @click="goBack">
        ← 返回首页
      </a-button>
      <a-space size="middle">
        <a-button v-if="!editMode" @click="toggleEditMode" type="default">
          ✏️ 编辑行程
        </a-button>
        <a-button v-else @click="saveChanges" type="primary">
          💾 保存修改
        </a-button>
        <a-button v-if="editMode" @click="cancelEdit" type="default">
          ❌ 取消编辑
        </a-button>

        <a-button v-if="!editMode && tripPlan" @click="handleSaveCloud" :loading="savingCloud" type="default">
          ☁️ 云端保存
        </a-button>

        <!-- 导出按钮 -->
        <a-dropdown v-if="!editMode">
          <template #overlay>
            <a-menu>
              <a-menu-item key="image" @click="exportAsImage">
                📷 导出为图片
              </a-menu-item>
              <a-menu-item key="pdf" @click="exportAsPDF">
                📄 导出为PDF
              </a-menu-item>
              <a-menu-item key="ics" @click="exportAsIcs">
                📅 导出为日历 (.ics)
              </a-menu-item>
              <a-menu-item key="md" @click="exportAsMarkdown">
                📝 导出为 Markdown
              </a-menu-item>
            </a-menu>
          </template>
          <a-button type="default">
            📥 导出行程 <DownOutlined />
          </a-button>
        </a-dropdown>
      </a-space>
    </div>

    <!-- 多版本修订区：不满意可生成第2~5版 -->
    <div v-if="tripPlan && !editMode" class="revision-bar">
      <div class="revision-head">
        <span class="revision-title">🔄 行程版本</span>
        <div class="version-tabs">
          <span
            v-for="n in versionList"
            :key="n"
            class="version-tab"
            :class="{ active: currentVersion === n }"
            @click="switchVersion(n)"
          >第{{ n }}版</span>
          <span v-if="versionList.length < MAX_VERSION" class="version-tab pending">
            第{{ versionList.length + 1 }}版待生成
          </span>
        </div>
      </div>
      <div class="feedback-row">
        <a-textarea
          v-model="feedbackText"
          class="feedback-input"
          :rows="2"
          :disabled="regenerating || versionList.length >= MAX_VERSION"
          :placeholder="versionList.length >= MAX_VERSION
            ? '已达到 5 版上限，可点上方版本标签切换查看或导出'
            : '哪里不满意？例如：景点太赶想轻松点 / 多安排美食 / 预算压低一些 / 换掉某个景点…'"
        />
        <a-button
          type="primary"
          class="regen-btn"
          :loading="regenerating"
          :disabled="versionList.length >= MAX_VERSION"
          @click="regenerate"
        >
          {{ versionList.length >= MAX_VERSION ? '已达5版上限' : `生成第${versionList.length + 1}版` }}
        </a-button>
      </div>
      <p v-if="versionFeedbacks[currentVersion]" class="feedback-history">
        本版修改要求：{{ versionFeedbacks[currentVersion] }}
      </p>
    </div>

    <!-- 保存与同步说明 -->
    <div v-if="tripPlan && !fromHistory" class="local-save-note">
      💾 未确认前记录仅本次登录有效；点页面下方「确认行程」后可保存到本地，并可在「我的行程」一键「☁️ 存云端」实现跨设备同步与只读分享
    </div>
    <div v-else-if="tripPlan && fromHistory" class="local-save-note from-history-note">
      🗂️ 正在查看「我的行程」中保存的历史记录；如需管理或新建，可前往<b>我的行程</b>或<b>新行程</b>
    </div>

    <div v-if="tripPlan" class="content-wrapper">
      <!-- 顶部分页切换：合并为 行程 / 预算·地图·天气 两页 -->
      <nav class="trip-nav">
        <div class="trip-tabs" role="tablist">
          <button
            type="button"
            class="trip-tab"
            :class="{ active: activePage === 'itinerary' }"
            role="tab"
            :aria-selected="activePage === 'itinerary'"
            @click="switchPage('itinerary')"
          >
            📅 行程
          </button>
          <button
            type="button"
            class="trip-tab"
            :class="{ active: activePage === 'info' }"
            role="tab"
            :aria-selected="activePage === 'info'"
            @click="switchPage('info')"
          >
            💰 预算 · 📍 地图 · 🌤️ 天气
          </button>
        </div>
      </nav>

      <!-- 主内容区 -->
      <div class="main-content">
        <!-- 分页一：行程（行程概览 + 每日行程） -->
        <div v-show="activePage === 'itinerary'" class="page-pane">
            <!-- 行程概览 -->
            <a-card id="overview" :title="`${tripPlan.city}旅行计划`" :bordered="false" class="overview-card">
              <div class="overview-content">
                <div class="info-item">
                  <span class="info-label">📅 日期:</span>
                  <span class="info-value">{{ formatDate(tripPlan.start_date) }} 至 {{ formatDate(tripPlan.end_date) }}</span>
                </div>
                <div class="info-item">
                  <span class="info-label">💡 建议:</span>
                  <span class="info-value">{{ tripPlan.overall_suggestions }}</span>
                </div>
              </div>
            </a-card>

        <!-- 每日行程:可折叠 -->
        <a-card title="📅 每日行程" :bordered="false" class="days-card">
          <a-collapse v-model:activeKey="activeDays" accordion>
            <a-collapse-panel
              v-for="(day, index) in tripPlan.days"
              :key="index"
              :id="`day-${index}`"
            >
              <template #header>
                <div class="day-header">
                  <span class="day-title">第{{ day.day_index + 1 }}天</span>
                  <span class="day-date">{{ formatDate(day.date) }}</span>
                </div>
              </template>

              <!-- 行程基本信息 -->
              <div class="day-info">
                <div class="info-row">
                  <span class="label">📝 行程描述:</span>
                  <span class="value">{{ day.description }}</span>
                </div>
                <div class="info-row">
                  <span class="label">🚗 交通方式:</span>
                  <span class="value">{{ day.transportation }}</span>
                </div>
                <div class="info-row">
                  <span class="label">🏨 住宿:</span>
                  <span class="value">{{ day.accommodation }}</span>
                </div>
                <div v-if="!editMode" class="info-row" style="margin-top: 8px">
                  <a-button size="small" :loading="patchingDay === day.day_index" @click="handlePatchDay(day.day_index)">
                    ✨ 仅局部修改第{{ day.day_index + 1 }}天
                  </a-button>
                </div>
              </div>

              <!-- 景点安排 -->
              <a-divider orientation="left">🎯 景点安排</a-divider>
              <a-list
                :data-source="day.attractions"
                :grid="{ gutter: 16, column: isMobile ? 1 : 2 }"
              >
                <template #renderItem="{ item, index }">
                  <a-list-item>
                    <a-card :title="item.name" size="small" class="attraction-card">
                      <!-- 编辑模式下的操作按钮 -->
                      <template #extra v-if="editMode">
                        <a-space>
                          <a-button
                            size="small"
                            @click="moveAttraction(day.day_index, index, 'up')"
                            :disabled="index === 0"
                          >
                            ↑
                          </a-button>
                          <a-button
                            size="small"
                            @click="moveAttraction(day.day_index, index, 'down')"
                            :disabled="index === day.attractions.length - 1"
                          >
                            ↓
                          </a-button>
                          <a-button
                            size="small"
                            danger
                            @click="deleteAttraction(day.day_index, index)"
                          >
                            🗑️
                          </a-button>
                        </a-space>
                      </template>

                      <!-- 景点图片 -->
                      <div class="attraction-image-wrapper">
                        <img
                          :src="getAttractionImage(item, index)"
                          :alt="item.name"
                          class="attraction-image"
                          @error="handleImageError"
                        />
                        <div class="attraction-badge">
                          <span class="badge-number">{{ index + 1 }}</span>
                        </div>
                        <div class="ticket-tag" :class="`ticket-${getTicketStatus(item)}`">
                          {{ getTicketLabel(item) }}
                          <span v-if="getTicketStatus(item) === 'paid' && item.ticket_price" class="ticket-price">
                            ¥{{ item.ticket_price }}
                          </span>
                        </div>
                      </div>

                      <!-- 编辑模式下可编辑的字段 -->
                      <div v-if="editMode">
                        <p><strong>地址:</strong></p>
                        <a-input v-model:value="item.address" size="small" style="margin-bottom: 8px" />

                        <p><strong>游览时长(分钟):</strong></p>
                        <a-input-number v-model:value="item.visit_duration" :min="10" :max="480" size="small" style="width: 100%; margin-bottom: 8px" />

                        <p><strong>描述:</strong></p>
                        <a-textarea v-model:value="item.description" :rows="2" size="small" style="margin-bottom: 8px" />
                      </div>

                      <!-- 查看模式 -->
                      <div v-else>
                        <p><strong>地址:</strong> {{ item.address }}</p>
                        <p><strong>游览时长:</strong> {{ item.visit_duration }}分钟</p>
                        <p><strong>描述:</strong> {{ item.description }}</p>
                        <p v-if="item.rating"><strong>评分:</strong> {{ item.rating }}⭐</p>
                        <p v-if="item.location?.longitude && item.location?.latitude">
                          <a :href="buildAmapNavUrl(item.name, item.location.longitude, item.location.latitude)" target="_blank" rel="noopener noreferrer">
                            🧭 高德地图一键导航
                          </a>
                        </p>
                      </div>
                    </a-card>
                  </a-list-item>
                </template>
              </a-list>

              <!-- 当日路线（高德真实路线规划） -->
              <div v-if="dayLegs(day.day_index).length" class="day-route-line">
                <span class="day-route-title">🚏 当日路线</span>
                <span v-for="(leg, i) in dayLegs(day.day_index)" :key="leg.key" class="day-route-leg">
                  {{ i + 1 }} → {{ i + 2 }} {{ leg.description }}
                </span>
              </div>

              <!-- 酒店推荐 -->
              <a-divider v-if="day.hotel" orientation="left">🏨 住宿推荐</a-divider>
              <a-card v-if="day.hotel" size="small" class="hotel-card">
                <template #title>
                  <span class="hotel-title">{{ day.hotel.name }}</span>
                </template>
                <a-descriptions :column="2" size="small">
                  <a-descriptions-item label="地址">{{ day.hotel.address }}</a-descriptions-item>
                  <a-descriptions-item label="类型">{{ day.hotel.type }}</a-descriptions-item>
                  <a-descriptions-item label="价格范围">{{ day.hotel.price_range }}</a-descriptions-item>
                  <a-descriptions-item label="评分">{{ day.hotel.rating }}⭐</a-descriptions-item>
                  <a-descriptions-item label="距离" :span="2">{{ day.hotel.distance }}</a-descriptions-item>
                </a-descriptions>
              </a-card>

              <!-- 餐饮安排 -->
              <a-divider orientation="left">🍽️ 餐饮安排</a-divider>
              <a-descriptions :column="1" bordered size="small">
                <a-descriptions-item
                  v-for="meal in day.meals"
                  :key="meal.type"
                  :label="getMealLabel(meal.type)"
                >
                  {{ meal.name }}
                  <span v-if="meal.description"> - {{ meal.description }}</span>
                </a-descriptions-item>
              </a-descriptions>
            </a-collapse-panel>
          </a-collapse>
        </a-card>
        </div>

        <!-- 分页二：预算 · 地图 · 天气 -->
        <div v-show="activePage === 'info'" class="page-pane">
          <div class="top-info-section">
            <div class="left-info">
            <!-- 预算明细 -->
            <a-card id="budget" v-if="tripPlan.budget" title="💰 预算明细" :bordered="false" class="budget-card">
              <div class="budget-grid">
                <div class="budget-item">
                  <div class="budget-label">景点门票</div>
                  <div class="budget-value">¥{{ tripPlan.budget.total_attractions }}</div>
                </div>
                <div class="budget-item">
                  <div class="budget-label">酒店住宿</div>
                  <div class="budget-value">¥{{ tripPlan.budget.total_hotels }}</div>
                </div>
                <div class="budget-item">
                  <div class="budget-label">餐饮费用</div>
                  <div class="budget-value">¥{{ tripPlan.budget.total_meals }}</div>
                </div>
                <div class="budget-item">
                  <div class="budget-label">交通费用</div>
                  <div class="budget-value">¥{{ tripPlan.budget.total_transportation }}</div>
                </div>
              </div>
              <div class="budget-total">
                <span class="total-label">预估总费用</span>
                <span class="total-value">¥{{ tripPlan.budget.total }}</span>
              </div>
              <div v-if="tripPlan.budget.per_person_cost || tripPlan.budget.price_type" class="budget-foot">
                <span v-if="tripPlan.budget.per_person_cost" class="budget-per-person">
                  👤 人均约 <b>¥{{ tripPlan.budget.per_person_cost }}</b>
                </span>
                <span v-if="tripPlan.budget.price_type" class="budget-price-type">
                  💱 {{ tripPlan.budget.price_type }}计价
                </span>
              </div>
              <div
                v-if="(tripPlan.budget as any).breakdown_note"
                style="margin-top:10px;padding:8px 10px;border-radius:8px;background:rgba(16,185,129,0.08);font-size:12px;color:#475569;line-height:1.5;"
              >
                📋 {{ (tripPlan.budget as any).breakdown_note }}
              </div>
            </a-card>
            </div>

          <!-- 右侧:地图 -->
          <div class="right-map">
            <a-card id="map" title="📍 景点地图" :bordered="false" class="map-card">
              <div class="map-wrap">
                <div id="amap-container" style="width: 100%; height: 100%"></div>
                <div v-if="routesLoading || routeSummaryLines.length" class="map-route-panel">
                  <div class="map-route-title">
                    🚏 当日路线{{ routesLoading ? '（规划中…）' : '' }}
                  </div>
                  <div v-for="line in routeSummaryLines" :key="line.dayIndex" class="map-route-line">
                    <span class="map-route-day">第{{ line.dayIndex + 1 }}天</span>
                    <span>{{ line.description }}</span>
                  </div>
                </div>
              </div>
            </a-card>
          </div>
        </div>

        <a-card id="weather" v-if="tripPlan.weather_info && tripPlan.weather_info.length > 0" title="🌤️ 天气信息" :bordered="false" class="weather-section-card">
        <a-list
          :data-source="tripPlan.weather_info"
          :grid="{ gutter: isMobile ? 8 : 16, column: isMobile ? 2 : 3 }"
        >
          <template #renderItem="{ item }">
            <a-list-item>
              <a-card size="small" class="weather-card">
                <div class="weather-date">{{ formatDate(item.date) }}</div>
                <div class="weather-info-row">
                  <span class="weather-icon">☀️</span>
                  <div>
                    <div class="weather-label">白天</div>
                    <div class="weather-value">{{ item.day_weather }} {{ item.day_temp }}°C</div>
                  </div>
                </div>
                <div class="weather-info-row">
                  <span class="weather-icon">🌙</span>
                  <div>
                    <div class="weather-label">夜间</div>
                    <div class="weather-value">{{ item.night_weather }} {{ item.night_temp }}°C</div>
                  </div>
                </div>
                <div class="weather-wind">
                  💨 {{ item.wind_direction }} {{ item.wind_power }}
                </div>
              </a-card>
            </a-list-item>
          </template>
        </a-list>
        </a-card>
        </div>

        <!-- 确认行程（仅新生成的行程显示；从「我的行程」历史记录打开时不显示） -->
        <div v-if="!editMode && !fromHistory" class="confirm-section">
          <div class="confirm-info">
            <div class="confirm-title">对这次行程满意吗？</div>
            <p class="confirm-desc">
              点「确认行程」后可选择下载到本地并保存历史记录，或仅保留本次登录的历史记录；未确认前，本网站记录仅本次登入。
            </p>
            <p v-if="confirmState === 'saved'" class="confirm-state saved">
              ✅ 已下载存档并保存到「我的行程」，下次登录仍可查看
            </p>
            <p v-else-if="confirmState === 'session'" class="confirm-state session">
              🗂️ 已仅保留本次登录的历史记录（关闭页面或退出后清除）
            </p>
          </div>
          <a-button type="primary" size="large" class="confirm-btn" @click="openConfirm">
            ✅ 确认行程
          </a-button>
        </div>
      </div>
    </div>

    <a-empty v-else description="没有找到旅行计划数据">
      <template #image>
        <div style="font-size: 80px;">🗺️</div>
      </template>
      <template #description>
        <span style="color: #999;">暂无旅行计划数据,请先创建行程</span>
      </template>
      <a-button type="primary" @click="goBack">返回首页创建行程</a-button>
    </a-empty>

    <!-- 确认行程弹窗 -->
    <a-modal
      v-model:open="confirmVisible"
      title="确认行程"
      :footer="null"
      :mask-closable="!confirming"
      :closable="!confirming"
      width="620px"
      centered
    >
      <div class="trip-confirm-modal">
        <p class="trip-confirm-tip">请选择保存方式：</p>
        <div
          class="trip-confirm-option"
          :class="{ disabled: confirming }"
          @click="confirmDownloadAndSave"
        >
          <div class="trip-confirm-opt-title">⬇️ 下载到本地并保存历史记录</div>
          <div class="trip-confirm-opt-desc">
            下载 <code>.triphist.json</code> 历史存档（含全部版本）和行程单（图片 + PDF），并保存到「我的行程」，下次登录仍可查看。
          </div>
        </div>
        <div
          class="trip-confirm-option"
          :class="{ disabled: confirming }"
          @click="confirmSessionOnly"
        >
          <div class="trip-confirm-opt-title">🗂️ 仅保留历史记录</div>
          <div class="trip-confirm-opt-desc">
            不下载文件，只在本网站保留本次登录期间的记录；* 本网站记录仅本次登入，关闭页面或退出后清除。
          </div>
        </div>
        <p v-if="confirming" class="trip-confirm-loading">⏳ 正在生成下载文件并保存，请稍候…</p>
      </div>
    </a-modal>

    <!-- 回到顶部按钮 -->
    <a-back-top :visibility-height="300">
      <div class="back-top-button">
        ↑
      </div>
    </a-back-top>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import { DownOutlined } from '@ant-design/icons-vue'
import AMapLoader from '@amap/amap-jsapi-loader'
import html2canvas from 'html2canvas'
import jsPDF from 'jspdf'
import type { TripPlan, TripFormData, Attraction } from '@/types'
import {
  generateTripPlan,
  planRoute,
  patchTripDay,
  exportTripFile,
  saveCloudTrip,
  buildAmapNavUrl,
  type RoutePlan
} from '@/services/api'
import { getTicketStatus, reconcileTicketInfo } from '@/utils/ticket'
import { saveFile, saveFiles } from '@/utils/download'
import {
  generateTripId,
  saveTripHistory,
  saveSessionHistory,
  buildHistoryFile,
  buildTripTitle,
  type TripHistoryRecord
} from '@/services/history'

const router = useRouter()
const tripPlan = ref<TripPlan | null>(null)
const editMode = ref(false)
const originalPlan = ref<TripPlan | null>(null)
const attractionPhotos = ref<Record<string, string>>({})
type ResultPage = 'itinerary' | 'info'
const activePage = ref<ResultPage>('itinerary') // 分页：行程 / 预算·地图·天气
const activeDays = ref<number[]>([0]) // 默认展开第一天
let map: any = null
const isMobile = ref(false)

// ============ 真实路线（高德路线规划） ============
type DayRouteSummary = {
  distance: number
  duration: number
  legs: number
  routeType: string
  description: string
}
type LegRoute = {
  distance: number
  duration: number
  routeType: string
  description: string
}
const dayRouteSummaries = ref<Record<number, DayRouteSummary>>({})
const legRoutes = ref<Record<string, LegRoute>>({})
const routesLoading = ref(false)
let routeDrawToken = 0
const routeCache = new Map<string, RoutePlan>()
const ROUTE_TYPE_LABEL: Record<string, string> = {
  walking: '步行',
  driving: '驾车',
  transit: '公交/地铁'
}

/** 当天路线类型：按行程交通方式映射（步行 / 自驾 / 公共交通） */
const routeTypeForDay = (dayIndex: number): string => {
  const t = (tripPlan.value?.days?.[dayIndex]?.transportation
    || tripRequest.value?.transportation
    || '').toString()
  if (t.includes('步行')) return 'walking'
  if (t.includes('自驾') || t.includes('驾车')) return 'driving'
  return 'transit'
}

/** 某天各路段（景点 i → i+1）的路线描述，按顺序返回 */
const dayLegs = (dayIndex: number): { key: string; description: string }[] => {
  const legs: { seq: number; key: string; description: string }[] = []
  Object.keys(legRoutes.value).forEach((key) => {
    const [d, i] = key.split(':').map(Number)
    if (d === dayIndex) {
      legs.push({ seq: i, key, description: legRoutes.value[key].description })
    }
  })
  return legs.sort((a, b) => a.seq - b.seq)
}

/** 地图上叠加的当日路线摘要行 */
const routeSummaryLines = computed(() =>
  Object.keys(dayRouteSummaries.value)
    .map(Number)
    .sort((a, b) => a - b)
    .map((dayIndex) => ({
      dayIndex,
      description: dayRouteSummaries.value[dayIndex].description
    }))
)

const updateViewport = () => {
  isMobile.value = window.innerWidth <= 768
}

// ============ 景点收费标签 ============
// 收费 / 不收费 / 含收费（景点内部分区域或项目收费）
const TICKET_LABELS: Record<string, string> = {
  paid: '收费',
  free: '不收费',
  partial: '含收费'
}

const getTicketLabel = (item: Attraction): string => TICKET_LABELS[getTicketStatus(item)]

// ===== 多版本修订（最多5版）=====
const MAX_VERSION = 5
const versions = ref<Record<number, TripPlan>>({})
const currentVersion = ref(1)
const feedbackText = ref('')
const regenerating = ref(false)
const tripRequest = ref<TripFormData | null>(null)
const versionFeedbacks = ref<Record<number, string>>({})  // 每版对应的修改要求
const versionTimes = ref<Record<number, string>>({})  // 每版的生成时间
const tripId = ref('')  // 本地历史记录 id（同一趟行程不变）
const versionList = computed(() =>
  Object.keys(versions.value).map(Number).sort((a, b) => a - b)
)

// 构建当前行程（含全部版本）的历史记录对象；同一 tripId 始终对应同一条记录
const buildHistoryRecord = (): TripHistoryRecord | null => {
  if (!tripPlan.value || !versionList.value.length) return null
  if (!tripId.value) {
    tripId.value = sessionStorage.getItem('tripId') || generateTripId()
    sessionStorage.setItem('tripId', tripId.value)
  }
  const now = new Date().toISOString()
  const times = { ...versionTimes.value }
  for (const n of versionList.value) {
    if (!times[n]) times[n] = now
  }
  return {
    id: tripId.value,
    title: buildTripTitle(tripRequest.value, tripPlan.value),
    request: tripRequest.value ? JSON.parse(JSON.stringify(tripRequest.value)) : null,
    versions: versionList.value.map((no) => ({
      no,
      plan: JSON.parse(JSON.stringify(versions.value[no])),
      feedback: versionFeedbacks.value[no] || '',
      createdAt: times[no]
    })),
    currentVersion: currentVersion.value,
    createdAt: times[1] || now,
    updatedAt: now
  }
}

// ===== 确认行程：生成后先不写入持久历史，由用户确认选择处理方式 =====
type ConfirmState = '' | 'saved' | 'session'
const confirmVisible = ref(false)
const confirming = ref(false)
const confirmState = ref<ConfirmState>('')
// 是否从「我的行程」历史记录打开（此时不显示「确认行程」，行程已保存）
const fromHistory = ref(false)

const openConfirm = () => {
  confirmVisible.value = true
}

const safeFileName = (s: string) =>
  (s || '行程').replace(/[\\/:*?"<>|\s·]+/g, '_').slice(0, 60)

// 选项一：下载到本地（历史存档 + 图片 + PDF）并保存历史记录（持久，下次登录仍可见）
const confirmDownloadAndSave = async () => {
  if (confirming.value) return
  const record = buildHistoryRecord()
  if (!record) {
    message.error('行程数据为空，无法保存')
    return
  }
  confirming.value = true
  try {
    // 1) 保存到本设备历史（IndexedDB）
    await saveTripHistory(record)
    // 2) 一次性准备好三个文件（存档 JSON + 行程图片 + PDF），手机只弹一次分享面板
    message.loading({ content: '正在准备行程文件...', key: 'export', duration: 0 })
    const canvas = await renderExportCanvas()
    const pngBlob = await canvasToPngBlob(canvas)
    const pdfBlob = canvasToPdfBlob(canvas)
    const jsonBlob = new Blob([JSON.stringify(buildHistoryFile([record]), null, 2)], {
      type: 'application/json;charset=utf-8'
    })
    const ts = new Date().getTime()
    const city = tripPlan.value?.city || '行程'
    const saved = await saveFiles(
      [
        { blob: jsonBlob, filename: `${safeFileName(record.title)}.triphist.json` },
        { blob: pngBlob, filename: `旅行计划_${city}_${ts}.png` },
        { blob: pdfBlob, filename: `旅行计划_${city}_${ts}.pdf` }
      ],
      record.title || '行程单'
    )
    confirmState.value = 'saved'
    confirmVisible.value = false
    message.success({
      content:
        saved === 'shared'
          ? '请在分享面板中选择保存位置；已保存到「我的行程」'
          : '已下载历史存档与行程单，并保存到「我的行程」',
      key: 'export'
    })
    // 确认完成后跳转到「我的行程」页面
    router.push('/history')
  } catch (e: any) {
    console.error('确认行程失败:', e)
    message.error('保存或下载失败：' + (e?.message || '请重试'))
  } finally {
    confirming.value = false
  }
}

// 选项二：仅保留历史记录（本次登录有效，不下载、不写入持久历史）
const confirmSessionOnly = () => {
  const record = buildHistoryRecord()
  if (!record) {
    message.error('行程数据为空，无法保留')
    return
  }
  saveSessionHistory(record)
  confirmState.value = 'session'
  confirmVisible.value = false
  message.success('已仅保留本次登录的历史记录（关闭页面或退出后清除）')
  // 选择后跳转到「我的行程」页面
  router.push('/history')
}

onMounted(async () => {
  updateViewport()
  window.addEventListener('resize', updateViewport)
  fromHistory.value = sessionStorage.getItem('tripFromHistory') === '1'
  const data = sessionStorage.getItem('tripPlan')
  if (data) {
    tripPlan.value = JSON.parse(data)
    // 恢复版本记录（没有则只有第1版）
    const vs = sessionStorage.getItem('tripVersions')
    versions.value = vs ? JSON.parse(vs) : { 1: JSON.parse(data) }
    // 兼容旧版历史记录：用预算门票明细补齐收费标签，保证标签与门票预算一致
    Object.keys(versions.value).forEach((k) => {
      versions.value[Number(k)] = reconcileTicketInfo(versions.value[Number(k)])
    })
    const req = sessionStorage.getItem('tripRequest')
    if (req) tripRequest.value = JSON.parse(req)
    const fb = sessionStorage.getItem('tripVersionFeedbacks')
    if (fb) versionFeedbacks.value = JSON.parse(fb)
    const vt = sessionStorage.getItem('tripVersionTimes')
    if (vt) versionTimes.value = JSON.parse(vt)
    const savedId = sessionStorage.getItem('tripId')
    if (savedId) tripId.value = savedId
    else {
      tripId.value = generateTripId()
      sessionStorage.setItem('tripId', tripId.value)
    }
    // 恢复上次查看的版本（从历史页打开某版时生效），否则显示最新一版
    const savedCur = Number(sessionStorage.getItem('tripVersionCurrent') || 0)
    const maxNo = Math.max(...Object.keys(versions.value).map(Number))
    currentVersion.value = savedCur && versions.value[savedCur] ? savedCur : maxNo
    if (versions.value[currentVersion.value]) {
      tripPlan.value = reconcileTicketInfo(JSON.parse(JSON.stringify(versions.value[currentVersion.value])))
    }
    // 等待DOM渲染完成后：地图在「预算·地图·天气」分页可见时再初始化
    await nextTick()
    if (activePage.value === 'info') await initMap()
    loadAttractionPhotos()
  }
})

onUnmounted(() => {
  window.removeEventListener('resize', updateViewport)
})

const persistVersions = () => {
  sessionStorage.setItem('tripVersions', JSON.stringify(versions.value))
  sessionStorage.setItem('tripVersionFeedbacks', JSON.stringify(versionFeedbacks.value))
  sessionStorage.setItem('tripVersionTimes', JSON.stringify(versionTimes.value))
  sessionStorage.setItem('tripVersionCurrent', String(currentVersion.value))
  if (tripPlan.value) {
    sessionStorage.setItem('tripPlan', JSON.stringify(tripPlan.value))
  }
}

// 切换查看某一页版本
const switchVersion = async (n: number) => {
  if (n === currentVersion.value || !versions.value[n]) return
  currentVersion.value = n
  tripPlan.value = reconcileTicketInfo(JSON.parse(JSON.stringify(versions.value[n])))
  persistVersions()
  await nextTick()
  await refreshMap()
  loadAttractionPhotos()
}

// 带着反馈重新生成下一版
const regenerate = async () => {
  const fb = feedbackText.value.trim()
  if (!fb) {
    message.warning('请先填写不满意的点，再生成下一版')
    return
  }
  if (versionList.value.length >= MAX_VERSION) {
    message.info('最多只能生成 5 版')
    return
  }
  if (!tripRequest.value) {
    message.error('原始请求已丢失，请返回首页重新生成')
    return
  }

  regenerating.value = true
  try {
    const requestData: TripFormData = { ...tripRequest.value, feedback: fb }
    const response = await generateTripPlan(requestData)
    if (response.success && response.data) {
      const next = versionList.value.length + 1
      versions.value[next] = reconcileTicketInfo(response.data)
      versionFeedbacks.value[next] = fb
      currentVersion.value = next
      versionTimes.value[next] = new Date().toISOString()
      tripPlan.value = reconcileTicketInfo(JSON.parse(JSON.stringify(response.data)))
      feedbackText.value = ''
      persistVersions()
      confirmState.value = ''
      message.success(`第 ${next} 版生成成功！确认满意后请点下方「确认行程」保存或下载`)
      await nextTick()
      await refreshMap()
      loadAttractionPhotos()
    } else {
      message.error(response.message || '生成失败')
    }
  } catch (error: any) {
    message.error(error.message || '生成失败，请稍后重试')
  } finally {
    regenerating.value = false
  }
}

const goBack = () => {
  router.push('/')
}

// 分页切换：行程 / 预算·地图·天气（不再做页内下滑跳转）
const switchPage = async (page: ResultPage) => {
  if (activePage.value === page) return
  activePage.value = page
  window.scrollTo({ top: 0 })
  if (page === 'info') {
    await nextTick()
    if (map) map.resize?.()
    else await initMap()
  }
}

// 数据变化后刷新地图：只有当前处于「预算·地图·天气」分页时才立即重建
const refreshMap = async () => {
  routeDrawToken++
  dayRouteSummaries.value = {}
  legRoutes.value = {}
  routesLoading.value = false
  if (map) {
    map.destroy()
    map = null
  }
  if (activePage.value === 'info') await initMap()
}

// 导出前确保地图已初始化（未打开过地图分页时临时切过去初始化再切回）
const ensureMapForExport = async () => {
  if (map) return
  const prev = activePage.value
  activePage.value = 'info'
  await nextTick()
  await initMap(true)
  activePage.value = prev
  await nextTick()
}

// 切换编辑模式
const toggleEditMode = () => {
  editMode.value = true
  // 保存原始数据用于取消编辑
  originalPlan.value = JSON.parse(JSON.stringify(tripPlan.value))
  message.info('进入编辑模式')
}

// 保存修改
const saveChanges = () => {
  editMode.value = false
  // 写回当前版本并同步到 sessionStorage（未确认前只保留本次登录）
  if (tripPlan.value) {
    versions.value[currentVersion.value] = JSON.parse(JSON.stringify(tripPlan.value))
    persistVersions()
    confirmState.value = ''
  }
  message.success('修改已保存')

  // 重新初始化地图以反映更改（若地图分页当前可见）
  nextTick(() => {
    refreshMap()
  })
}

// 取消编辑
const cancelEdit = () => {
  if (originalPlan.value) {
    tripPlan.value = JSON.parse(JSON.stringify(originalPlan.value))
  }
  editMode.value = false
  message.info('已取消编辑')
}

// 删除景点
const deleteAttraction = (dayIndex: number, attrIndex: number) => {
  if (!tripPlan.value) return

  const day = tripPlan.value.days[dayIndex]
  if (day.attractions.length <= 1) {
    message.warning('每天至少需要保留一个景点')
    return
  }

  day.attractions.splice(attrIndex, 1)
  message.success('景点已删除')
}

// 移动景点顺序
const moveAttraction = (dayIndex: number, attrIndex: number, direction: 'up' | 'down') => {
  if (!tripPlan.value) return

  const day = tripPlan.value.days[dayIndex]
  const attractions = day.attractions

  if (direction === 'up' && attrIndex > 0) {
    [attractions[attrIndex], attractions[attrIndex - 1]] = [attractions[attrIndex - 1], attractions[attrIndex]]
  } else if (direction === 'down' && attrIndex < attractions.length - 1) {
    [attractions[attrIndex], attractions[attrIndex + 1]] = [attractions[attrIndex + 1], attractions[attrIndex]]
  }
}

const getMealLabel = (type: string): string => {
  const labels: Record<string, string> = {
    breakfast: '早餐',
    lunch: '午餐',
    dinner: '晚餐',
    snack: '小吃'
  }
  return labels[type] || type
}

// 日期格式化: 2025-06-01 -> 6月1日
const formatDate = (dateStr: string): string => {
  if (!dateStr) return ''
  const parts = dateStr.split('-')
  if (parts.length === 3) {
    const month = parseInt(parts[1], 10)
    const day = parseInt(parts[2], 10)
    return `${month}月${day}日`
  }
  return dateStr
}

// 加载所有景点图片
const loadAttractionPhotos = async () => {
  if (!tripPlan.value) return

  const promises: Promise<void>[] = []

  tripPlan.value.days.forEach(day => {
    day.attractions.forEach(attraction => {
      const token = localStorage.getItem('nl2sql_token') || ''
      const promise = fetch(`/trip/api/poi/photo?name=${encodeURIComponent(attraction.name)}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      })
        .then(res => res.json())
        .then(data => {
          if (data.success && data.data.photo_url) {
            attractionPhotos.value[attraction.name] = data.data.photo_url
          }
        })
        .catch(err => {
          console.error(`获取${attraction.name}图片失败:`, err)
        })

      promises.push(promise)
    })
  })

  await Promise.all(promises)
}

// 获取景点图片
const getAttractionImage = (item: any, index: number): string => {
  // 优先使用后端返回的高德图片
  if (item.image_url) {
    return item.image_url
  }

  // 其次使用已加载的Unsplash图片
  if (attractionPhotos.value[item.name]) {
    return attractionPhotos.value[item.name]
  }

  // 返回一个纯色占位图(避免跨域问题)
  const colors = [
    { start: '#667eea', end: '#764ba2' },
    { start: '#f093fb', end: '#f5576c' },
    { start: '#4facfe', end: '#00f2fe' },
    { start: '#43e97b', end: '#38f9d7' },
    { start: '#fa709a', end: '#fee140' }
  ]
  const colorIndex = index % colors.length
  const { start, end } = colors[colorIndex]

  // 使用base64编码避免中文问题
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300">
    <defs>
      <linearGradient id="grad${index}" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" style="stop-color:${start};stop-opacity:1" />
        <stop offset="100%" style="stop-color:${end};stop-opacity:1" />
      </linearGradient>
    </defs>
    <rect width="400" height="300" fill="url(#grad${index})"/>
    <text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" font-family="sans-serif" font-size="24" font-weight="bold" fill="white">${item.name}</text>
  </svg>`

  return `data:image/svg+xml;base64,${btoa(unescape(encodeURIComponent(svg)))}`
}

// 图片加载失败时的处理
const handleImageError = (event: Event) => {
  const img = event.target as HTMLImageElement
  // 使用灰色占位图
  img.src = 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="400" height="300"%3E%3Crect width="400" height="300" fill="%23f0f0f0"/%3E%3Ctext x="50%25" y="50%25" dominant-baseline="middle" text-anchor="middle" font-family="sans-serif" font-size="18" fill="%23999"%3E图片加载失败%3C/text%3E%3C/svg%3E'
}



// ===== 导出共享：把行程内容渲染成一张大图 Canvas（图片/PDF 共用） =====
const renderExportCanvas = async (): Promise<HTMLCanvasElement> => {
  const element = document.querySelector('.main-content') as HTMLElement
  if (!element) {
    throw new Error('未找到内容元素')
  }

  // 分页模式下：导出前确保地图已初始化
  await ensureMapForExport()

  // 创建一个独立的容器
  const exportContainer = document.createElement('div')
  exportContainer.style.width = element.offsetWidth + 'px'
  exportContainer.style.backgroundColor = '#f5f7fa'
  exportContainer.style.padding = '20px'

  // 复制所有内容
  exportContainer.innerHTML = element.innerHTML

  // 分页中被隐藏的面板在导出时全部展开
  exportContainer.querySelectorAll('.page-pane').forEach((pane) => {
    (pane as HTMLElement).style.display = 'block'
  })

  // 处理地图截图
  const mapContainer = document.getElementById('amap-container')
  if (mapContainer && map) {
    const mapCanvas = mapContainer.querySelector('canvas')
    if (mapCanvas) {
      const mapSnapshot = mapCanvas.toDataURL('image/png')
      const exportMapContainer = exportContainer.querySelector('#amap-container')
      if (exportMapContainer) {
        exportMapContainer.innerHTML = `<img src="${mapSnapshot}" style="width:100%;height:100%;object-fit:cover;" />`
      }
    }
  }

  // 移除所有ant-card类,替换为纯div
  const cards = exportContainer.querySelectorAll('.ant-card')
  cards.forEach((card) => {
    const cardEl = card as HTMLElement
    try {
      cardEl.className = '' // 移除所有类
      cardEl.style.setProperty('background-color', '#ffffff')
      cardEl.style.setProperty('border-radius', '12px')
      cardEl.style.setProperty('box-shadow', '0 4px 12px rgba(0, 0, 0, 0.1)')
      cardEl.style.setProperty('margin-bottom', '20px')
      cardEl.style.setProperty('overflow', 'hidden')
    } catch (err) {
      console.error('设置卡片样式失败:', err)
    }
  })

  // 处理卡片头部
  const cardHeads = exportContainer.querySelectorAll('.ant-card-head')
  cardHeads.forEach((head) => {
    const headEl = head as HTMLElement
    try {
      headEl.style.setProperty('background-color', '#667eea')
      headEl.style.setProperty('color', '#ffffff')
      headEl.style.setProperty('padding', '16px 24px')
      headEl.style.setProperty('font-size', '18px')
      headEl.style.setProperty('font-weight', '600')
    } catch (err) {
      console.error('设置卡片头部样式失败:', err)
    }
  })

  // 处理卡片内容
  const cardBodies = exportContainer.querySelectorAll('.ant-card-body')
  cardBodies.forEach((body) => {
    const bodyEl = body as HTMLElement
    bodyEl.style.setProperty('background-color', '#ffffff')
    bodyEl.style.setProperty('padding', '24px')
  })

  // 处理酒店卡片头部
  const hotelCards = exportContainer.querySelectorAll('.hotel-card')
  hotelCards.forEach((card) => {
    const head = card.querySelector('.ant-card-head') as HTMLElement
    if (head) {
      head.style.setProperty('background-color', '#1976d2')
    }
    ;(card as HTMLElement).style.setProperty('background-color', '#e3f2fd')
  })

  // 处理天气卡片
  const weatherCards = exportContainer.querySelectorAll('.weather-card')
  weatherCards.forEach((card) => {
    ;(card as HTMLElement).style.setProperty('background-color', '#e0f7fa')
  })

  // 处理预算总计
  const budgetTotal = exportContainer.querySelector('.budget-total')
  if (budgetTotal) {
    const el = budgetTotal as HTMLElement
    el.style.setProperty('background-color', '#667eea')
    el.style.setProperty('color', '#ffffff')
    el.style.setProperty('padding', '20px')
    el.style.setProperty('border-radius', '12px')
    el.style.setProperty('margin-bottom', '20px')
  }

  // 处理预算项
  const budgetItems = exportContainer.querySelectorAll('.budget-item')
  budgetItems.forEach((item) => {
    const el = item as HTMLElement
    el.style.setProperty('background-color', '#f5f7fa')
    el.style.setProperty('padding', '16px')
    el.style.setProperty('border-radius', '8px')
    el.style.setProperty('margin-bottom', '12px')
  })

  // 添加到body(隐藏)
  exportContainer.style.position = 'absolute'
  exportContainer.style.left = '-9999px'
  document.body.appendChild(exportContainer)

  const canvas = await html2canvas(exportContainer, {
    backgroundColor: '#f5f7fa',
    scale: 2,
    logging: false,
    useCORS: true,
    allowTaint: true
  })

  // 移除容器
  document.body.removeChild(exportContainer)
  return canvas
}

const canvasToPngBlob = (canvas: HTMLCanvasElement): Promise<Blob> =>
  new Promise((resolve, reject) => {
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('图片生成失败'))), 'image/png')
  })

const canvasToPdfBlob = (canvas: HTMLCanvasElement): Blob => {
  const imgData = canvas.toDataURL('image/png')
  const pdf = new jsPDF({
    orientation: 'portrait',
    unit: 'mm',
    format: 'a4'
  })

  const imgWidth = 210 // A4宽度(mm)
  const imgHeight = (canvas.height * imgWidth) / canvas.width

  // 如果内容高度超过一页,分页处理
  let heightLeft = imgHeight
  let position = 0

  pdf.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight)
  heightLeft -= 297 // A4高度

  while (heightLeft > 0) {
    position = heightLeft - imgHeight
    pdf.addPage()
    pdf.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight)
    heightLeft -= 297
  }

  return pdf.output('blob') as Blob
}

const savingCloud = ref(false)
const patchingDay = ref<number | null>(null)

const exportAsIcs = async () => {
  if (!tripPlan.value) return
  try {
    message.loading({ content: '正在生成日历文件...', key: 'export_ics', duration: 0 })
    const blob = await exportTripFile(tripPlan.value, 'ics')
    await saveFile(blob, `旅行计划_${tripPlan.value.city}_${Date.now()}.ics`, '日历行程')
    message.success({ content: '日历 (.ics) 已导出!', key: 'export_ics' })
  } catch (e: any) {
    message.error({ content: `导出日历失败: ${e.message || '请稍后重试'}`, key: 'export_ics' })
  }
}

const exportAsMarkdown = async () => {
  if (!tripPlan.value) return
  try {
    message.loading({ content: '正在生成 Markdown...', key: 'export_md', duration: 0 })
    const blob = await exportTripFile(tripPlan.value, 'markdown')
    await saveFile(blob, `旅行计划_${tripPlan.value.city}_${Date.now()}.md`, 'Markdown行程')
    message.success({ content: 'Markdown 已导出!', key: 'export_md' })
  } catch (e: any) {
    message.error({ content: `导出 Markdown 失败: ${e.message || '请稍后重试'}`, key: 'export_md' })
  }
}

const handleSaveCloud = async () => {
  if (!tripPlan.value) return
  savingCloud.value = true
  try {
    const res = await saveCloudTrip({ plan: tripPlan.value, note: '手动云端保存' })
    message.success(`已保存到云端（版本 v${res?.data?.version || 1}）`)
  } catch (e: any) {
    message.error(`云端保存失败: ${e.response?.data?.detail || e.message || '请稍后重试'}`)
  } finally {
    savingCloud.value = false
  }
}

const handlePatchDay = async (dayIdx: number) => {
  if (!tripPlan.value) return
  const instruction = window.prompt(`请输入对第 ${dayIdx + 1} 天的局部修改要求（例如：下午换成室内博物馆 / 行程轻松一点）：`)
  if (!instruction || !instruction.trim()) return
  patchingDay.value = dayIdx
  try {
    message.loading({ content: `正在局部修订第 ${dayIdx + 1} 天...`, key: 'patch_day', duration: 0 })
    const res = await patchTripDay(tripPlan.value, dayIdx, instruction.trim())
    if (res.success && res.data) {
      tripPlan.value = res.data
      message.success({ content: `第 ${dayIdx + 1} 天已局部更新，其余天数保持不变`, key: 'patch_day' })
    }
  } catch (e: any) {
    message.error({ content: `局部修订失败: ${e.response?.data?.detail || e.message || '请稍后重试'}`, key: 'patch_day' })
  } finally {
    patchingDay.value = null
  }
}

// 导出为图片
const exportAsImage = async () => {
  try {
    message.loading({ content: '正在生成图片...', key: 'export', duration: 0 })
    const canvas = await renderExportCanvas()
    const blob = await canvasToPngBlob(canvas)
    const saved = await saveFile(blob, `旅行计划_${tripPlan.value?.city}_${new Date().getTime()}.png`, '行程单图片')
    message.success({ content: saved === 'shared' ? '请在分享面板中选择保存位置' : '图片已保存!', key: 'export' })
    return true
  } catch (error: any) {
    console.error('导出图片失败:', error)
    message.error({ content: `导出图片失败: ${error.message}`, key: 'export' })
    return false
  }
}

// 导出为PDF
const exportAsPDF = async () => {
  try {
    message.loading({ content: '正在生成PDF...', key: 'export', duration: 0 })
    const canvas = await renderExportCanvas()
    const pdfBlob = canvasToPdfBlob(canvas)
    const saved = await saveFile(pdfBlob, `旅行计划_${tripPlan.value?.city}_${new Date().getTime()}.pdf`, '行程单PDF')
    message.success({ content: saved === 'shared' ? '请在分享面板中选择保存位置' : 'PDF已保存!', key: 'export' })
    return true
  } catch (error: any) {
    console.error('导出PDF失败:', error)
    message.error({ content: `导出PDF失败: ${error.message}`, key: 'export' })
    return false
  }
}

// 初始化地图
const initMap = async (silent = false) => {
  try {
    const container = document.getElementById('amap-container')
    // 地图分页隐藏（display:none）时不创建，避免地图尺寸为 0
    if (!container || container.offsetParent === null) return
    const AMap = await AMapLoader.load({
      key: import.meta.env.VITE_AMAP_WEB_JS_KEY,  // 高德地图Web端(JS API) Key
      version: '2.0',
      plugins: ['AMap.Marker', 'AMap.Polyline', 'AMap.InfoWindow']
    })

    // 创建地图实例
    map = new AMap.Map('amap-container', {
      zoom: 12,
      center: [116.397128, 39.916527], // 默认中心点(北京)
      viewMode: '3D'
    })

    // 添加景点标记
    addAttractionMarkers(AMap)

    if (!silent) message.success('地图加载成功')
  } catch (error) {
    console.error('地图加载失败:', error)
    if (!silent) message.error('地图加载失败')
  }
}

// 添加景点标记
const addAttractionMarkers = (AMap: any) => {
  if (!tripPlan.value) return

  const markers: any[] = []
  const allAttractions: any[] = []

  // 收集所有景点
  tripPlan.value.days.forEach((day, dayIndex) => {
    day.attractions.forEach((attraction, attrIndex) => {
      if (attraction.location && attraction.location.longitude && attraction.location.latitude) {
        allAttractions.push({
          ...attraction,
          dayIndex,
          attrIndex
        })
      }
    })
  })

  // 创建标记
  allAttractions.forEach((attraction, index) => {
    const marker = new AMap.Marker({
      position: [attraction.location.longitude, attraction.location.latitude],
      title: attraction.name,
      label: {
        content: `<div style="background: #4CAF50; color: white; padding: 4px 8px; border-radius: 4px; font-size: 12px;">${index + 1}</div>`,
        offset: new AMap.Pixel(0, -30)
      }
    })

    // 创建信息窗口
    const infoWindow = new AMap.InfoWindow({
      content: `
        <div style="padding: 10px;">
          <h4 style="margin: 0 0 8px 0;">${attraction.name}</h4>
          <p style="margin: 4px 0;"><strong>地址:</strong> ${attraction.address}</p>
          <p style="margin: 4px 0;"><strong>游览时长:</strong> ${attraction.visit_duration}分钟</p>
          <p style="margin: 4px 0;"><strong>描述:</strong> ${attraction.description}</p>
          <p style="margin: 4px 0; color: #1890ff;"><strong>第${attraction.dayIndex + 1}天 景点${attraction.attrIndex + 1}</strong></p>
        </div>
      `,
      offset: new AMap.Pixel(0, -30)
    })

    // 点击标记显示信息窗口
    marker.on('click', () => {
      infoWindow.open(map, marker.getPosition())
    })

    markers.push(marker)
  })

  // 添加标记到地图
  map.add(markers)

  // 自动调整视野以包含所有标记
  if (allAttractions.length > 0) {
    map.setFitView(markers)
  }

  // 绘制路线
  drawRoutes(AMap, allAttractions)
}

// 绘制路线：按天逐段调用高德真实路线（失败回退直线），并汇总每段距离/耗时
const drawRoutes = async (AMap: any, attractions: any[]) => {
  const token = ++routeDrawToken
  dayRouteSummaries.value = {}
  legRoutes.value = {}
  if (attractions.length < 2 || !map) return

  // 按天分组
  const dayGroups: Record<number, any[]> = {}
  attractions.forEach((attr) => {
    if (!dayGroups[attr.dayIndex]) dayGroups[attr.dayIndex] = []
    dayGroups[attr.dayIndex].push(attr)
  })

  const city = tripPlan.value?.city || ''
  routesLoading.value = true

  try {
    for (const dayIndex of Object.keys(dayGroups).map(Number).sort((a, b) => a - b)) {
      if (token !== routeDrawToken || !map) return
      const spots = dayGroups[dayIndex].slice().sort((a, b) => a.attrIndex - b.attrIndex)
      if (spots.length < 2) continue

      const rtype = routeTypeForDay(dayIndex)
      const legs: LegRoute[] = []

      for (let i = 0; i < spots.length - 1; i++) {
        if (token !== routeDrawToken || !map) return
        const from = spots[i]
        const to = spots[i + 1]
        const origin = `${from.location.longitude},${from.location.latitude}`
        const dest = `${to.location.longitude},${to.location.latitude}`
        const cacheKey = `${rtype}|${origin}|${dest}`

        let route: RoutePlan | null = routeCache.get(cacheKey) || null
        if (!routeCache.has(cacheKey)) {
          route = await planRoute({
            origin_address: origin,
            destination_address: dest,
            origin_city: city,
            destination_city: city,
            route_type: rtype
          })
          if (route) routeCache.set(cacheKey, route)
        }
        if (token !== routeDrawToken || !map) return

        const path: number[][] = route?.polyline?.length
          ? route.polyline
          : [
              [from.location.longitude, from.location.latitude],
              [to.location.longitude, to.location.latitude]
            ]

        const polyline = new AMap.Polyline({
          path,
          strokeColor: route ? '#3bb2a0' : '#1890ff',
          strokeWeight: 4,
          strokeOpacity: 0.85,
          strokeStyle: route ? 'solid' : 'dashed',
          showDir: true // 显示方向箭头
        })
        map.add(polyline)

        const leg: LegRoute = route
          ? {
              distance: route.distance,
              duration: route.duration,
              routeType: route.route_type || rtype,
              description: route.description
            }
          : {
              distance: 0,
              duration: 0,
              routeType: rtype,
              description: '直线示意（未取到路线）'
            }
        legs.push(leg)
        legRoutes.value = { ...legRoutes.value, [`${dayIndex}:${i}`]: leg }
      }

      if (legs.length) {
        const distance = legs.reduce((s, l) => s + l.distance, 0)
        const duration = legs.reduce((s, l) => s + l.duration, 0)
        const rt = legs[0].routeType
        let summary: string
        if (!distance && !duration) {
          summary = `${legs.length} 段 · 未取到路线（直线示意）`
        } else {
          const label = ROUTE_TYPE_LABEL[rt] || '路线'
          const distText = distance < 1000
            ? `${Math.round(distance)}m`
            : `${(distance / 1000).toFixed(1)}km`
          const minutes = Math.max(1, Math.round(duration / 60))
          summary = `${legs.length} 段 · 约 ${distText} · ${label}约 ${minutes} 分钟`
        }
        dayRouteSummaries.value = {
          ...dayRouteSummaries.value,
          [dayIndex]: {
            distance,
            duration,
            legs: legs.length,
            routeType: rt,
            description: summary
          }
        }
      }
    }
  } finally {
    if (token === routeDrawToken) routesLoading.value = false
  }
}
</script>

<style scoped>
.result-container {
  min-height: 100vh;
  background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
  padding: 40px 20px;
}

.page-header {
  max-width: 1200px;
  margin: 0 auto 30px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  animation: fadeInDown 0.6s ease-out;
}

.back-button {
  border-radius: 8px;
  font-weight: 500;
}

/* ===== 多版本修订区 ===== */
.revision-bar {
  max-width: 1200px;
  margin: 0 auto 16px;
  background: #fff;
  border-radius: 12px;
  padding: 16px 20px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
  animation: fadeInDown 0.6s ease-out;
}
.local-save-note {
  max-width: 1200px;
  margin: 0 auto 24px;
  padding: 10px 16px;
  background: #f0f7ff;
  border: 1px solid #cfe4ff;
  border-radius: 10px;
  color: #3b5b7f;
  font-size: 13px;
  line-height: 1.7;
}
.local-save-note b {
  color: #1f4e8c;
}
.revision-head {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}
.revision-title {
  font-weight: 600;
  font-size: 15px;
  color: #1a1a2e;
}
.version-tabs {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.version-tab {
  padding: 4px 14px;
  border-radius: 999px;
  font-size: 13px;
  cursor: pointer;
  background: #f0f2f5;
  color: #555;
  border: 1px solid #e8e8e8;
  user-select: none;
  transition: all 0.2s;
}
.version-tab:hover {
  border-color: #1890ff;
  color: #1890ff;
}
.version-tab.active {
  background: #1890ff;
  border-color: #1890ff;
  color: #fff;
  font-weight: 600;
}
.version-tab.pending {
  opacity: 0.55;
  cursor: default;
  border-style: dashed;
}
.version-tab.pending:hover {
  border-color: #e8e8e8;
  color: #555;
}
.feedback-row {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}
.feedback-input {
  flex: 1;
}
.regen-btn {
  height: 56px;
  min-width: 150px;
  border-radius: 8px;
  font-weight: 600;
}
.feedback-history {
  margin-top: 8px;
  font-size: 12px;
  color: #888;
}
.feedback-history::before {
  content: '📝 ';
}

/* 内容布局 */
.content-wrapper {
  max-width: 1400px;
  margin: 0 auto;
  display: flex;
  gap: 24px;
}

.side-nav {
  width: 240px;
  flex-shrink: 0;
}

.side-nav :deep(.ant-menu) {
  border-radius: 12px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  background: white;
}

.side-nav :deep(.ant-menu-item) {
  margin: 4px 8px;
  border-radius: 8px;
  transition: all 0.3s ease;
}

.side-nav :deep(.ant-menu-item-selected) {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
}

.side-nav :deep(.ant-menu-item:hover) {
  background: rgba(102, 126, 234, 0.1);
}

.main-content {
  flex: 1;
  min-width: 0;
}

/* 景点图片样式 */
.attraction-image-wrapper {
  position: relative;
  margin-bottom: 12px;
  border-radius: 8px;
  overflow: hidden;
}

.attraction-image {
  width: 100%;
  height: 200px;
  object-fit: cover;
  transition: transform 0.3s ease;
}

.attraction-image-wrapper:hover .attraction-image {
  transform: scale(1.05);
}

.attraction-badge {
  position: absolute;
  top: 12px;
  left: 12px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: bold;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
}

.badge-number {
  font-size: 18px;
}

.ticket-tag {
  position: absolute;
  top: 12px;
  right: 12px;
  color: white;
  padding: 4px 12px;
  border-radius: 12px;
  font-weight: 600;
  font-size: 13px;
  line-height: 1.4;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
  display: inline-flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
}

.ticket-tag.ticket-paid {
  background: rgba(255, 77, 79, 0.92);
}

.ticket-tag.ticket-free {
  background: rgba(82, 196, 26, 0.92);
}

.ticket-tag.ticket-partial {
  background: rgba(250, 140, 22, 0.92);
}

.ticket-price {
  font-weight: 700;
}

/* 天气卡片样式 */
.weather-card {
  background: linear-gradient(135deg, #e0f7fa 0%, #b2ebf2 100%);
  border: none !important;
  transition: all 0.3s ease;
}

.weather-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 8px 16px rgba(0, 0, 0, 0.15);
}

.weather-date {
  font-size: 16px;
  font-weight: bold;
  color: #00796b;
  margin-bottom: 12px;
  text-align: center;
}

.weather-info-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 8px;
}

.weather-icon {
  font-size: 24px;
}

.weather-label {
  font-size: 12px;
  color: #666;
}

.weather-value {
  font-size: 16px;
  font-weight: 600;
  color: #00796b;
}

.weather-wind {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid rgba(0, 121, 107, 0.2);
  text-align: center;
  color: #00796b;
  font-size: 14px;
}

/* 回到顶部按钮 */
.back-top-button {
  width: 50px;
  height: 50px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  font-weight: bold;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
  cursor: pointer;
  transition: all 0.3s ease;
}

.back-top-button:hover {
  transform: scale(1.1);
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.4);
}

/* 酒店卡片样式 */
.hotel-card {
  background: linear-gradient(135deg, #e3f2fd 0%, #bbdefb 100%);
  border: none !important;
}

.hotel-card :deep(.ant-card-head) {
  background: linear-gradient(135deg, #1976d2 0%, #1565c0 100%);
}

.hotel-title {
  color: white !important;
  font-weight: 600;
}

/* 顶部信息区布局 */
.top-info-section {
  display: flex;
  gap: 20px;
  margin-bottom: 20px;
}

.left-info {
  flex: 0 0 400px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.right-map {
  flex: 1;
}

/* 行程概览卡片 */
.overview-card {
  height: fit-content;
}

.overview-content {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.info-label {
  font-size: 14px;
  font-weight: 600;
  color: #666;
}

.info-value {
  font-size: 15px;
  color: #333;
  line-height: 1.6;
}

/* 预算卡片 */
.budget-card {
  height: fit-content;
}

.budget-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
  margin-bottom: 16px;
}

.budget-item {
  text-align: center;
  padding: 12px;
  background: linear-gradient(135deg, #f5f7fa 0%, #ffffff 100%);
  border-radius: 8px;
  border: 1px solid #e8e8e8;
}

.budget-label {
  font-size: 13px;
  color: #666;
  margin-bottom: 8px;
}

.budget-value {
  font-size: 20px;
  font-weight: 700;
  color: #1890ff;
}

.budget-total {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 8px;
  color: white;
}

.total-label {
  font-size: 16px;
  font-weight: 600;
}

.total-value {
  font-size: 28px;
  font-weight: 700;
}

/* 地图卡片 */
.map-card {
  height: 100%;
  min-height: 500px;
}

.map-card :deep(.ant-card-body) {
  height: calc(100% - 57px);
  padding: 0;
}

/* 预算人均 / 计价口径 */
.budget-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 10px;
  font-size: 12.5px;
  color: var(--text-2, #666);
}

.budget-per-person b {
  color: var(--accent-text, #2f8f6b);
  font-size: 14px;
}

.budget-price-type {
  color: var(--muted, #888);
}

/* 地图容器 + 当日路线浮层 */
.map-wrap {
  position: relative;
  width: 100%;
  height: 100%;
}

.map-route-panel {
  position: absolute;
  top: 10px;
  left: 10px;
  z-index: 20;
  max-width: min(72%, 360px);
  max-height: calc(100% - 20px);
  overflow: auto;
  padding: 8px 10px;
  background: rgba(255, 255, 255, 0.93);
  border: 1px solid rgba(134, 211, 160, 0.6);
  border-radius: 12px;
  box-shadow: 0 6px 18px rgba(31, 42, 36, 0.14);
  backdrop-filter: blur(6px);
  font-size: 12px;
  line-height: 1.5;
  color: #2c3e35;
  pointer-events: none;
}

.map-route-title {
  font-weight: 700;
  margin-bottom: 2px;
}

.map-route-line {
  display: flex;
  gap: 6px;
}

.map-route-day {
  flex: none;
  color: #2f8f6b;
  font-weight: 600;
}

/* 每日行程中的路段信息 */
.day-route-line {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 10px;
  margin: 10px 0 4px;
  padding: 8px 12px;
  background: #f3fbf6;
  border: 1px dashed rgba(134, 211, 160, 0.6);
  border-radius: 10px;
  font-size: 12.5px;
  color: #3a5a4a;
  line-height: 1.5;
}

.day-route-title {
  font-weight: 700;
  color: #2f8f6b;
}

.day-route-leg {
  white-space: nowrap;
}

/* 每日行程卡片 */
.days-card {
  margin-top: 20px;
}

.day-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
}

.day-title {
  font-size: 18px;
  font-weight: 600;
  color: #333;
}

.day-date {
  font-size: 14px;
  color: #999;
}

.day-info {
  margin-bottom: 20px;
  padding: 16px;
  background: linear-gradient(135deg, #f5f7fa 0%, #ffffff 100%);
  border-radius: 8px;
  border: 1px solid #e8e8e8;
}

.info-row {
  display: flex;
  gap: 12px;
  margin-bottom: 8px;
}

.info-row:last-child {
  margin-bottom: 0;
}

.info-row .label {
  font-weight: 600;
  color: #666;
  min-width: 100px;
}

.info-row .value {
  color: #333;
  flex: 1;
}

/* 卡片样式优化 */
:deep(.ant-card) {
  border-radius: 12px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  margin-bottom: 20px;
  transition: all 0.3s ease;
  animation: fadeInUp 0.6s ease-out;
}

:deep(.ant-card:hover) {
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
}

:deep(.ant-card-head) {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white !important;
  border-radius: 12px 12px 0 0;
  font-weight: 600;
}

:deep(.ant-card-head-title) {
  color: white !important;
  font-size: 18px;
}

:deep(.ant-card-head-title span) {
  color: white !important;
}

/* Collapse样式 */
:deep(.ant-collapse) {
  border: none;
  background: transparent;
}

:deep(.ant-collapse-item) {
  margin-bottom: 16px;
  border: 1px solid #e8e8e8;
  border-radius: 12px;
  overflow: hidden;
}

:deep(.ant-collapse-header) {
  background: linear-gradient(135deg, #f5f7fa 0%, #ffffff 100%);
  padding: 16px 20px !important;
  font-weight: 600;
}

:deep(.ant-collapse-content) {
  border-top: 1px solid #e8e8e8;
}

:deep(.ant-collapse-content-box) {
  padding: 20px;
}

/* 统计卡片样式 */
:deep(.ant-statistic-title) {
  font-size: 14px;
  color: #666;
  margin-bottom: 8px;
}

:deep(.ant-statistic-content) {
  font-size: 24px;
  font-weight: 600;
  color: #1890ff;
}

/* 景点卡片样式 */
:deep(.ant-list-item) {
  transition: all 0.3s ease;
}

:deep(.ant-list-item:hover) {
  transform: scale(1.02);
}

/* 动画 */
@keyframes fadeInDown {
  from {
    opacity: 0;
    transform: translateY(-20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* 确认行程区（页面底部） */
.confirm-section {
  margin-top: 24px;
  background: #fff;
  border-radius: 16px;
  border: 1px solid #e2ebf6;
  box-shadow: 0 6px 24px rgba(31, 45, 61, 0.08);
  padding: 24px 28px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  flex-wrap: wrap;
}

.confirm-info {
  flex: 1 1 320px;
  min-width: 0;
}

.confirm-title {
  font-size: 20px;
  font-weight: 700;
  color: #1f2d3d;
  margin-bottom: 6px;
}

.confirm-desc {
  margin: 0;
  color: #6b7280;
  font-size: 13px;
  line-height: 1.7;
}

.confirm-state {
  margin: 8px 0 0;
  font-size: 13px;
  font-weight: 600;
}

.confirm-state.saved {
  color: #389e0d;
}

.confirm-state.session {
  color: #d48806;
}

.confirm-btn {
  height: 48px;
  padding: 0 34px;
  font-size: 16px;
  font-weight: 600;
  border-radius: 24px;
  border: none;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  box-shadow: 0 8px 20px rgba(102, 126, 234, 0.35);
}

.confirm-btn:hover {
  background: linear-gradient(135deg, #7b8ff0 0%, #8a63bb 100%) !important;
}

/* 响应式设计 */
@media (max-width: 992px) {
  .content-wrapper {
    flex-direction: column;
    gap: 16px;
  }

  /* 手机/平板隐藏侧边导航，避免挤压内容 */
  .side-nav {
    display: none;
  }

  .top-info-section {
    flex-direction: column;
  }

  .left-info {
    flex: 1 1 auto;
    width: 100%;
  }

  .map-card {
    min-height: 360px;
  }
}

@media (max-width: 768px) {
  .result-container {
    padding: 12px 10px 24px;
  }

  .page-header {
    flex-direction: column;
    align-items: stretch;
    gap: 12px;
    margin-bottom: 16px;
  }

  .page-header :deep(.ant-space) {
    width: 100%;
    flex-wrap: wrap;
    justify-content: flex-start;
  }

  .page-header :deep(.ant-btn) {
    padding: 4px 10px;
  }

  .budget-grid {
    gap: 10px;
  }

  .budget-value {
    font-size: 17px;
  }

  .total-label {
    font-size: 14px;
  }

  .total-value {
    font-size: 22px;
  }

  .attraction-image {
    height: 170px;
  }

  /* 移动端卡片不放大，避免横向溢出 */
  :deep(.ant-list-item:hover) {
    transform: none;
  }

  .map-card {
    min-height: 300px;
  }

  .map-card :deep(.ant-card-body) {
    height: 300px;
  }

  .day-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 2px;
  }

  .info-row {
    flex-direction: column;
    gap: 2px;
  }

  .info-row .label {
    min-width: 0;
  }

  .main-content :deep(.ant-card-head-title) {
    font-size: 16px;
  }

  .main-content :deep(.ant-collapse-content-box) {
    padding: 12px;
  }

  /* 多版本修订区适配手机 */
  .revision-bar {
    padding: 12px;
    margin-bottom: 12px;
  }

  .local-save-note {
    font-size: 12px;
    padding: 8px 12px;
    margin-bottom: 14px;
  }

  .feedback-row {
    flex-direction: column;
  }

  .regen-btn {
    width: 100%;
    height: 44px;
    min-width: 0;
  }

  /* 确认行程区适配手机 */
  .confirm-section {
    margin-top: 16px;
    padding: 16px;
    gap: 12px;
  }

  .confirm-title {
    font-size: 17px;
  }

  .confirm-desc {
    font-size: 12px;
  }

  .confirm-btn {
    width: 100%;
    height: 44px;
    font-size: 15px;
  }
}
</style>

<style>
/* 确认行程弹窗（a-modal 挂载在 body 下，使用非 scoped 样式） */
.trip-confirm-modal .trip-confirm-tip {
  margin: 0 0 12px;
  color: var(--text-2);
  font-size: 14px;
  font-weight: 600;
}

.trip-confirm-modal .trip-confirm-option {
  border: 1px solid var(--line-strong);
  border-radius: 14px;
  padding: 14px 16px;
  margin-bottom: 12px;
  cursor: pointer;
  background: var(--card-2);
  transition: all 0.18s ease;
}

.trip-confirm-modal .trip-confirm-option:hover {
  border-color: var(--accent);
  background: var(--accent-soft);
  box-shadow: none;
}

.trip-confirm-modal .trip-confirm-option.disabled {
  opacity: 0.5;
  pointer-events: none;
}

.trip-confirm-modal .trip-confirm-opt-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--text);
  margin-bottom: 6px;
}

.trip-confirm-modal .trip-confirm-opt-desc {
  font-size: 13px;
  color: var(--muted);
  line-height: 1.7;
}

.trip-confirm-modal .trip-confirm-opt-desc code {
  background: var(--card-3);
  border-radius: 5px;
  padding: 1px 6px;
  font-size: 12px;
  color: var(--accent);
}

.trip-confirm-modal .trip-confirm-loading {
  margin: 4px 0 0;
  color: var(--accent);
  font-size: 13px;
  font-weight: 600;
}
</style>

<style scoped>
/* ============================================================
   深色主题覆盖（参考仪表盘卡片风格）
   ============================================================ */
.result-container {
  min-height: 100vh;
  background: transparent;
  padding: 0;
}

.page-header {
  max-width: 1320px;
  margin: 0 auto 16px;
  gap: 12px;
  flex-wrap: wrap;
}

.back-button {
  border-radius: 999px;
}

/* ============ 多版本修订区 ============ */
.revision-bar {
  max-width: 1320px;
  margin: 0 auto 14px;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: var(--radius-xl);
  padding: 18px 20px;
  box-shadow: none;
  animation: none;
}

.revision-title {
  color: var(--text);
  font-size: 14px;
}

.version-tab {
  padding: 5px 14px;
  background: var(--card-2);
  color: var(--text-2);
  border: 1px solid var(--line-strong);
  font-size: 12.5px;
}

.version-tab:hover {
  border-color: var(--accent);
  color: var(--accent);
}

.version-tab.active {
  background: var(--accent);
  border-color: var(--accent);
  color: var(--accent-ink);
  font-weight: 700;
}

.version-tab.pending {
  background: transparent;
  color: var(--faint);
  border-style: dashed;
}

.version-tab.pending:hover {
  border-color: var(--line-strong);
  color: var(--faint);
}

.feedback-row :deep(textarea),
.feedback-row :deep(.ant-input) {
  background: #fbf8fd !important;
}

.regen-btn {
  height: 48px;
  min-width: 140px;
  border-radius: 999px !important;
}

.feedback-history {
  color: var(--muted);
}

.local-save-note {
  max-width: 1320px;
  margin: 0 auto 20px;
  background: var(--lav-soft);
  border: 1px solid #ddd0f7;
  border-radius: 14px;
  color: #5e4e8c;
}

.local-save-note b {
  color: #6a4fc4;
}

/* ============ 布局 ============ */
.content-wrapper {
  max-width: 1320px;
  gap: 20px;
}

.side-nav {
  width: 210px;
}

.side-nav :deep(.ant-menu) {
  background: var(--card) !important;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  box-shadow: none;
  padding: 8px;
}

.side-nav :deep(.ant-menu-item),
.side-nav :deep(.ant-menu-submenu-title) {
  margin: 2px 0;
  height: 38px;
  line-height: 38px;
  border-radius: 10px;
  color: var(--text-2) !important;
  font-size: 13px;
}

.side-nav :deep(.ant-menu-item:hover),
.side-nav :deep(.ant-menu-submenu-title:hover) {
  background: var(--card-3) !important;
  color: var(--text) !important;
}

.side-nav :deep(.ant-menu-item-selected) {
  background: var(--accent-soft) !important;
  color: var(--accent) !important;
  font-weight: 700;
}

.side-nav :deep(.ant-menu-sub .ant-menu-item) {
  padding-left: 36px !important;
}

/* ============ 卡片统一 ============ */
:deep(.ant-card) {
  border-radius: var(--radius-lg) !important;
  box-shadow: 0 5px 18px rgba(150, 122, 172, 0.06) !important;
  margin-bottom: 18px;
  animation: none;
  background: var(--card) !important;
  border: 1px solid var(--line) !important;
}

:deep(.ant-card:hover) {
  box-shadow: none;
}

:deep(.ant-card-head) {
  background: transparent !important;
  border-bottom: 1px solid var(--line) !important;
  border-radius: var(--radius-lg) var(--radius-lg) 0 0 !important;
  min-height: 52px;
  padding: 0 20px !important;
  color: var(--text) !important;
}

:deep(.ant-card-head-title) {
  color: var(--text) !important;
  font-size: 15px !important;
  font-weight: 700 !important;
  padding: 14px 0 !important;
}

:deep(.ant-card-head-title span) {
  color: var(--text) !important;
}

:deep(.ant-card-body) {
  color: var(--text-2);
}

/* ============ 行程概览 ============ */
.info-label {
  color: var(--muted);
  font-size: 12.5px;
}

.info-value {
  color: var(--text);
  font-size: 14px;
}

/* ============ 预算 ============ */
.budget-grid {
  gap: 12px;
}

.budget-item {
  text-align: left;
  padding: 14px;
  background: var(--card-2);
  border: 1px solid var(--line);
  border-radius: 14px;
}

.budget-label {
  font-size: 12px;
  color: var(--muted);
  margin-bottom: 10px;
}

.budget-value {
  font-size: 22px;
  font-weight: 800;
  color: var(--text);
  line-height: 1.1;
  letter-spacing: -0.3px;
}

.budget-total {
  padding: 16px 18px;
  background: linear-gradient(135deg, #b9ecc9 0%, #cfc0f3 100%);
  border-radius: 16px;
  color: #22342c;
}

.total-label {
  font-size: 13px;
  font-weight: 600;
  color: rgba(34, 52, 44, 0.72);
}

.total-value {
  font-size: 26px;
  font-weight: 800;
  color: #1f2e27;
}

/* ============ 地图 ============ */
.map-card {
  min-height: 500px;
}

.map-card :deep(.ant-card-body) {
  height: calc(100% - 52px);
}

/* ============ 每日行程 ============ */
.day-title {
  color: var(--text);
  font-size: 16px;
}

.day-date {
  color: var(--muted);
  font-size: 13px;
}

.days-card {
  margin-top: 18px;
}

.days-card :deep(.ant-collapse-item) {
  background: var(--card-2) !important;
  border: 1px solid var(--line) !important;
  border-radius: 14px !important;
  margin-bottom: 14px;
}

.days-card :deep(.ant-collapse-header) {
  background: transparent !important;
  padding: 14px 18px !important;
  color: var(--text) !important;
}

.days-card :deep(.ant-collapse-content) {
  background: transparent !important;
  border-top: 1px solid var(--line) !important;
}

.days-card :deep(.ant-collapse-content-box) {
  padding: 18px;
}

.day-info {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 14px 16px;
}

.info-row .label {
  color: var(--muted);
  font-weight: 500;
  min-width: 96px;
}

.info-row .value {
  color: var(--text);
}

.main-content :deep(p) {
  color: var(--text-2);
}

.main-content :deep(p strong) {
  color: var(--text);
}

/* ============ 景点卡片 ============ */
.attraction-image-wrapper {
  border-radius: 12px;
}

.attraction-badge {
  background: var(--accent);
  color: var(--accent-ink);
  box-shadow: none;
  font-weight: 800;
  width: 32px;
  height: 32px;
}

.badge-number {
  font-size: 15px;
}

.ticket-tag {
  border-radius: 999px;
  padding: 4px 11px;
  font-size: 12px;
  box-shadow: none;
  font-weight: 700;
}

.ticket-tag.ticket-paid {
  background: #ffb3c4;
  color: #6b2138;
}

.ticket-tag.ticket-free {
  background: #b7e8c7;
  color: #1c5232;
}

.ticket-tag.ticket-partial {
  background: var(--lemon);
  color: #5e4400;
}

/* ============ 天气卡片 ============ */
.weather-card {
  background: var(--sky-soft) !important;
  border: 1px solid #d5ebf9 !important;
  border-radius: 14px;
}

.weather-card:hover {
  transform: translateY(-2px);
  box-shadow: none;
}

.weather-date {
  color: #3d84ab;
  text-align: left;
  font-size: 14px;
  font-weight: 700;
  margin-bottom: 10px;
}

.weather-label {
  color: var(--muted);
}

.weather-value {
  color: var(--text);
}

.weather-wind {
  color: var(--muted);
  border-top: 1px dashed #cfe6f4;
}

/* ============ 酒店卡片 ============ */
.hotel-card {
  background: var(--lav-soft) !important;
  border: 1px solid #e2d8f8 !important;
}

.hotel-card :deep(.ant-card-head) {
  background: transparent !important;
}

.hotel-title {
  color: var(--text) !important;
}

.hotel-card :deep(.ant-descriptions-item-label),
.hotel-card :deep(.ant-descriptions-item-content) {
  background: transparent !important;
}

/* ============ 回到顶部 ============ */
.back-top-button {
  background: var(--accent);
  color: var(--accent-ink);
  box-shadow: 0 12px 28px rgba(134, 211, 160, 0.32);
  font-weight: 800;
}

.back-top-button:hover {
  transform: scale(1.06);
  box-shadow: 0 14px 32px rgba(134, 211, 160, 0.42);
}

/* ============ 确认行程：白色高亮卡片 ============ */
.confirm-section {
  margin-top: 20px;
  background: linear-gradient(140deg, #e9f9ef 0%, #f1ecff 55%, #ffe9f1 100%) !important;
  border: 1px solid rgba(255, 255, 255, 0.9);
  border-radius: var(--radius-xl);
  box-shadow: 0 18px 44px rgba(150, 120, 170, 0.2);
  padding: 22px 24px;
}

.confirm-title {
  color: var(--paper-ink);
  font-size: 20px;
}

.confirm-desc {
  color: var(--paper-muted);
}

.confirm-state.saved {
  color: #2f7d4f;
}

.confirm-state.session {
  color: #a67312;
}

.confirm-section .confirm-btn {
  background: var(--accent) !important;
  color: var(--accent-ink) !important;
  border: none !important;
  border-radius: 999px !important;
  height: 48px;
  padding: 0 32px;
  font-weight: 800;
  box-shadow: 0 10px 24px rgba(134, 211, 160, 0.35);
}

.confirm-section .confirm-btn:hover {
  background: var(--accent-3) !important;
  color: var(--accent-ink) !important;
}

/* ============ 响应式 ============ */
@media (max-width: 992px) {
  .side-nav {
    display: none;
  }

  .map-card {
    min-height: 360px;
  }

  .map-card :deep(.ant-card-body) {
    height: 360px;
  }
}

@media (max-width: 768px) {
  .page-header {
    margin-bottom: 12px;
  }

  .revision-bar {
    padding: 14px;
    border-radius: 16px;
  }

  .local-save-note {
    font-size: 12px;
    padding: 8px 12px;
    margin-bottom: 14px;
  }

  .map-card {
    min-height: 300px;
  }

  .map-card :deep(.ant-card-body) {
    height: 300px;
  }

  .budget-value {
    font-size: 18px;
  }

  .total-value {
    font-size: 22px;
  }

  .attraction-image {
    height: 170px;
  }

  .info-row .label {
    min-width: 0;
  }

  .regen-btn {
    width: 100%;
    height: 44px;
    min-width: 0;
  }

  .main-content :deep(.ant-collapse-content-box) {
    padding: 12px;
  }

  .confirm-section {
    margin-top: 16px;
    padding: 18px 16px;
    border-radius: 18px;
  }

  .confirm-title {
    font-size: 18px;
  }

  .confirm-desc {
    font-size: 12px;
  }

  .confirm-section .confirm-btn {
    width: 100%;
    height: 46px;
    font-size: 15px;
  }

  /* ===== 移动端紧凑排版：景点、天气等卡片缩小，减少纵向滚动（电脑端不受影响） ===== */
  .main-content :deep(.ant-card) {
    margin-bottom: 12px;
  }

  .main-content :deep(.ant-card-head) {
    min-height: 40px;
    padding: 0 12px !important;
  }

  .main-content :deep(.ant-card-head-title) {
    font-size: 14px !important;
    padding: 9px 0 !important;
  }

  .main-content :deep(.ant-card-body) {
    padding: 12px;
  }

  .map-card :deep(.ant-card-body) {
    padding: 0;
  }

  .days-card :deep(.ant-collapse-header) {
    padding: 10px 12px !important;
  }

  .days-card :deep(.ant-collapse-content-box) {
    padding: 10px !important;
  }

  .days-card :deep(.ant-divider) {
    margin: 10px 0;
  }

  .day-info {
    padding: 10px 12px;
    margin-bottom: 10px;
    border-radius: 12px;
  }

  .day-header {
    gap: 0;
    flex-direction: row;
    align-items: baseline;
  }

  .day-title {
    font-size: 15px;
  }

  .day-date {
    font-size: 12px;
  }

  /* 景点卡片紧凑版 */
  .attraction-card {
    margin-bottom: 10px !important;
  }

  .attraction-card :deep(.ant-card-body) {
    padding: 9px 11px;
  }

  .attraction-image-wrapper {
    margin-bottom: 7px;
    border-radius: 10px;
  }

  .attraction-image {
    height: 108px;
  }

  .attraction-badge {
    top: 8px;
    left: 8px;
    width: 24px;
    height: 24px;
  }

  .badge-number {
    font-size: 12px;
  }

  .ticket-tag {
    top: 8px;
    right: 8px;
    padding: 2px 8px;
    font-size: 11px;
  }

  .attraction-card :deep(p) {
    margin: 2px 0;
    font-size: 12px;
    line-height: 1.55;
  }

  /* 天气卡片紧凑版（2 列） */
  .weather-card {
    margin-bottom: 8px !important;
    border-radius: 12px;
  }

  .weather-card :deep(.ant-card-body) {
    padding: 10px 10px 8px;
  }

  .weather-date {
    font-size: 12px;
    margin-bottom: 6px;
  }

  .weather-info-row {
    gap: 5px;
    margin-bottom: 4px;
  }

  .weather-icon {
    font-size: 15px;
    line-height: 1;
  }

  .weather-label {
    font-size: 10px;
    line-height: 1.2;
  }

  .weather-value {
    font-size: 13px;
    line-height: 1.3;
  }

  .weather-wind {
    margin-top: 6px;
    padding-top: 5px;
    font-size: 10.5px;
    line-height: 1.4;
  }
}

/* ===== 顶部分页导航（行程 / 预算·地图·天气） ===== */
.content-wrapper {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.trip-nav {
  position: sticky;
  top: 8px;
  z-index: 40;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  padding: 6px;
  box-shadow: 0 4px 16px rgba(150, 122, 172, 0.08);
}

.trip-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.trip-tab {
  appearance: none;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-2);
  font-family: inherit;
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.4;
  padding: 9px 18px;
  border-radius: 999px;
  cursor: pointer;
  white-space: nowrap;
  transition: background 0.18s ease, color 0.18s ease, border-color 0.18s ease;
}

.trip-tab:hover {
  background: var(--card-3);
  color: var(--text);
}

.trip-tab.active {
  background: var(--accent-soft);
  border-color: var(--accent-3);
  color: var(--accent-text);
  font-weight: 700;
}

.page-pane .budget-card {
  margin-bottom: 0 !important;
}

/* ===== 地图区域：占更大空间并按 16:10 正常比例展示 ===== */
.right-map {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
}

.right-map .map-card {
  flex: 1;
  width: 100%;
  height: auto;
  min-height: 480px;
  aspect-ratio: 16 / 10;
  display: flex;
  flex-direction: column;
}

.right-map .map-card :deep(.ant-card-head) {
  flex-shrink: 0;
}

.right-map .map-card :deep(.ant-card-body) {
  flex: 1;
  height: auto;
  min-height: 0;
  padding: 0;
}

/* 左侧概览+预算略收窄，把更多宽度让给地图 */
.left-info {
  flex: 0 0 360px;
  min-width: 0;
  gap: 16px;
}

@media (max-width: 1200px) {
  .left-info {
    flex: 0 0 320px;
  }
}

@media (max-width: 992px) {
  .content-wrapper {
    gap: 12px;
  }

  .trip-nav {
    position: static;
    padding: 4px;
    border-radius: 14px;
  }

  .trip-tab {
    font-size: 12.5px;
    padding: 7px 12px;
  }

  .right-map {
    display: block;
  }

  .right-map .map-card {
    width: 100%;
    height: auto;
    min-height: 0;
    aspect-ratio: auto;
    display: block;
  }

  .right-map .map-card :deep(.ant-card-body) {
    flex: none;
    height: 360px;
    padding: 0;
  }
}

@media (max-width: 768px) {
  .right-map .map-card :deep(.ant-card-body) {
    height: 300px;
  }
}
</style>
