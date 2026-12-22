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
        <div v-if="records.length || sessionRecords.length" class="history-stats">
          共 {{ records.length }} 条已保存行程 · {{ totalVersions }} 个版本 · 仅保存在本设备
          <span v-if="sessionRecords.length"> · 本次登录临时记录 {{ sessionRecords.length }} 条</span>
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
import type { TripPlan } from '@/types'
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
  background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
  padding: 40px 20px 60px;
  position: relative;
}

.history-inner {
  max-width: 1080px;
  margin: 0 auto;
}

.history-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 20px;
  margin-bottom: 28px;
  flex-wrap: wrap;
}

.history-title {
  font-size: 32px;
  font-weight: 800;
  color: #1f2d3d;
  margin: 0 0 8px;
}

.history-sub {
  margin: 0;
  color: #5f6b7a;
  font-size: 14px;
  line-height: 1.6;
}

.history-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
}

.file-input {
  display: none;
}

.history-stats {
  margin-bottom: 14px;
  color: #4a5568;
  font-size: 13px;
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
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
  margin-bottom: 12px;
}

.section-title {
  font-size: 16px;
  font-weight: 700;
  color: #1f2d3d;
}

.section-sub {
  font-size: 12px;
  color: #8a94a6;
}

.session-card {
  background: #fffdf7;
  border: 1px dashed #ffd591;
}

.temp-badge {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 8px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  color: #d46b08;
  background: #fff7e6;
  border: 1px solid #ffd591;
  vertical-align: middle;
}

.history-card {
  border-radius: 16px;
  box-shadow: 0 8px 24px rgba(31, 45, 61, 0.08);
  transition: box-shadow 0.2s ease, transform 0.2s ease;
}

.history-card:hover {
  box-shadow: 0 12px 32px rgba(31, 45, 61, 0.14);
  transform: translateY(-2px);
}

.history-card :deep(.ant-card-body) {
  padding: 18px 22px;
}

.card-main {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
}

.card-title {
  font-size: 19px;
  font-weight: 700;
  color: #1f2d3d;
  margin-bottom: 6px;
  word-break: break-word;
}

.card-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 13px;
  color: #6b7280;
  line-height: 1.6;
}

.card-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
  flex-wrap: wrap;
}

.version-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed #e5e7eb;
}

.version-label {
  font-size: 12px;
  color: #9ca3af;
  margin-right: 2px;
}

.version-chip {
  display: inline-flex;
  align-items: center;
  padding: 3px 12px;
  border-radius: 999px;
  font-size: 13px;
  color: #4b5563;
  background: #f3f4f6;
  border: 1px solid #e5e7eb;
  cursor: pointer;
  user-select: none;
  transition: all 0.18s ease;
}

.version-chip:hover {
  color: #1677ff;
  border-color: #91caff;
  background: #e6f4ff;
}

.version-chip.active {
  color: #fff;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-color: transparent;
}

.chip-fb {
  opacity: 0.85;
  font-size: 12px;
}

.history-empty {
  background: rgba(255, 255, 255, 0.85);
  border-radius: 16px;
  padding: 56px 20px;
  box-shadow: 0 8px 24px rgba(31, 45, 61, 0.06);
}

.empty-title {
  font-size: 16px;
  color: #374151;
  margin-bottom: 8px;
}

.empty-sub {
  font-size: 13px;
  color: #9ca3af;
  line-height: 1.7;
}

.empty-sub code,
.paste-tip code {
  background: #f3f4f6;
  border-radius: 4px;
  padding: 1px 5px;
  font-size: 12px;
  color: #6d28d9;
}

.drop-mask {
  position: fixed;
  inset: 0;
  background: rgba(102, 126, 234, 0.16);
  border: 3px dashed #667eea;
  border-radius: 12px;
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  pointer-events: none;
}

.drop-mask-text {
  background: #fff;
  color: #4c51bf;
  font-size: 18px;
  font-weight: 600;
  padding: 18px 32px;
  border-radius: 16px;
  box-shadow: 0 12px 32px rgba(76, 81, 191, 0.25);
}

.paste-tip {
  color: #4b5563;
  font-size: 13px;
  line-height: 1.7;
  margin-bottom: 12px;
}

/* 移动端适配 */
@media (max-width: 768px) {
  .history-container {
    padding: 20px 12px 40px;
  }

  .history-header {
    margin-bottom: 18px;
    gap: 12px;
  }

  .history-title {
    font-size: 24px;
  }

  .history-actions {
    width: 100%;
  }

  .history-actions :deep(.ant-btn) {
    padding: 4px 10px;
    font-size: 13px;
  }

  .card-main {
    flex-direction: column;
    gap: 12px;
  }

  .card-title {
    font-size: 17px;
  }

  .card-actions {
    width: 100%;
  }

  .card-actions :deep(.ant-btn) {
    flex: 1;
    min-width: 68px;
  }

  .version-row {
    margin-top: 12px;
    padding-top: 10px;
  }

  .version-chip {
    font-size: 12px;
    padding: 3px 10px;
  }

  .history-card:hover {
    transform: none;
  }
}
</style>
