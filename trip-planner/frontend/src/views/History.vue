<template>
  <div
    class="history-container"
    :class="{ 'drag-over': dragOver }"
    @dragover.prevent="dragOver = true"
    @dragleave.prevent="onDragLeave"
    @drop.prevent="onDrop"
  >
    <div class="history-inner">
      <!-- 顶部 -->
      <div class="history-header">
        <div class="header-text">
          <h1 class="history-title">🕘 我的行程历史</h1>
          <p class="history-sub">
            支持本地快速保存与「☁️ 存云端」跨设备同步，也支持一键只读分享与 JSON 导入导出。
          </p>
        </div>
        <div class="history-actions">
          <a-button @click="goHome">✈️ 新行程</a-button>
          <a-button @click="openPaste">📋 粘贴导入</a-button>
          <a-button @click="triggerImport">📂 导入文件</a-button>
          <a-button :disabled="!records.length && !sessionRecords.length" @click="exportAll">📤 导出全部</a-button>
          <a-button danger :disabled="!records.length && !sessionRecords.length" @click="confirmClear">🗑️ 清空</a-button>
          <input
            ref="fileInput"
            type="file"
            class="file-input"
            accept=".json,.triphist,application/json"
            multiple
            @change="onFileChange"
          />
        </div>
      </div>

      <div v-if="dragOver" class="drop-mask">
        <div class="drop-mask-text">📥 松开即可导入历史文件（.triphist.json）</div>
      </div>

      <a-spin :spinning="loading">
        <!-- 搜索 / 城市筛选 / 排序 -->
        <div v-if="records.length || sessionRecords.length" class="history-toolbar">
          <a-input
            v-model:value="keyword"
            allow-clear
            placeholder="🔍 搜索标题、城市、景点、偏好或修订要求"
            class="toolbar-search"
          />
          <a-select v-model:value="cityFilter" class="toolbar-select toolbar-city">
            <a-select-option value="all">全部城市</a-select-option>
            <a-select-option v-for="c in cityOptions" :key="c" :value="c">{{ c }}</a-select-option>
          </a-select>
          <a-select v-model:value="sortBy" class="toolbar-select toolbar-sort">
            <a-select-option value="updated">最近更新</a-select-option>
            <a-select-option value="startDate">出行日期 新→旧</a-select-option>
            <a-select-option value="days">行程天数 多→少</a-select-option>
          </a-select>
          <span v-if="filtering" class="toolbar-count">
            匹配 {{ matchedCount }} / {{ totalCount }} 条
            <a class="toolbar-reset" @click="resetFilters">清除</a>
          </span>
        </div>

        <div v-if="records.length || sessionRecords.length" class="stats-grid">
          <div class="stat-card">
            <div class="stat-label">已保存行程</div>
            <div class="stat-num">{{ records.length }}</div>
            <div class="stat-sub">Saved trips</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">版本总数</div>
            <div class="stat-num">{{ totalVersions }}</div>
            <div class="stat-sub">Total versions</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">本次登录临时</div>
            <div class="stat-num">{{ sessionRecords.length }}</div>
            <div class="stat-sub">This session</div>
          </div>
        </div>

        <!-- ☁️ 云端同步行程 -->
        <div class="cloud-section">
          <div class="section-head">
            <span class="section-title">☁️ 云端同步行程（{{ cloudTrips.length }}）</span>
            <span class="section-sub">
              跨设备云端持久化 · 支持只读分享链接
              <a-button size="small" :loading="cloudLoading" style="margin-left: 8px" @click="loadCloud">刷新云端</a-button>
            </span>
          </div>
          <div v-if="cloudTrips.length" class="cloud-grid">
            <a-card v-for="ct in cloudTrips" :key="ct.id" class="history-card cloud-card" :bordered="false">
              <div class="card-main">
                <div class="card-info">
                  <div class="card-title">
                    {{ ct.title || ct.city || '未命名云端行程' }}
                    <span class="cloud-badge">云端</span>
                  </div>
                  <div class="card-meta">
                    <span v-if="ct.city">📍 {{ ct.city }}</span>
                    <span v-if="ct.days_count">· 📅 {{ ct.days_count }} 天</span>
                    <span v-if="ct.updated_at">· 🕒 {{ formatTime(ct.updated_at) }}</span>
                  </div>
                </div>
                <div class="card-actions">
                  <a-button type="primary" size="small" @click="openCloudTrip(ct.id)">查看</a-button>
                  <a-button size="small" @click="shareCloudTrip(ct.id)">🔗 分享</a-button>
                  <a-popconfirm
                    :title="`删除云端行程「${ct.title || ct.city}」？`"
                    ok-text="删除"
                    cancel-text="取消"
                    @confirm="removeCloudTrip(ct.id)"
                  >
                    <a-button size="small" danger>删除</a-button>
                  </a-popconfirm>
                </div>
              </div>
            </a-card>
          </div>
          <div v-else class="cloud-empty">
            暂无云端同步行程，点击下方任意本地行程的「☁️ 存云端」即可跨设备同步或生成分享链接。
          </div>
        </div>

        <!-- 本次登录临时记录（仅本次会话有效） -->
        <div v-if="filteredSessionRecords.length" class="session-section">
          <div class="section-head">
            <span class="section-title">🕐 本次登录临时记录</span>
            <span class="section-sub">* 本网站记录仅本次登入，关闭页面或退出后清除</span>
          </div>
          <div class="history-list">
            <a-card
              v-for="rec in filteredSessionRecords"
              :key="rec.id"
              class="history-card session-card"
              :bordered="false"
            >
              <div class="card-main">
                <div class="card-info">
                  <div class="card-title">
                    {{ rec.title }}
                    <span class="temp-badge">本次登录</span>
                  </div>
                  <div class="card-meta">
                    <span>🕒 更新于 {{ formatTime(rec.updatedAt) }}</span>
                    <span v-if="rec.request?.preferences?.length">
                      · 🏷️ {{ rec.request.preferences.join(' / ') }}
                    </span>
                    <span v-if="rec.request?.transportation">· 🚇 {{ rec.request.transportation }}</span>
                    <span v-if="rec.request?.accommodation">· 🏨 {{ rec.request.accommodation }}</span>
                  </div>
                </div>
                <div class="card-actions">
                  <a-button type="primary" size="small" @click="openRecord(rec)">查看</a-button>
                  <a-button size="small" @click="syncRecordToCloud(rec)">☁️ 存云端</a-button>
                  <a-button size="small" @click="exportOne(rec)">导出</a-button>
                  <a-popconfirm
                    :title="`删除「${rec.title}」？删除后不可恢复`"
                    ok-text="删除"
                    cancel-text="取消"
                    @confirm="remove(rec.id)"
                  >
                    <a-button size="small" danger>删除</a-button>
                  </a-popconfirm>
                </div>
              </div>
              <div class="version-row">
                <span class="version-label">版本</span>
                <span
                  v-for="v in sortedVersions(rec)"
                  :key="v.no"
                  class="version-chip"
                  :class="{ active: v.no === rec.currentVersion }"
                  :title="v.feedback ? `修改要求：${v.feedback}` : '初始生成'"
                  @click="openRecord(rec, v.no)"
                >
                  第{{ v.no }}版<span v-if="v.feedback" class="chip-fb"> · 修订</span>
                </span>
              </div>

              <!-- 每日行程卡片 -->
              <div v-if="daysOf(rec).length" class="day-cards">
                <div class="day-cards-head">
                  <span class="day-cards-title">📅 每日行程</span>
                  <span class="day-cards-sub">
                    {{ planOf(rec)?.city || '' }}
                    <template v-if="planOf(rec)?.city"> · </template>
                    共 {{ daysOf(rec).length }} 天 · 第{{ currentVersionNo(rec) }}版
                  </span>
                </div>
                <div class="day-grid">
                  <div
                    v-for="(day, idx) in daysOf(rec)"
                    :key="idx"
                    class="day-card"
                    :class="`day-tone-${idx % 4}`"
                    title="点击查看完整行程"
                    @click="openRecord(rec, currentVersionNo(rec))"
                  >
                    <div class="day-card-top">
                      <span class="day-badge">第{{ day.day_index + 1 }}天</span>
                      <span class="day-date">{{ shortDate(day.date) }}</span>
                    </div>
                    <p class="day-desc">{{ day.description || '暂无当日行程描述' }}</p>
                    <div v-if="day.attractions?.length" class="day-spots">
                      <span
                        v-for="(a, i) in day.attractions"
                        :key="i"
                        class="spot-chip"
                        :title="a.name"
                      >
                        <span
                          class="spot-dot"
                          :class="`dot-${getTicketStatus(a)}`"
                        ></span>
                        <span class="spot-name">{{ a.name }}</span>
                      </span>
                    </div>
                    <div v-if="day.transportation || day.accommodation" class="day-foot">
                      <span v-if="day.transportation">🚇 {{ day.transportation }}</span>
                      <span v-if="day.accommodation">🏨 {{ day.accommodation }}</span>
                    </div>
                  </div>
                </div>
              </div>
            </a-card>
          </div>
        </div>

        <!-- 已保存的行程 -->
        <div v-if="filteredRecords.length" class="saved-section">
          <div v-if="filteredSessionRecords.length" class="section-head">
            <span class="section-title">💾 已保存的行程</span>
            <span class="section-sub">保存在本设备浏览器，下次打开仍可查看</span>
          </div>
          <div class="history-list">
            <a-card
              v-for="rec in filteredRecords"
              :key="rec.id"
              class="history-card"
              :bordered="false"
            >
              <div class="card-main">
                <div class="card-info">
                  <div class="card-title">{{ rec.title }}</div>
                  <div class="card-meta">
                    <span>🕒 更新于 {{ formatTime(rec.updatedAt) }}</span>
                    <span v-if="rec.request?.preferences?.length">
                      · 🏷️ {{ rec.request.preferences.join(' / ') }}
                    </span>
                    <span v-if="rec.request?.transportation">· 🚇 {{ rec.request.transportation }}</span>
                    <span v-if="rec.request?.accommodation">· 🏨 {{ rec.request.accommodation }}</span>
                  </div>
                </div>
                <div class="card-actions">
                  <a-button type="primary" size="small" @click="openRecord(rec)">查看</a-button>
                  <a-button size="small" @click="syncRecordToCloud(rec)">☁️ 存云端</a-button>
                  <a-button size="small" @click="exportOne(rec)">导出</a-button>
                  <a-popconfirm
                    :title="`删除「${rec.title}」？删除后不可恢复`"
                    ok-text="删除"
                    cancel-text="取消"
                    @confirm="remove(rec.id)"
                  >
                    <a-button size="small" danger>删除</a-button>
                  </a-popconfirm>
                </div>
              </div>
              <div class="version-row">
                <span class="version-label">版本</span>
                <span
                  v-for="v in sortedVersions(rec)"
                  :key="v.no"
                  class="version-chip"
                  :class="{ active: v.no === rec.currentVersion }"
                  :title="v.feedback ? `修改要求：${v.feedback}` : '初始生成'"
                  @click="openRecord(rec, v.no)"
                >
                  第{{ v.no }}版<span v-if="v.feedback" class="chip-fb"> · 修订</span>
                </span>
              </div>

              <!-- 每日行程卡片 -->
              <div v-if="daysOf(rec).length" class="day-cards">
                <div class="day-cards-head">
                  <span class="day-cards-title">📅 每日行程</span>
                  <span class="day-cards-sub">
                    {{ planOf(rec)?.city || '' }}
                    <template v-if="planOf(rec)?.city"> · </template>
                    共 {{ daysOf(rec).length }} 天 · 第{{ currentVersionNo(rec) }}版
                  </span>
                </div>
                <div class="day-grid">
                  <div
                    v-for="(day, idx) in daysOf(rec)"
                    :key="idx"
                    class="day-card"
                    :class="`day-tone-${idx % 4}`"
                    title="点击查看完整行程"
                    @click="openRecord(rec, currentVersionNo(rec))"
                  >
                    <div class="day-card-top">
                      <span class="day-badge">第{{ day.day_index + 1 }}天</span>
                      <span class="day-date">{{ shortDate(day.date) }}</span>
                    </div>
                    <p class="day-desc">{{ day.description || '暂无当日行程描述' }}</p>
                    <div v-if="day.attractions?.length" class="day-spots">
                      <span
                        v-for="(a, i) in day.attractions"
                        :key="i"
                        class="spot-chip"
                        :title="a.name"
                      >
                        <span
                          class="spot-dot"
                          :class="`dot-${getTicketStatus(a)}`"
                        ></span>
                        <span class="spot-name">{{ a.name }}</span>
                      </span>
                    </div>
                    <div v-if="day.transportation || day.accommodation" class="day-foot">
                      <span v-if="day.transportation">🚇 {{ day.transportation }}</span>
                      <span v-if="day.accommodation">🏨 {{ day.accommodation }}</span>
                    </div>
                  </div>
                </div>
              </div>
            </a-card>
          </div>
        </div>

        <!-- 筛选无匹配 -->
        <a-empty
          v-if="!loading && totalCount > 0 && filtering && !matchedCount"
          class="history-empty"
          description="没有匹配的行程，换个关键词或清除筛选试试"
        >
          <a-button @click="resetFilters">清除筛选</a-button>
        </a-empty>

        <!-- 空状态 -->
        <a-empty v-if="!loading && !records.length && !sessionRecords.length" class="history-empty">
          <template #description>
            <div class="empty-title">还没有保存过行程</div>
            <div class="empty-sub">
              生成一次旅行规划会自动存入这里；也可以导入之前导出的
              <code>.triphist.json</code> 文件
            </div>
          </template>
          <a-space>
            <a-button type="primary" @click="goHome">去规划一次</a-button>
            <a-button @click="triggerImport">📂 导入历史文件</a-button>
          </a-space>
        </a-empty>
      </a-spin>
    </div>

    <!-- 粘贴导入 -->
    <a-modal
      v-model:open="pasteVisible"
      title="粘贴 JSON 导入"
      :confirm-loading="importing"
      ok-text="识别并导入"
      cancel-text="取消"
      @ok="importPasted"
    >
      <p class="paste-tip">
        粘贴导出的历史文件内容，或任何包含
        <code>format: "trip-planner-history"</code>
        的记录文本，系统会自动识别并接入。
      </p>
      <a-textarea
        v-model:value="pasteText"
        :rows="9"
        placeholder='{"format":"trip-planner-history","schema":1,"trips":[...]}'
      />
    </a-modal>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { message, Modal } from 'ant-design-vue'
import type { TripPlan } from '@/types'
import { getTicketStatus, reconcileTicketInfo } from '@/utils/ticket'
import {
  listCloudTrips,
  getCloudTrip,
  saveCloudTrip,
  deleteCloudTrip,
  createTripShare
} from '@/services/api'
import {
  listTripHistory,
  deleteTripHistory,
  clearTripHistory,
  listSessionHistory,
  deleteSessionHistory,
  clearSessionHistory,
  importHistoryText,
  downloadHistoryFile,
  isSeedRecord,
  type TripHistoryRecord
} from '@/services/history'

const router = useRouter()
const records = ref<TripHistoryRecord[]>([])
const sessionRecords = ref<TripHistoryRecord[]>([])
const cloudTrips = ref<any[]>([])
const cloudLoading = ref(false)
const loading = ref(false)
const dragOver = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
const pasteVisible = ref(false)
const pasteText = ref('')
const importing = ref(false)

const totalVersions = computed(() =>
  records.value.reduce((sum, r) => sum + (r.versions?.length || 0), 0)
)

// ============ 搜索 / 筛选 / 排序 ============
const keyword = ref('')
const cityFilter = ref('all')
const sortBy = ref<'updated' | 'startDate' | 'days'>('updated')

/** 记录所属城市：优先取原始请求，其次取任一版本行程 */
const recordCity = (rec: TripHistoryRecord): string => {
  const fromReq = (rec.request?.city || '').trim()
  if (fromReq) return fromReq
  const plan = rec.versions?.find((v) => v.plan?.city)?.plan
  return (plan?.city || '').trim()
}

/** 城市下拉选项（来自当前记录中出现的城市，按拼音排序） */
const cityOptions = computed(() => {
  const set = new Set<string>()
  for (const rec of [...records.value, ...sessionRecords.value]) {
    const c = recordCity(rec)
    if (c) set.add(c)
  }
  return [...set].sort((a, b) => a.localeCompare(b, 'zh-CN'))
})

/** 出行开始日期（用于排序）：原始请求优先，其次最早一版行程 */
const recordStartDate = (rec: TripHistoryRecord): string => {
  const reqDate = rec.request?.start_date || ''
  if (reqDate) return reqDate
  const sorted = [...(rec.versions || [])].sort((a, b) => a.no - b.no)
  const plan = sorted[0]?.plan
  return plan?.start_date || plan?.days?.[0]?.date || ''
}

/** 行程天数（用于排序）：最新一版行程天数 */
const recordDaysCount = (rec: TripHistoryRecord): number => {
  const latest = [...(rec.versions || [])].sort((a, b) => b.no - a.no)[0]
  return latest?.plan?.days?.length || rec.request?.travel_days || 0
}

/** 关键词 + 城市过滤：匹配标题、城市、偏好、景点名、每日描述、修订要求与总体建议 */
const matchesFilter = (rec: TripHistoryRecord): boolean => {
  if (cityFilter.value !== 'all' && recordCity(rec) !== cityFilter.value) return false
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return true
  const hay: string[] = [rec.title || '', recordCity(rec)]
  if (rec.request?.preferences?.length) hay.push(...rec.request.preferences)
  for (const v of rec.versions || []) {
    if (v.feedback) hay.push(v.feedback)
    if (v.plan?.overall_suggestions) hay.push(v.plan.overall_suggestions)
    for (const day of v.plan?.days || []) {
      if (day.description) hay.push(day.description)
      for (const a of day.attractions || []) {
        if (a.name) hay.push(a.name)
      }
    }
  }
  return hay.join(' ').toLowerCase().includes(kw)
}

const sortRecords = (list: TripHistoryRecord[]): TripHistoryRecord[] => {
  const arr = [...list]
  if (sortBy.value === 'startDate') {
    arr.sort((a, b) => recordStartDate(b).localeCompare(recordStartDate(a)))
  } else if (sortBy.value === 'days') {
    arr.sort((a, b) => recordDaysCount(b) - recordDaysCount(a))
  } else {
    arr.sort((a, b) => (b.updatedAt || '').localeCompare(a.updatedAt || ''))
  }
  // 用户自己保存的行程始终排在内置示例之前
  return [...arr.filter((r) => !isSeedRecord(r)), ...arr.filter((r) => isSeedRecord(r))]
}

const filteredRecords = computed(() => sortRecords(records.value.filter(matchesFilter)))
const filteredSessionRecords = computed(() => sortRecords(sessionRecords.value.filter(matchesFilter)))
const filtering = computed(() => keyword.value.trim() !== '' || cityFilter.value !== 'all')
const totalCount = computed(() => records.value.length + sessionRecords.value.length)
const matchedCount = computed(() => filteredRecords.value.length + filteredSessionRecords.value.length)

const resetFilters = () => {
  keyword.value = ''
  cityFilter.value = 'all'
}

const loadCloud = async () => {
  cloudLoading.value = true
  try {
    const res = await listCloudTrips()
    cloudTrips.value = Array.isArray(res?.items) ? res.items : []
  } catch {
    // 未登录或云端服务暂不可用时不阻塞本地历史
  } finally {
    cloudLoading.value = false
  }
}

const openCloudTrip = async (tripId: string) => {
  try {
    const res = await getCloudTrip(tripId)
    const rec = res?.data
    if (!rec?.plan) {
      message.error('云端行程数据为空')
      return
    }
    const plan = reconcileTicketInfo(rec.plan) as TripPlan
    sessionStorage.setItem('tripFromHistory', '1')
    sessionStorage.setItem('tripId', rec.id || tripId)
    sessionStorage.setItem('tripPlan', JSON.stringify(plan))
    sessionStorage.setItem('tripVersions', JSON.stringify({ 1: plan }))
    sessionStorage.setItem('tripVersionFeedbacks', JSON.stringify({}))
    sessionStorage.setItem('tripVersionTimes', JSON.stringify({ 1: rec.updated_at || new Date().toISOString() }))
    sessionStorage.setItem('tripVersionCurrent', '1')
    if (rec.request) {
      sessionStorage.setItem('tripRequest', JSON.stringify(rec.request))
    } else {
      sessionStorage.removeItem('tripRequest')
    }
    router.push('/result')
  } catch (e: any) {
    message.error(e?.response?.data?.detail || e?.message || '读取云端行程失败')
  }
}

const syncRecordToCloud = async (rec: TripHistoryRecord) => {
  const plan = planOf(rec)
  if (!plan) {
    message.warning('该记录暂无可同步的行程内容')
    return
  }
  try {
    await saveCloudTrip({
      trip_id: rec.id,
      title: rec.title,
      plan,
      request: rec.request,
    })
    message.success('已同步到云端')
    await loadCloud()
  } catch (e: any) {
    message.error(e?.response?.data?.detail || e?.message || '同步云端失败')
  }
}

const shareCloudTrip = async (tripId: string) => {
  try {
    const res = await createTripShare(tripId)
    const token = res?.share_token
    if (!token) {
      message.error('生成分享链接失败')
      return
    }
    const shareUrl = `${window.location.origin}/trip/api/trip/share/${encodeURIComponent(token)}`
    try {
      await navigator.clipboard.writeText(shareUrl)
      message.success('只读分享链接已复制到剪贴板')
    } catch {
      Modal.info({ title: '云端只读分享链接', content: shareUrl })
    }
  } catch (e: any) {
    message.error(e?.response?.data?.detail || e?.message || '生成分享链接失败')
  }
}

const removeCloudTrip = async (tripId: string) => {
  try {
    await deleteCloudTrip(tripId)
    message.success('已删除云端行程')
    await loadCloud()
  } catch (e: any) {
    message.error(e?.response?.data?.detail || e?.message || '删除云端行程失败')
  }
}

const load = async () => {
  loading.value = true
  try {
    records.value = await listTripHistory()
    sessionRecords.value = listSessionHistory()
    // 兼容旧版历史记录：补齐收费标签与门票价格
    for (const rec of [...records.value, ...sessionRecords.value]) {
      for (const v of rec.versions || []) {
        if (v.plan) v.plan = reconcileTicketInfo(v.plan) as TripPlan
      }
    }
    loadCloud()
  } finally {
    loading.value = false
  }
}

onMounted(load)

const goHome = () => router.push('/')

// ============ 查看 / 恢复到结果页 ============

const sortedVersions = (rec: TripHistoryRecord) =>
  [...rec.versions].sort((a, b) => a.no - b.no)

/** 当前展示版本号（找不到则回退到最后一版） */
const currentVersionNo = (rec: TripHistoryRecord): number => {
  const sorted = sortedVersions(rec)
  if (!sorted.length) return 1
  return sorted.find((v) => v.no === rec.currentVersion)?.no ?? sorted[sorted.length - 1].no
}

/** 当前展示版本对应的行程方案 */
const planOf = (rec: TripHistoryRecord): TripPlan | undefined => {
  const sorted = sortedVersions(rec)
  if (!sorted.length) return undefined
  return (sorted.find((v) => v.no === rec.currentVersion) || sorted[sorted.length - 1]).plan
}

/** 当前展示版本的每日行程列表 */
const daysOf = (rec: TripHistoryRecord) => planOf(rec)?.days || []

const shortDate = (date?: string): string => {
  if (!date) return ''
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(date)
  if (!m) return date
  return `${Number(m[2])}月${Number(m[3])}日`
}

const openRecord = (rec: TripHistoryRecord, versionNo?: number) => {
  const sorted = sortedVersions(rec)
  const versionsObj: Record<number, TripPlan> = {}
  const feedbacks: Record<number, string> = {}
  const times: Record<number, string> = {}
  for (const v of sorted) {
    versionsObj[v.no] = v.plan
    if (v.feedback) feedbacks[v.no] = v.feedback
    if (v.createdAt) times[v.no] = v.createdAt
  }
  const nos = sorted.map((v) => v.no)
  const target =
    versionNo && versionsObj[versionNo]
      ? versionNo
      : versionsObj[rec.currentVersion]
        ? rec.currentVersion
        : nos[nos.length - 1]

  // 按 Result 页约定的 key 写回 sessionStorage，直接复用结果页渲染与版本切换
  sessionStorage.setItem('tripFromHistory', '1')
  sessionStorage.setItem('tripId', rec.id)
  sessionStorage.setItem('tripPlan', JSON.stringify(versionsObj[target]))
  sessionStorage.setItem('tripVersions', JSON.stringify(versionsObj))
  sessionStorage.setItem('tripVersionFeedbacks', JSON.stringify(feedbacks))
  sessionStorage.setItem('tripVersionTimes', JSON.stringify(times))
  sessionStorage.setItem('tripVersionCurrent', String(target))
  if (rec.request) {
    sessionStorage.setItem('tripRequest', JSON.stringify(rec.request))
  } else {
    sessionStorage.removeItem('tripRequest')
  }
  router.push('/result')
}

// ============ 导出 ============

const exportOne = async (rec: TripHistoryRecord) => {
  await downloadHistoryFile([rec], `${rec.title.replace(/[\\/:*?"<>|\s·]+/g, '_')}.triphist.json`)
  message.success('已导出该行程的历史文件（手机可在分享面板中保存）')
}

const exportAll = async () => {
  // 导出全部：已保存 + 本次登录临时记录（同 id 只保留一份）
  const map = new Map<string, TripHistoryRecord>()
  for (const r of records.value) map.set(r.id, r)
  for (const r of sessionRecords.value) map.set(r.id, r)
  const all = [...map.values()]
  if (!all.length) return
  await downloadHistoryFile(all)
  message.success(`已导出全部 ${all.length} 条行程历史（手机可在分享面板中保存）`)
}

// ============ 删除 / 清空 ============

const remove = async (id: string) => {
  await deleteTripHistory(id)
  deleteSessionHistory(id)
  await load()
  message.success('已删除')
}

const confirmClear = () => {
  if (!records.value.length && !sessionRecords.value.length) return
  Modal.confirm({
    title: '清空全部行程历史？',
    content: '将删除本设备上保存的所有行程记录（含本次登录临时记录），且不可恢复。建议先点「导出全部」备份。',
    okText: '清空',
    okType: 'danger',
    cancelText: '取消',
    async onOk() {
      await clearTripHistory()
      clearSessionHistory()
      await load()
      message.success('已清空')
    }
  })
}

// ============ 导入（文件 / 拖拽 / 粘贴） ============

const triggerImport = () => fileInput.value?.click()

const reportImport = (res: { added: number; updated: number; skipped: number }) => {
  if (res.added || res.updated) {
    let msg = `导入完成：新增 ${res.added} 条，更新 ${res.updated} 条`
    if (res.skipped) msg += `，跳过 ${res.skipped} 条（本地已有更新版本）`
    message.success(msg)
  } else if (res.skipped) {
    message.info(`已识别到 ${res.skipped} 条记录，但本地已有更新版本，无需导入`)
  } else {
    message.info('没有可导入的新记录')
  }
}

const importFiles = async (files: File[]) => {
  importing.value = true
  let added = 0
  let updated = 0
  let skipped = 0
  const errors: string[] = []
  try {
    for (const f of files) {
      try {
        const text = await f.text()
        const res = await importHistoryText(text)
        added += res.added
        updated += res.updated
        skipped += res.skipped
      } catch (e: any) {
        errors.push(`${f.name}：${e?.message || '无法识别'}`)
      }
    }
    await load()
  } finally {
    importing.value = false
  }
  if (added || updated || skipped) reportImport({ added, updated, skipped })
  if (errors.length) message.warning(errors.join('；'))
}

const onFileChange = async (e: Event) => {
  const input = e.target as HTMLInputElement
  const files = Array.from(input.files || [])
  if (files.length) await importFiles(files)
  input.value = ''
}

const onDragLeave = (e: DragEvent) => {
  const target = e.currentTarget as HTMLElement | null
  const related = e.relatedTarget as Node | null
  if (!target || !related || !target.contains(related)) {
    dragOver.value = false
  }
}

const onDrop = async (e: DragEvent) => {
  dragOver.value = false
  const files = Array.from(e.dataTransfer?.files || [])
  if (!files.length) return
  await importFiles(files)
}

const openPaste = () => {
  pasteText.value = ''
  pasteVisible.value = true
}

const importPasted = async () => {
  const text = pasteText.value.trim()
  if (!text) {
    message.warning('请先粘贴 JSON 内容')
    return
  }
  importing.value = true
  try {
    const res = await importHistoryText(text)
    await load()
    pasteVisible.value = false
    pasteText.value = ''
    reportImport(res)
  } catch (e: any) {
    message.error(e?.message || '无法识别，请检查是否为行程历史文件内容')
  } finally {
    importing.value = false
  }
}

// ============ 格式化 ============

const formatTime = (iso?: string) => {
  if (!iso) return '未知时间'
  const d = new Date(iso)
  if (isNaN(d.getTime())) return iso
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}
</script>

<style scoped>
.history-container {
  min-height: 100vh;
  background: transparent;
  padding: 0;
  position: relative;
}

.history-inner {
  max-width: 1120px;
  margin: 0 auto;
}

/* ============ 顶部 ============ */
.history-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 20px;
  margin-bottom: 22px;
  flex-wrap: wrap;
}

.history-title {
  font-size: 36px;
  font-weight: 800;
  letter-spacing: -0.4px;
  color: var(--text);
  margin: 0 0 8px;
  line-height: 1.15;
}

.history-sub {
  margin: 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
}

.history-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
}

.history-actions :deep(.ant-btn) {
  height: 36px;
  font-size: 13px;
}

.file-input {
  display: none;
}

/* ============ 搜索 / 筛选 / 排序 ============ */
.history-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.toolbar-search {
  flex: 1 1 260px;
  min-width: 200px;
}

.history-toolbar :deep(.ant-input-affix-wrapper) {
  border-radius: 12px;
  background: var(--card);
  height: 36px;
}

.toolbar-select {
  width: 152px;
  flex: none;
}

.history-toolbar .toolbar-select :deep(.ant-select-selector) {
  border-radius: 12px !important;
  background: var(--card) !important;
  height: 36px !important;
  padding-top: 2px;
}

.toolbar-count {
  font-size: 12px;
  color: var(--muted);
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.toolbar-reset {
  color: var(--accent-text, #2f8f6b);
  cursor: pointer;
  font-weight: 600;
}

/* ============ 统计卡片 ============ */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 22px;
}

.stat-card {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  padding: 16px 18px 14px;
  display: flex;
  flex-direction: column;
  min-height: 112px;
  transition: border-color 0.18s ease, transform 0.18s ease;
}

.stat-card:hover {
  border-color: var(--line-strong);
  transform: translateY(-1px);
}

.stat-label {
  font-size: 12px;
  color: var(--muted);
  margin-bottom: 12px;
}

.stat-num {
  font-size: 32px;
  font-weight: 800;
  color: var(--text);
  line-height: 1;
  letter-spacing: -0.5px;
}

.stat-sub {
  font-size: 11px;
  color: var(--faint);
  margin-top: 7px;
  letter-spacing: 0.04em;
}

/* ============ 列表 ============ */
.history-list {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.session-section,
.saved-section {
  margin-bottom: 24px;
}

.section-head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}

.section-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--text);
  letter-spacing: 0.2px;
}

.section-sub {
  font-size: 12px;
  color: var(--faint);
}

/* 卡片 */
.history-card {
  border-radius: var(--radius-lg) !important;
  background: var(--card) !important;
  border: 1px solid var(--line) !important;
  box-shadow: 0 4px 16px rgba(150, 122, 172, 0.06) !important;
  transition: border-color 0.2s ease, transform 0.2s ease;
}

.history-card:hover {
  border-color: var(--line-strong) !important;
  transform: translateY(-2px);
}

.history-card :deep(.ant-card-body) {
  padding: 18px 20px;
}

.session-card {
  background: rgba(255, 243, 209, 0.55) !important;
  border: 1px dashed #f0d28f !important;
}

.card-main {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
}

.card-info {
  min-width: 0;
}

.card-title {
  font-size: 17px;
  font-weight: 700;
  color: var(--text);
  margin-bottom: 6px;
  word-break: break-word;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  line-height: 1.4;
}

.card-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 8px;
  font-size: 12.5px;
  color: var(--muted);
  line-height: 1.6;
}

.temp-badge {
  display: inline-block;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  color: #a67312;
  background: var(--lemon-soft);
  border: 1px solid #f3d894;
  line-height: 1.5;
}

.card-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
  flex-wrap: wrap;
}

.card-actions :deep(.ant-btn) {
  height: 30px;
  padding: 0 14px;
  font-size: 12.5px;
}

/* 版本胶囊 */
.version-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed var(--line-strong);
}

.version-label {
  font-size: 11px;
  color: var(--faint);
  letter-spacing: 0.06em;
  margin-right: 2px;
}

.version-chip {
  display: inline-flex;
  align-items: center;
  padding: 4px 13px;
  border-radius: 999px;
  font-size: 12.5px;
  color: var(--text-2);
  background: var(--card-2);
  border: 1px solid var(--line-strong);
  cursor: pointer;
  user-select: none;
  transition: all 0.18s ease;
}

.version-chip:hover {
  color: var(--accent);
  border-color: var(--accent);
  background: var(--accent-soft);
}

.version-chip.active {
  color: var(--accent-ink);
  background: var(--accent);
  border-color: var(--accent);
  font-weight: 700;
}

.chip-fb {
  opacity: 0.8;
  font-size: 11px;
}

/* ============ 每日行程卡片 ============ */
.day-cards {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed var(--line-strong);
}

.day-cards-head {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}

.day-cards-title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--text-2);
  letter-spacing: 0.2px;
}

.day-cards-sub {
  font-size: 11.5px;
  color: var(--faint);
}

.day-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(215px, 1fr));
  gap: 14px;
}

.day-card {
  --tone-bg: var(--accent-soft);
  --tone-line: #cbead6;
  --tone-ink: var(--accent-text);
  background: linear-gradient(160deg, #ffffff 0%, var(--tone-bg) 100%);
  border: 1px solid var(--tone-line);
  border-radius: 14px;
  padding: 12px 13px 11px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 7px;
  min-width: 0;
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.day-card:hover {
  transform: translateY(-2px);
  border-color: var(--accent-2);
  box-shadow: 0 8px 20px rgba(140, 150, 165, 0.12);
}

.day-tone-0 {
  --tone-bg: var(--accent-soft);
  --tone-line: #cbead6;
  --tone-ink: var(--accent-text);
}

.day-tone-1 {
  --tone-bg: var(--pink-soft);
  --tone-line: #ffd3df;
  --tone-ink: #b95a76;
}

.day-tone-2 {
  --tone-bg: var(--lav-soft);
  --tone-line: #ddd2fb;
  --tone-ink: #6b57a8;
}

.day-tone-3 {
  --tone-bg: var(--sky-soft);
  --tone-line: #cbe8fa;
  --tone-ink: #3d7fa6;
}

.day-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.day-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 800;
  color: var(--tone-ink);
  background: rgba(255, 255, 255, 0.85);
  border: 1px solid var(--tone-line);
  line-height: 1.6;
  white-space: nowrap;
}

.day-date {
  font-size: 11.5px;
  color: var(--muted);
  white-space: nowrap;
}

.day-desc {
  margin: 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--text-2);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.day-spots {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.spot-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 100%;
  min-width: 0;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--text-2);
  background: rgba(255, 255, 255, 0.78);
  border: 1px solid rgba(255, 255, 255, 0.95);
  box-shadow: 0 1px 2px rgba(120, 110, 140, 0.06);
}

.spot-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
}

.spot-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
  background: var(--faint);
}

.spot-dot.dot-paid {
  background: #f29bb0;
}

.spot-dot.dot-partial {
  background: #f0c05a;
}

.spot-dot.dot-free {
  background: #8fd4ac;
}

.day-foot {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 10px;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.5;
  padding-top: 6px;
  border-top: 1px dashed rgba(160, 150, 175, 0.22);
  margin-top: auto;
}

/* 空状态 */
.history-empty {
  background: var(--card);
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius-xl);
  padding: 56px 20px;
}

.empty-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--text);
  margin-bottom: 8px;
}

.empty-sub {
  font-size: 12.5px;
  color: var(--muted);
  line-height: 1.7;
}

.empty-sub code,
.paste-tip code {
  background: var(--card-3);
  border-radius: 5px;
  padding: 1px 6px;
  font-size: 12px;
  color: var(--accent-text);
}

/* 拖拽导入遮罩 */
.drop-mask {
  position: fixed;
  inset: 0;
  background: rgba(158, 223, 180, 0.16);
  border: 2px dashed var(--accent-2);
  border-radius: 12px;
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  pointer-events: none;
}

.drop-mask-text {
  background: #ffffff;
  color: var(--accent-text);
  border: 1px solid var(--accent-3);
  font-size: 17px;
  font-weight: 700;
  padding: 16px 30px;
  border-radius: 16px;
  box-shadow: 0 20px 50px rgba(140, 110, 165, 0.22);
}

.paste-tip {
  color: var(--text-2);
  font-size: 13px;
  line-height: 1.7;
  margin-bottom: 12px;
}

/* ============ 移动端 ============ */
@media (max-width: 768px) {
  .history-header {
    margin-bottom: 16px;
    gap: 14px;
  }

  .history-title {
    font-size: 25px;
  }

  .history-sub {
    font-size: 12px;
  }

  .history-actions {
    width: 100%;
  }

  .history-actions :deep(.ant-btn) {
    height: 34px;
    padding: 4px 12px;
    font-size: 12.5px;
  }

  .history-toolbar {
    gap: 8px;
    margin-bottom: 12px;
  }

  .toolbar-search {
    flex: 1 1 100%;
  }

  .toolbar-select {
    flex: 1 1 calc(50% - 4px);
    width: auto;
  }

  .toolbar-count {
    width: 100%;
  }

  .stats-grid {
    gap: 8px;
    margin-bottom: 16px;
  }

  .stat-card {
    min-height: 88px;
    padding: 11px 10px 10px;
    border-radius: 14px;
  }

  .stat-label {
    font-size: 10px;
    margin-bottom: 8px;
  }

  .stat-num {
    font-size: 22px;
  }

  .stat-sub {
    font-size: 10px;
    margin-top: 4px;
  }

  .card-main {
    flex-direction: column;
    gap: 12px;
  }

  .card-title {
    font-size: 16px;
  }

  .card-actions {
    width: 100%;
  }

  .card-actions :deep(.ant-btn) {
    flex: 1;
    min-width: 68px;
  }

  .history-card :deep(.ant-card-body) {
    padding: 14px;
  }

  .version-row {
    margin-top: 12px;
    padding-top: 10px;
  }

  .version-chip {
    font-size: 12px;
    padding: 3px 10px;
  }

  .day-cards {
    margin-top: 12px;
    padding-top: 10px;
  }

  .day-grid {
    gap: 12px;
    grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  }

  .day-card {
    padding: 10px 10px 9px;
    border-radius: 12px;
    gap: 6px;
  }

  .day-badge {
    font-size: 11.5px;
    padding: 1px 8px;
  }

  .day-date {
    font-size: 10.5px;
  }

  .day-desc {
    font-size: 11.5px;
  }

  .spot-chip {
    font-size: 10.5px;
    padding: 1px 7px;
  }

  .day-foot {
    font-size: 10.5px;
    gap: 3px 8px;
  }

  .history-card:hover {
    transform: none;
  }

  .day-card:hover {
    transform: none;
  }
}

@media (max-width: 480px) {
  .day-grid {
    grid-template-columns: 1fr;
    gap: 14px;
  }
}

.cloud-section {
  margin-bottom: 24px;
}

.cloud-grid {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.cloud-card {
  border-left: 4px solid #34d399 !important;
}

.cloud-badge {
  display: inline-block;
  margin-left: 8px;
  padding: 1px 8px;
  font-size: 11px;
  font-weight: 600;
  color: #065f46;
  background: #d1fae5;
  border-radius: 999px;
  vertical-align: middle;
}

.cloud-empty {
  padding: 14px 16px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.72);
  border: 1px dashed rgba(16, 185, 129, 0.35);
  color: #4b5563;
  font-size: 13px;
}
</style>
