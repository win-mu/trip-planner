// 行程历史本地存储
// 数据只保存在用户设备（浏览器）本地，不上传服务器。
// 主存储 IndexedDB（容量大），不可用时降级到 localStorage。
import type { TripPlan, TripFormData } from '@/types'
import { saveFile } from '@/utils/download'
import { SEED_TRIP_RECORDS, SEED_ID_PREFIX } from './seedTrips'

export const HISTORY_FORMAT = 'trip-planner-history'
export const HISTORY_SCHEMA = 1
export const HISTORY_APP = 'trip-planner'

const DB_NAME = 'trip_planner_history_db'
const DB_VERSION = 1
const STORE = 'trips'
const LS_KEY = 'trip_planner_history_records'

export interface TripVersionRecord {
  no: number
  plan: TripPlan
  /** 生成该版时用户填写的修改要求（第1版为空） */
  feedback?: string
  createdAt: string
}

export interface TripHistoryRecord {
  id: string
  title: string
  /** 原始表单请求，用于回看/继续修订 */
  request: TripFormData | null
  versions: TripVersionRecord[]
  currentVersion: number
  createdAt: string
  updatedAt: string
}

/** 导出/导入文件结构（带格式标识，便于识别） */
export interface HistoryFilePayload {
  format: string
  schema: number
  app: string
  exportedAt: string
  trips: TripHistoryRecord[]
}

export interface ImportResult {
  added: number
  updated: number
  skipped: number
  totalVersions: number
}

// ============ IndexedDB 基础 ============

let dbPromise: Promise<IDBDatabase | null> | null = null

function openDB(): Promise<IDBDatabase | null> {
  if (dbPromise) return dbPromise
  dbPromise = new Promise((resolve) => {
    try {
      if (typeof indexedDB === 'undefined') {
        resolve(null)
        return
      }
      const req = indexedDB.open(DB_NAME, DB_VERSION)
      req.onupgradeneeded = () => {
        const db = req.result
        if (!db.objectStoreNames.contains(STORE)) {
          db.createObjectStore(STORE, { keyPath: 'id' })
        }
      }
      req.onsuccess = () => resolve(req.result)
      req.onerror = () => resolve(null)
      req.onblocked = () => resolve(null)
    } catch {
      resolve(null)
    }
  })
  return dbPromise
}

// ============ localStorage 兜底 ============

function lsRead(): TripHistoryRecord[] {
  try {
    const raw = localStorage.getItem(LS_KEY)
    const list = raw ? JSON.parse(raw) : []
    return Array.isArray(list) ? list : []
  } catch {
    return []
  }
}

function lsWrite(list: TripHistoryRecord[]) {
  try {
    localStorage.setItem(LS_KEY, JSON.stringify(list))
  } catch (e) {
    console.warn('[history] localStorage 写入失败', e)
  }
}

function sortByUpdated(list: TripHistoryRecord[]): TripHistoryRecord[] {
  return [...list].sort((a, b) => (b.updatedAt || '').localeCompare(a.updatedAt || ''))
}

// ============ 内置示例种子（只在本地没有/补充展示，不写入用户历史库） ============

const SEED_HIDDEN_KEY = 'trip_planner_seed_hidden'
const SEED_HIDDEN_ALL = '__all__'

/** 是否为内置示例行程 */
export function isSeedRecord(rec: { id?: string } | null | undefined): boolean {
  return !!rec?.id && rec.id.startsWith(SEED_ID_PREFIX)
}

function readHiddenSeeds(): string[] {
  try {
    const raw = localStorage.getItem(SEED_HIDDEN_KEY)
    const list = raw ? JSON.parse(raw) : []
    return Array.isArray(list) ? list : []
  } catch {
    return []
  }
}

function writeHiddenSeeds(list: string[]) {
  try {
    localStorage.setItem(SEED_HIDDEN_KEY, JSON.stringify([...new Set(list)]))
  } catch (e) {
    console.warn('[history] 写入种子隐藏标记失败', e)
  }
}

function visibleSeedRecords(): TripHistoryRecord[] {
  const hidden = readHiddenSeeds()
  if (hidden.includes(SEED_HIDDEN_ALL)) return []
  // 返回深拷贝，避免页面上的兼容修正污染种子原始数据
  return SEED_TRIP_RECORDS.filter((r) => !hidden.includes(r.id)).map((r) =>
    JSON.parse(JSON.stringify(r))
  )
}

// ============ 增删改查 ============

/** 读取全部历史，按更新时间倒序；用户条目始终排在示例种子之前 */
export async function listTripHistory(): Promise<TripHistoryRecord[]> {
  const map = new Map<string, TripHistoryRecord>()
  for (const r of lsRead()) if (!isSeedRecord(r)) map.set(r.id, r)

  const db = await openDB()
  if (db) {
    try {
      const all = await new Promise<TripHistoryRecord[]>((resolve) => {
        const tx = db.transaction(STORE, 'readonly')
        const req = tx.objectStore(STORE).getAll()
        req.onsuccess = () => resolve((req.result as TripHistoryRecord[]) || [])
        req.onerror = () => resolve([])
      })
      for (const r of all) {
        if (isSeedRecord(r)) continue
        const old = map.get(r.id)
        if (!old || (r.updatedAt || '') >= (old.updatedAt || '')) map.set(r.id, r)
      }
    } catch (e) {
      console.warn('[history] 读取 IndexedDB 失败，使用本地兜底', e)
    }
  }
  const own = sortByUpdated([...map.values()])
  const seeds = sortByUpdated(visibleSeedRecords())
  return [...own, ...seeds]
}

/** 新增或更新一条历史（同一趟行程始终使用同一个 id） */
export async function saveTripHistory(record: TripHistoryRecord): Promise<void> {
  const db = await openDB()
  if (db) {
    try {
      await new Promise<void>((resolve, reject) => {
        const tx = db.transaction(STORE, 'readwrite')
        tx.oncomplete = () => resolve()
        tx.onerror = () => reject(tx.error)
        tx.onabort = () => reject(tx.error)
        tx.objectStore(STORE).put(record)
      })
      return
    } catch (e) {
      console.warn('[history] 写入 IndexedDB 失败，使用本地兜底', e)
    }
  }
  const list = lsRead().filter((r) => r.id !== record.id)
  list.push(record)
  lsWrite(sortByUpdated(list))
}

/** 删除一条历史（种子记录只做隐藏标记，不动用户数据） */
export async function deleteTripHistory(id: string): Promise<void> {
  if (isSeedRecord({ id })) {
    writeHiddenSeeds([...readHiddenSeeds(), id])
    return
  }
  const db = await openDB()
  if (db) {
    try {
      await new Promise<void>((resolve, reject) => {
        const tx = db.transaction(STORE, 'readwrite')
        tx.oncomplete = () => resolve()
        tx.onerror = () => reject(tx.error)
        tx.onabort = () => reject(tx.error)
        tx.objectStore(STORE).delete(id)
      })
    } catch (e) {
      console.warn('[history] 删除 IndexedDB 记录失败', e)
    }
  }
  lsWrite(lsRead().filter((r) => r.id !== id))
}

/** 清空全部本地历史 */
export async function clearTripHistory(): Promise<void> {
  const db = await openDB()
  if (db) {
    try {
      await new Promise<void>((resolve, reject) => {
        const tx = db.transaction(STORE, 'readwrite')
        tx.oncomplete = () => resolve()
        tx.onerror = () => reject(tx.error)
        tx.onabort = () => reject(tx.error)
        tx.objectStore(STORE).clear()
      })
    } catch (e) {
      console.warn('[history] 清空 IndexedDB 失败', e)
    }
  }
  lsWrite([])
  writeHiddenSeeds([SEED_HIDDEN_ALL])
}

// ============ 本次登录（会话级）临时历史 ============
// 「仅保留历史记录」的记录只放 sessionStorage：刷新保留，关闭页面/退出后清除。

const SESSION_KEY = 'trip_session_history_records'

function sessionStore(): Storage | null {
  try {
    if (typeof sessionStorage === 'undefined') return null
    return sessionStorage
  } catch {
    return null
  }
}

export function listSessionHistory(): TripHistoryRecord[] {
  const ss = sessionStore()
  if (!ss) return []
  try {
    const raw = ss.getItem(SESSION_KEY)
    const list = raw ? JSON.parse(raw) : []
    return Array.isArray(list) ? sortByUpdated(list) : []
  } catch {
    return []
  }
}

export function saveSessionHistory(record: TripHistoryRecord): void {
  const ss = sessionStore()
  if (!ss) return
  const list = listSessionHistory().filter((r) => r.id !== record.id)
  list.push(record)
  try {
    ss.setItem(SESSION_KEY, JSON.stringify(sortByUpdated(list)))
  } catch (e) {
    console.warn('[history] 写入会话历史失败', e)
  }
}

export function deleteSessionHistory(id: string): void {
  const ss = sessionStore()
  if (!ss) return
  try {
    ss.setItem(SESSION_KEY, JSON.stringify(listSessionHistory().filter((r) => r.id !== id)))
  } catch {
    /* ignore */
  }
}

export function clearSessionHistory(): void {
  const ss = sessionStore()
  if (!ss) return
  try {
    ss.removeItem(SESSION_KEY)
  } catch {
    /* ignore */
  }
}

// ============ 工具 ============

/** 生成一条新行程的 id */
export function generateTripId(): string {
  return `trip_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
}

/** 生成历史列表标题：城市 · 天数 · 日期范围 */
export function buildTripTitle(request?: TripFormData | null, plan?: TripPlan | null): string {
  const city = (request?.city || plan?.city || '').trim() || '未命名行程'
  const days = Number(request?.travel_days) || plan?.days?.length || 0
  const start = request?.start_date || plan?.start_date || ''
  const end = request?.end_date || plan?.end_date || ''
  let title = city
  if (days) title += ` · ${days}天`
  if (start) title += start === end || !end ? ` · ${start}` : ` · ${start} ~ ${end}`
  return title
}

function stamp(): string {
  const d = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}`
}

// ============ 导出 ============

export function buildHistoryFile(trips: TripHistoryRecord[]): HistoryFilePayload {
  return {
    format: HISTORY_FORMAT,
    schema: HISTORY_SCHEMA,
    app: HISTORY_APP,
    exportedAt: new Date().toISOString(),
    trips
  }
}

/** 保存 .triphist.json 文件（桌面直接下载；手机走系统分享面板，失败则预览兜底） */
export async function downloadHistoryFile(trips: TripHistoryRecord[], filename?: string) {
  const payload = buildHistoryFile(trips)
  const blob = new Blob([JSON.stringify(payload, null, 2)], {
    type: 'application/json;charset=utf-8'
  })
  await saveFile(blob, filename || `trip-history-${stamp()}.triphist.json`, '行程历史存档')
}

// ============ 识别与导入 ============

/**
 * 识别历史文件 / 文本并返回标准化后的行程记录列表。
 * 支持：标准历史文件（format=trip-planner-history + trips）、记录数组、
 * 单条记录、以及旧导出的纯 TripPlan（自动包装成第 1 版）。
 */
export function parseHistoryImport(text: string): TripHistoryRecord[] {
  const raw = (text || '').replace(/^\uFEFF/, '').trim()
  if (!raw) throw new Error('内容为空')
  let data: any
  try {
    data = JSON.parse(raw)
  } catch {
    throw new Error('不是有效的 JSON 文件')
  }
  const trips = extractTrips(data)
  if (!trips.length) throw new Error('没有识别到可用的行程记录')
  return trips
}

function extractTrips(data: any): TripHistoryRecord[] {
  // 1) 标准历史文件（format + trips；兼容只有 trips 的情况，但 format 若不匹配则拒绝）
  if (data && typeof data === 'object' && Array.isArray(data.trips)) {
    if (data.format && data.format !== HISTORY_FORMAT) {
      throw new Error(`无法识别：format=${String(data.format)}，不是行程历史文件`)
    }
    return data.trips.map((t: any, i: number) => normalizeRecord(t, i)).filter(Boolean) as TripHistoryRecord[]
  }
  // 2) 记录数组
  if (Array.isArray(data)) {
    return data.map((t: any, i: number) => normalizeRecord(t, i)).filter(Boolean) as TripHistoryRecord[]
  }
  // 3) 单条记录（带 versions / tripId）
  if (data && typeof data === 'object' && (Array.isArray(data.versions) || data.tripId)) {
    const one = normalizeRecord(data, 0)
    if (one) return [one]
  }
  // 4) 兼容旧版导出的纯 TripPlan
  if (data && typeof data === 'object' && Array.isArray(data.days) && (data.city || data.overall_suggestions)) {
    const now = new Date().toISOString()
    return [
      {
        id: generateTripId(),
        title: buildTripTitle(null, data as TripPlan),
        request: null,
        versions: [{ no: 1, plan: data as TripPlan, feedback: '', createdAt: now }],
        currentVersion: 1,
        createdAt: now,
        updatedAt: now
      }
    ]
  }
  const hasApkFormat = data && typeof data === 'object' && 'format' in data && data.format !== HISTORY_FORMAT
  throw new Error(
    hasApkFormat
      ? `无法识别：format=${String(data.format)}，不是行程历史文件`
      : '无法识别：缺少 format="trip-planner-history" 或 trips 字段'
  )
}

function normalizeRecord(raw: any, _idx = 0): TripHistoryRecord | null {
  if (!raw || typeof raw !== 'object') return null
  const now = new Date().toISOString()
  const versions: TripVersionRecord[] = []

  const fromPlan = (v: any): TripPlan | null => {
    if (v && Array.isArray(v.days)) return v as TripPlan
    return null
  }

  // versions 为数组：[{ no, plan, feedback, createdAt }] 或直接 [TripPlan]
  if (Array.isArray(raw.versions)) {
    for (const v of raw.versions) {
      const plan = fromPlan(v?.plan) || fromPlan(v)
      if (!plan) continue
      versions.push({
        no: Number(v?.no) || versions.length + 1,
        plan,
        feedback: typeof v?.feedback === 'string' ? v.feedback : '',
        createdAt: typeof v?.createdAt === 'string' && v.createdAt ? v.createdAt : now
      })
    }
  }
  // versions 为对象：{ "1": plan, "2": plan }
  if (!versions.length && raw.versions && typeof raw.versions === 'object') {
    for (const key of Object.keys(raw.versions)) {
      const plan = fromPlan(raw.versions[key])
      if (!plan) continue
      versions.push({
        no: Number(key) || versions.length + 1,
        plan,
        feedback: '',
        createdAt: now
      })
    }
  }
  if (!versions.length) return null

  // 重新按序号排序并重编号为 1..N，避免缺号/乱序
  versions.sort((a, b) => a.no - b.no)
  versions.forEach((v, i) => {
    v.no = i + 1
  })

  const lastPlan = versions[versions.length - 1].plan
  const request =
    raw.request && typeof raw.request === 'object' ? (raw.request as TripFormData) : null
  const rawCur = Number(raw.currentVersion)
  const cur = rawCur >= 1 && rawCur <= versions.length ? rawCur : versions.length
  const id = (typeof raw.id === 'string' && raw.id.trim()) || (typeof raw.tripId === 'string' && raw.tripId.trim()) || generateTripId()

  return {
    id,
    title: (typeof raw.title === 'string' && raw.title.trim()) || buildTripTitle(request, lastPlan),
    request,
    versions,
    currentVersion: cur,
    createdAt: (typeof raw.createdAt === 'string' && raw.createdAt) || versions[0].createdAt || now,
    updatedAt:
      (typeof raw.updatedAt === 'string' && raw.updatedAt) ||
      (typeof raw.exportedAt === 'string' && raw.exportedAt) ||
      versions[versions.length - 1].createdAt ||
      now
  }
}

function mergeVersions(a: TripVersionRecord[], b: TripVersionRecord[]): TripVersionRecord[] {
  const map = new Map<number, TripVersionRecord>()
  for (const v of a) map.set(v.no, v)
  for (const v of b) map.set(v.no, v)
  return [...map.values()].sort((x, y) => x.no - y.no)
}

/** 将解析出的记录合并进本地历史：同 id 按 updatedAt 取更新的一份，版本取并集 */
export async function importTripRecords(incoming: TripHistoryRecord[]): Promise<ImportResult> {
  const existing = await listTripHistory()
  const map = new Map(existing.map((r) => [r.id, r]))
  let added = 0
  let updated = 0
  let skipped = 0
  let totalVersions = 0
  const toSave: TripHistoryRecord[] = []

  for (const item of incoming) {
    totalVersions += item.versions.length
    const old = map.get(item.id)
    if (!old) {
      map.set(item.id, item)
      toSave.push(item)
      added++
    } else if ((item.updatedAt || '') > (old.updatedAt || '')) {
      const merged: TripHistoryRecord = {
        ...item,
        versions: mergeVersions(old.versions, item.versions),
        currentVersion: item.currentVersion || old.currentVersion
      }
      map.set(item.id, merged)
      toSave.push(merged)
      updated++
    } else {
      skipped++
    }
  }
  for (const rec of toSave) await saveTripHistory(rec)
  return { added, updated, skipped, totalVersions }
}

/** 一步完成：识别文本并导入 */
export async function importHistoryText(text: string): Promise<ImportResult> {
  const trips = parseHistoryImport(text)
  return importTripRecords(trips)
}
