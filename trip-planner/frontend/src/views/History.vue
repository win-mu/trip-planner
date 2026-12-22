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
            保存在当前设备的浏览器本地，不上传服务器。换设备可用「导出 / 导入」迁移。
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

        <!-- 本次登录临时记录（仅本次会话有效） -->
        <div v-if="sessionRecords.length" class="session-section">
          <div class="section-head">
            <span class="section-title">🕐 本次登录临时记录</span>
            <span class="section-sub">* 本网站记录仅本次登入，关闭页面或退出后清除</span>
          </div>
          <div class="history-list">
            <a-card
              v-for="rec in sessionRecords"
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
        <div v-if="records.length" class="saved-section">
          <div v-if="sessionRecords.length" class="section-head">
            <span class="section-title">💾 已保存的行程</span>
            <span class="section-sub">保存在本设备浏览器，下次打开仍可查看</span>
          </div>
          <div class="history-list">
            <a-card
              v-for="rec in records"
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
import type { Attraction, TripPlan } from '@/types'
import {
  listTripHistory,
  deleteTripHistory,
  clearTripHistory,
  listSessionHistory,
  deleteSessionHistory,
  clearSessionHistory,
  importHistoryText,
  downloadHistoryFile,
  type TripHistoryRecord
} from '@/services/history'

const router = useRouter()
const records = ref<TripHistoryRecord[]>([])
const sessionRecords = ref<TripHistoryRecord[]>([])
const loading = ref(false)
const dragOver = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
const pasteVisible = ref(false)
const pasteText = ref('')
const importing = ref(false)

const totalVersions = computed(() =>
  records.value.reduce((sum, r) => sum + (r.versions?.length || 0), 0)
)

const load = async () => {
  loading.value = true
  try {
    records.value = await listTripHistory()
    sessionRecords.value = listSessionHistory()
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

const getTicketStatus = (item: Attraction): 'paid' | 'free' | 'partial' => {
  const raw = String(item.ticket_type ?? '').trim().toLowerCase()
  if (['partial', 'part', '含收费', '部分收费'].includes(raw)) return 'partial'
  if (['paid', 'charge', '收费'].includes(raw)) return 'paid'
  if (['free', '不收费', '免费'].includes(raw)) return 'free'
  return Number(item.ticket_price) > 0 ? 'paid' : 'free'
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

const exportOne = (rec: TripHistoryRecord) => {
  downloadHistoryFile([rec], `${rec.title.replace(/[\\/:*?"<>|\s·]+/g, '_')}.triphist.json`)
  message.success('已导出该行程的历史文件')
}

const exportAll = () => {
  // 导出全部：已保存 + 本次登录临时记录（同 id 只保留一份）
  const map = new Map<string, TripHistoryRecord>()
  for (const r of records.value) map.set(r.id, r)
  for (const r of sessionRecords.value) map.set(r.id, r)
  const all = [...map.values()]
  if (!all.length) return
  downloadHistoryFile(all)
  message.success(`已导出全部 ${all.length} 条行程历史`)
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
</style>
