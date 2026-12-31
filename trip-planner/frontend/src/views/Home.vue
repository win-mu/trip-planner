<template>
  <div class="home-container">
    <div class="home-inner">
      <!-- 页面标题 -->
      <header class="page-header">
        <div class="header-copy">
          <div class="eyebrow"><span class="eyebrow-dot"></span> AI TRIP PLANNER · 新行程</div>
          <h1 class="page-title">规划下一趟<span class="title-mark">旅程</span></h1>
          <p class="page-subtitle">填好目的地与偏好，AI 帮你安排景点、酒店、餐饮与预算</p>
        </div>
        <div class="header-chip"><span class="chip-dot"></span> 支持本地保存 · 云端跨设备同步</div>
      </header>

      <div class="home-grid">
        <section class="form-col">
    <a-card class="form-card" :bordered="false">
      <a-form
        :model="formData"
        layout="vertical"
        @finish="handleSubmit"
      >
        <!-- 第一步:目的地和日期 -->
        <div class="form-section">
          <div class="section-header" style="justify-content: space-between; flex-wrap: wrap; gap: 8px;">
            <div style="display:flex;align-items:center;gap:8px;">
              <span class="section-icon">📍</span>
              <span class="section-title">目的地与日期</span>
            </div>
            <a-button
              size="small"
              :type="voiceRecording && voiceMode === 'autofill' ? 'primary' : 'default'"
              :danger="voiceRecording && voiceMode === 'autofill'"
              :loading="voiceTranscribing && voiceMode === 'autofill'"
              :disabled="(voiceRecording || voiceTranscribing) && voiceMode !== 'autofill'"
              class="trip-voice-btn"
              @click="toggleTripVoice('autofill')"
            >
              {{ voiceRecording && voiceMode === 'autofill' ? '⏹ 停止录音' : '✨ 语音自动填表' }}
            </a-button>
          </div>

          <a-row :gutter="24">
            <a-col :span="8" :xs="24" :sm="24" :md="8">
              <a-form-item name="city" :rules="[{ required: true, message: '请输入目的地城市' }]">
                <template #label>
                  <span class="form-label">目的地城市</span>
                </template>
                <a-input
                  v-model:value="formData.city"
                  placeholder="例如: 北京"
                  size="large"
                  class="custom-input"
                >
                  <template #prefix>
                    <span style="color: var(--accent);">🏙️</span>
                  </template>
                </a-input>
              </a-form-item>
            </a-col>
            <a-col :span="6" :xs="12" :sm="12" :md="6">
              <a-form-item name="start_date" :rules="[{ required: true, message: '请选择开始日期' }]">
                <template #label>
                  <span class="form-label">开始日期</span>
                </template>
                <a-date-picker
                  v-model:value="formData.start_date"
                  style="width: 100%"
                  size="large"
                  class="custom-input"
                  placeholder="选择日期"
                  @change="markTouched('dates')"
                />
              </a-form-item>
            </a-col>
            <a-col :span="6" :xs="12" :sm="12" :md="6">
              <a-form-item name="end_date" :rules="[{ required: true, message: '请选择结束日期' }]">
                <template #label>
                  <span class="form-label">结束日期</span>
                </template>
                <a-date-picker
                  v-model:value="formData.end_date"
                  style="width: 100%"
                  size="large"
                  class="custom-input"
                  placeholder="选择日期"
                  @change="markTouched('dates')"
                />
              </a-form-item>
            </a-col>
            <a-col :span="4" :xs="24" :sm="24" :md="4">
              <a-form-item>
                <template #label>
                  <span class="form-label">旅行天数</span>
                </template>
                <div class="days-display-compact">
                  <span class="days-value">{{ formData.travel_days }}</span>
                  <span class="days-unit">天</span>
                </div>
              </a-form-item>
            </a-col>
          </a-row>
        </div>

        <!-- 第二步:偏好设置 -->
        <div class="form-section">
          <div class="section-header">
            <span class="section-icon">⚙️</span>
            <span class="section-title">偏好设置</span>
          </div>

          <a-row :gutter="24">
            <a-col :span="8" :xs="24" :sm="8" :md="8">
              <a-form-item name="transportation">
                <template #label>
                  <span class="form-label">交通方式</span>
                </template>
                <a-select v-model:value="formData.transportation" size="large" class="custom-select" @change="markTouched('transportation')">
                  <a-select-option value="公共交通">🚇 公共交通</a-select-option>
                  <a-select-option value="自驾">🚗 自驾</a-select-option>
                  <a-select-option value="步行">🚶 步行</a-select-option>
                  <a-select-option value="混合">🔀 混合</a-select-option>
                </a-select>
              </a-form-item>
            </a-col>
            <a-col :span="8" :xs="24" :sm="8" :md="8">
              <a-form-item name="accommodation">
                <template #label>
                  <span class="form-label">住宿偏好</span>
                </template>
                <a-select v-model:value="formData.accommodation" size="large" class="custom-select" @change="markTouched('accommodation')">
                  <a-select-option value="经济型酒店">💰 经济型酒店</a-select-option>
                  <a-select-option value="舒适型酒店">🏨 舒适型酒店</a-select-option>
                  <a-select-option value="豪华酒店">⭐ 豪华酒店</a-select-option>
                  <a-select-option value="民宿">🏡 民宿</a-select-option>
                </a-select>
              </a-form-item>
            </a-col>
            <a-col :span="8" :xs="24" :sm="8" :md="8">
              <a-form-item name="people_count">
                <template #label>
                  <span class="form-label">出行人数</span>
                </template>
                <a-input-number
                  v-model:value="formData.people_count"
                  :min="1"
                  :max="20"
                  size="large"
                  class="custom-input"
                  style="width: 100%"
                  @change="markTouched('people_count')"
                >
                  <template #addonAfter>人</template>
                </a-input-number>
              </a-form-item>
            </a-col>
          </a-row>
          <a-row :gutter="24">
            <a-col :span="24">
              <a-form-item name="preferences">
                <template #label>
                  <span class="form-label">旅行偏好</span>
                </template>
                <div class="preference-tags">
                  <a-checkbox-group v-model:value="formData.preferences" class="custom-checkbox-group" @change="markTouched('preferences')">
                    <a-checkbox value="历史文化" class="preference-tag">🏛️ 历史文化</a-checkbox>
                    <a-checkbox value="自然风光" class="preference-tag">🏞️ 自然风光</a-checkbox>
                    <a-checkbox value="美食" class="preference-tag">🍜 美食</a-checkbox>
                    <a-checkbox value="购物" class="preference-tag">🛍️ 购物</a-checkbox>
                    <a-checkbox value="艺术" class="preference-tag">🎨 艺术</a-checkbox>
                    <a-checkbox value="休闲" class="preference-tag">☕ 休闲</a-checkbox>
                  </a-checkbox-group>
                </div>
              </a-form-item>
            </a-col>
          </a-row>
        </div>

        <!-- 第三步:预算与计价 -->
        <div class="form-section">
          <div class="section-header">
            <span class="section-icon">💰</span>
            <span class="section-title">预算与计价</span>
          </div>

          <a-row :gutter="24">
            <a-col :span="8" :xs="24" :sm="8" :md="8">
              <a-form-item name="origin">
                <template #label>
                  <span class="form-label">出发地</span>
                </template>
                <a-input
                  v-model:value="formData.origin"
                  placeholder="例如: 上海（用于估算往返交通）"
                  size="large"
                  class="custom-input"
                  allow-clear
                >
                  <template #prefix>
                    <span style="color: var(--accent);">🚩</span>
                  </template>
                </a-input>
              </a-form-item>
            </a-col>
            <a-col :span="8" :xs="24" :sm="8" :md="8">
              <a-form-item name="budget_level">
                <template #label>
                  <span class="form-label">预算档位</span>
                </template>
                <a-select v-model:value="formData.budget_level" size="large" class="custom-select" @change="markTouched('budget_level')">
                  <a-select-option value="经济">💰 经济（青旅 / 快捷酒店）</a-select-option>
                  <a-select-option value="舒适">💵 舒适（中端酒店）</a-select-option>
                  <a-select-option value="豪华">💎 豪华（高端酒店）</a-select-option>
                </a-select>
              </a-form-item>
            </a-col>
            <a-col :span="8" :xs="24" :sm="8" :md="8">
              <a-form-item name="price_type">
                <template #label>
                  <span class="form-label">计价口径</span>
                </template>
                <a-radio-group v-model:value="formData.price_type" size="large" class="budget-radio-group" @change="markTouched('price_type')">
                  <a-radio-button value="总价">总价</a-radio-button>
                  <a-radio-button value="人均">人均</a-radio-button>
                </a-radio-group>
              </a-form-item>
            </a-col>
          </a-row>

          <a-row :gutter="24">
            <a-col :span="8" :xs="24" :sm="8" :md="8">
              <a-form-item name="food_preference">
                <template #label>
                  <span class="form-label">餐饮偏好</span>
                </template>
                <a-input
                  v-model:value="formData.food_preference"
                  placeholder="例如: 本地特色、清淡、不吃辣"
                  size="large"
                  class="custom-input"
                  allow-clear
                />
              </a-form-item>
            </a-col>
            <a-col :span="8" :xs="12" :sm="8" :md="8">
              <a-form-item name="include_hotel">
                <template #label>
                  <span class="form-label">住宿费计入预算</span>
                </template>
                <div class="budget-switch-row">
                  <a-switch v-model:checked="formData.include_hotel" @change="markTouched('include_hotel')" />
                  <span class="budget-switch-text">
                    {{ formData.include_hotel ? '含酒店住宿' : '不含住宿' }}
                  </span>
                </div>
              </a-form-item>
            </a-col>
            <a-col :span="8" :xs="12" :sm="8" :md="8">
              <a-form-item name="include_ticket">
                <template #label>
                  <span class="form-label">门票计入预算</span>
                </template>
                <div class="budget-switch-row">
                  <a-switch v-model:checked="formData.include_ticket" @change="markTouched('include_ticket')" />
                  <span class="budget-switch-text">
                    {{ formData.include_ticket ? '含景点门票' : '不含门票' }}
                  </span>
                </div>
              </a-form-item>
            </a-col>
          </a-row>
        </div>

        <!-- 第四步:额外要求 -->
        <div class="form-section">
          <div class="section-header" style="justify-content: space-between;">
            <div style="display:flex;align-items:center;gap:8px;">
              <span class="section-icon">💬</span>
              <span class="section-title">额外要求</span>
            </div>
            <a-button
              size="small"
              :type="voiceRecording && voiceMode === 'extra' ? 'primary' : 'default'"
              :danger="voiceRecording && voiceMode === 'extra'"
              :loading="voiceTranscribing && voiceMode === 'extra'"
              :disabled="(voiceRecording || voiceTranscribing) && voiceMode !== 'extra'"
              class="trip-voice-btn"
              @click="toggleTripVoice('extra')"
            >
              {{ voiceRecording && voiceMode === 'extra' ? '⏹ 停止录音' : '🎙️ 语音输入' }}
            </a-button>
          </div>

          <a-form-item name="free_text_input">
            <a-textarea
              v-model:value="formData.free_text_input"
              placeholder="请输入您的额外要求,例如:想去看升旗、需要无障碍设施、对海鲜过敏等..."
              :rows="3"
              size="large"
              class="custom-textarea"
            />
          </a-form-item>
        </div>

        <!-- 提交按钮 -->
        <a-form-item>
          <a-button
            type="primary"
            html-type="submit"
            :loading="loading"
            size="large"
            block
            class="submit-button"
          >
            <template v-if="!loading">
              <span class="button-icon">🚀</span>
              <span>开始规划我的旅行</span>
            </template>
            <template v-else>
              <span>正在生成中...</span>
            </template>
          </a-button>
        </a-form-item>

        <!-- 本地保存说明 -->
        <p class="local-save-tip">
          💾 生成后请在结果页点「确认行程」：下载到本地并保存历史记录，或仅保留本次登录的历史记录（未确认前本网站记录仅本次登入）
        </p>

        <!-- 加载进度条 -->
        <a-form-item v-if="loading">
          <div class="loading-container">
            <a-progress
              :percent="loadingProgress"
              status="active"
              :stroke-color="{
                '0%': '#667eea',
                '100%': '#764ba2',
              }"
              :stroke-width="10"
            />
            <p class="loading-status">
              {{ loadingStatus }}
            </p>
          </div>
        </a-form-item>
      </a-form>
          </a-card>
        </section>

        <!-- 右侧：实时预览 / 数据卡片 / AI 说明 -->
        <aside class="side-col">
          <div class="spotlight-card">
            <div class="spotlight-top">
              <span class="pill-lime">实时预览</span>
              <span class="pill-gray">{{ formData.travel_days }} 天行程</span>
            </div>
            <div class="spotlight-title">{{ formData.city || '目的地待定' }}</div>
            <div class="spotlight-sub">{{ dateRangeText }}</div>
            <div class="spotlight-rows">
              <div class="spotlight-row">
                <span class="row-label">同行人数</span>
                <span class="row-val">{{ formData.people_count }} 人</span>
              </div>
              <div class="spotlight-row">
                <span class="row-label">交通 / 住宿</span>
                <span class="row-val">{{ formData.transportation }} · {{ formData.accommodation }}</span>
              </div>
              <div class="spotlight-row">
                <span class="row-label">预算档位</span>
                <span class="row-val">{{ formData.budget_level }} · {{ formData.price_type }}计价</span>
              </div>
            </div>
            <div class="spotlight-tags">
              <span v-for="p in formData.preferences" :key="p" class="mini-tag">{{ p }}</span>
              <span v-if="!formData.preferences.length" class="mini-tag muted">未选择偏好</span>
            </div>
            <div class="spotlight-foot">
              <span class="pill-soft">{{ formData.free_text_input ? '已填写额外要求' : '暂无额外要求' }}</span>
              <a class="review-link" @click="scrollToSubmit">Review ↗</a>
            </div>
          </div>

          <div class="stat-grid">
            <div class="stat-card">
              <div class="stat-label">行程天数</div>
              <div class="stat-num">{{ formData.travel_days }}</div>
              <div class="stat-sub">Days</div>
            </div>
            <div class="stat-card">
              <div class="stat-label">同行人数</div>
              <div class="stat-num">{{ formData.people_count }}</div>
              <div class="stat-sub">People</div>
            </div>
            <div class="stat-card">
              <div class="stat-label">修订版本</div>
              <div class="stat-num">5</div>
              <div class="stat-sub">Versions</div>
            </div>
          </div>

          <div class="analysis-card">
            <div class="analysis-title"><span class="spark">✦</span> AI 将为你完成</div>
            <ul class="analysis-list">
              <li>按偏好推荐每日景点与游览顺序</li>
              <li>估算门票、住宿、餐饮与交通预算</li>
              <li>附天气信息与景点地图</li>
              <li>不满意可继续生成第 2~5 版</li>
            </ul>
          </div>
        </aside>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import { message, Modal } from 'ant-design-vue'
message.config({ top: '68px', maxCount: 2 })
import { generateTripPlan, generateTripPlanStream, transcribeTripAudio, type TripStreamEvent } from '@/services/api'
import { startWavRecording, type WavRecorderSession } from '@/services/wavRecorder'
import { generateTripId } from '@/services/history'
import type { TripFormData } from '@/types'
import dayjs, { type Dayjs } from 'dayjs'

const router = useRouter()
const loading = ref(false)
const loadingProgress = ref(0)
const loadingStatus = ref('')
const voiceRecording = ref(false)
const voiceTranscribing = ref(false)
const voiceMode = ref<'autofill' | 'extra' | null>(null)
const userTouched = reactive<Record<string, boolean>>({})
const markTouched = (field: string) => {
  userTouched[field] = true
}
let tripWavSession: WavRecorderSession | null = null
let tripVoiceAutoStopTimer: ReturnType<typeof setTimeout> | null = null

const cnNumToInt = (s: string): number => {
  if (/^\d+$/.test(s)) return parseInt(s, 10)
  const map: Record<string, number> = {
    一: 1, 二: 2, 两: 2, 俩: 2, 三: 3, 四: 4, 五: 5,
    六: 6, 七: 7, 八: 8, 九: 9, 十: 10,
  }
  if (s in map) return map[s]
  if (s.startsWith('十') && s.length === 2 && s[1] in map) return 10 + map[s[1]]
  if (s.length === 2 && s[0] in map && s[1] === '十') return map[s[0]] * 10
  return 0
}

const applyVoiceTranscript = (text: string, mode: 'autofill' | 'extra') => {
  const clean = text.trim()
  if (!clean) return

  // 正常语音输入模式：仅转文字填入「额外要求」，不触碰其他任何表单字段
  if (mode === 'extra') {
    formData.free_text_input = formData.free_text_input
      ? `${formData.free_text_input} ${clean}`
      : clean
    message.success('语音已转文字填入额外要求')
    return
  }

  // 语音自动填表模式：优先以用户自己已填/已选为准，仅自动填充未填/未手选的项
  const filled: string[] = []

  // 1) 出发地（为空才填）
  if (!formData.origin.trim()) {
    const originMatch = clean.match(/从([\u4e00-\u9fa5]{2,5})(?:出发|起飞|坐高铁|坐火车|开车|去|到)/)
    if (originMatch?.[1]) {
      formData.origin = originMatch[1]
      filled.push(`出发地:${originMatch[1]}`)
    }
  }

  // 2) 目的地城市（为空才填）
  if (!formData.city.trim()) {
    const cityMatch =
      clean.match(/(?:去|到|游|想去|打算去|准备去)([\u4e00-\u9fa5]{2,5}?)(?:玩|旅游|旅行|出差|逛|待|自由行|\d|[一二两三四五六七八九十]+[天日]|周|，|。|！|$)/) ||
      clean.match(/([\u4e00-\u9fa5]{2,5}?)(?:\d|[一二两三四五六七八九十]+)[天日]游/)
    if (cityMatch?.[1] && !/^(那儿|那里|哪里|哪儿|那边|这儿|这边)$/.test(cityMatch[1])) {
      formData.city = cityMatch[1]
      filled.push(`目的地:${cityMatch[1]}`)
    }
  }

  // 3) 出发日期与天数（用户尚未选日期才自动填）
  let parsedStart: Dayjs | null = null
  const dateMd = clean.match(/(\d{1,2})月(\d{1,2})[日号]/)
  if (dateMd) {
    const now = dayjs()
    let candidate = dayjs(`${now.year()}-${dateMd[1].padStart(2, '0')}-${dateMd[2].padStart(2, '0')}`)
    if (candidate.isValid()) {
      if (candidate.isBefore(now.startOf('day'))) candidate = candidate.add(1, 'year')
      parsedStart = candidate
    }
  } else if (/大后天/.test(clean)) {
    parsedStart = dayjs().add(3, 'day')
  } else if (/后天/.test(clean)) {
    parsedStart = dayjs().add(2, 'day')
  } else if (/明天/.test(clean)) {
    parsedStart = dayjs().add(1, 'day')
  } else if (/下周/.test(clean)) {
    parsedStart = dayjs().add(7, 'day')
  }

  let parsedDays = 0
  if (/一周|一个星期|一礼拜/.test(clean)) {
    parsedDays = 7
  } else if (/周末/.test(clean)) {
    parsedDays = 2
  } else {
    const dm = clean.match(/(\d{1,2}|[一二两三四五六七八九十]{1,2})\s*(?:天|日)/)
    if (dm) parsedDays = cnNumToInt(dm[1])
  }

  if (!userTouched.dates) {
    if (parsedStart) {
      formData.start_date = parsedStart
      filled.push(`出发:${parsedStart.format('MM-DD')}`)
    }
    if (parsedDays >= 1 && parsedDays <= 30) {
      const baseStart = parsedStart || formData.start_date || dayjs().add(1, 'day')
      formData.start_date = baseStart
      formData.end_date = baseStart.add(parsedDays - 1, 'day')
      formData.travel_days = parsedDays
      filled.push(`${parsedDays}天`)
    } else if (parsedStart && formData.travel_days >= 1) {
      formData.end_date = parsedStart.add(formData.travel_days - 1, 'day')
    }
  }

  // 4) 出行人数（用户未手动修改才填）
  if (!userTouched.people_count) {
    let parsedPeople = 0
    if (/一家三口/.test(clean)) parsedPeople = 3
    else if (/一家四口/.test(clean)) parsedPeople = 4
    else if (/情侣|夫妻|两个人|两人|俩人/.test(clean)) parsedPeople = 2
    else if (/独自|一个人|单人/.test(clean)) parsedPeople = 1
    else {
      const pm = clean.match(/(\d{1,2}|[一二两俩三四五六七八九十])\s*(?:个人|人|位)/)
      if (pm) parsedPeople = cnNumToInt(pm[1])
    }
    if (parsedPeople >= 1 && parsedPeople <= 20) {
      formData.people_count = parsedPeople
      filled.push(`${parsedPeople}人`)
    }
  }

  // 5) 交通方式（用户未手动选才填）
  if (!userTouched.transportation) {
    if (/自驾|开车|租车/.test(clean)) {
      formData.transportation = '自驾'
      filled.push('自驾')
    } else if (/步行|徒步/.test(clean)) {
      formData.transportation = '步行'
      filled.push('步行')
    } else if (/打车|网约车|包车|混合/.test(clean)) {
      formData.transportation = '混合'
      filled.push('混合交通')
    } else if (/公共交通|地铁|公交/.test(clean)) {
      formData.transportation = '公共交通'
      filled.push('公共交通')
    }
  }

  // 6) 住宿偏好与预算档位（分别校验用户是否手动选过）
  if (/民宿|客栈/.test(clean)) {
    if (!userTouched.accommodation) {
      formData.accommodation = '民宿'
      filled.push('民宿')
    }
  } else if (/豪华|五星|高档|高端/.test(clean)) {
    if (!userTouched.accommodation) formData.accommodation = '豪华酒店'
    if (!userTouched.budget_level) {
      formData.budget_level = '豪华'
      filled.push('豪华档')
    }
  } else if (/穷游|省钱|经济|快捷|青旅|便宜/.test(clean)) {
    if (!userTouched.accommodation) formData.accommodation = '经济型酒店'
    if (!userTouched.budget_level) {
      formData.budget_level = '经济'
      filled.push('经济档')
    }
  } else if (/舒适|中档|中等/.test(clean)) {
    if (!userTouched.accommodation) formData.accommodation = '舒适型酒店'
    if (!userTouched.budget_level) {
      formData.budget_level = '舒适'
      filled.push('舒适档')
    }
  }

  // 7) 旅行偏好标签（用户未手动勾选时才自动填）
  if (!userTouched.preferences && (!formData.preferences || formData.preferences.length === 0)) {
    const prefRules: Array<[string, RegExp]> = [
      ['历史文化', /历史|文化|古迹|博物馆|古城|古镇|人文/],
      ['自然风光', /自然|风光|风景|山水|海边|看海|爬山|公园|草原/],
      ['美食', /美食|小吃|吃货|餐厅|特色菜|火锅|海鲜|夜市/],
      ['购物', /购物|逛街|买买买|商场|免税/],
      ['艺术', /艺术|展览|美术馆|文艺|摄影|拍照/],
      ['休闲', /休闲|放松|慢游|度假|咖啡|发呆/],
    ]
    const matched: string[] = []
    for (const [label, re] of prefRules) {
      if (re.test(clean)) matched.push(label)
    }
    if (matched.length) {
      formData.preferences = matched
      filled.push(`偏好:${matched.join('/')}`)
    }
  }

  // 8) 餐饮偏好与计价开关（仅未填/未手选时自动填）
  if (!formData.food_preference.trim()) {
    const foodTags = ['不吃辣', '爱吃辣', '微辣', '清淡', '海鲜', '火锅', '本地特色', '当地特色', '素食', '小吃']
      .filter((t) => clean.includes(t))
    if (foodTags.length) {
      formData.food_preference = foodTags.join('、')
      filled.push(`餐饮:${formData.food_preference}`)
    }
  }
  if (!userTouched.include_hotel && /不含住宿|不住酒店|自己订酒店|自己订房/.test(clean)) {
    formData.include_hotel = false
    filled.push('不含住宿')
  }
  if (!userTouched.include_ticket && /不含门票|不要门票/.test(clean)) {
    formData.include_ticket = false
    filled.push('不含门票')
  }
  if (!userTouched.price_type) {
    if (/人均/.test(clean)) formData.price_type = '人均'
    else if (/总价/.test(clean)) formData.price_type = '总价'
  }

  const summary = filled.length
    ? `已自动填写：${filled.join(' · ')}（您已手动填写/选择的项保持不变）`
    : '相关表单项均已填写或未匹配到新字段'

  Modal.confirm({
    title: '✨ 语音自动填写完成',
    content: `${summary}\n\n识别原文：「${clean}」\n\n是否同时将这段语音原文放入「额外要求」？`,
    okText: '放入额外要求',
    cancelText: '不需要',
    onOk: () => {
      formData.free_text_input = formData.free_text_input
        ? `${formData.free_text_input} ${clean}`
        : clean
      message.success('已放入额外要求')
    },
  })
}

const stopTripVoice = async () => {
  if (tripVoiceAutoStopTimer) {
    clearTimeout(tripVoiceAutoStopTimer)
    tripVoiceAutoStopTimer = null
  }
  const sess = tripWavSession
  const activeMode = voiceMode.value || 'extra'
  tripWavSession = null
  voiceRecording.value = false
  if (!sess) {
    voiceMode.value = null
    return
  }
  voiceTranscribing.value = true
  try {
    const blob = await sess.stop()
    if (!blob || !blob.size) {
      message.warning('未录到有效声音，请靠近麦克风重试')
      return
    }
    const text = await transcribeTripAudio(blob, 'voice.wav')
    if (text) {
      applyVoiceTranscript(text, activeMode)
    } else {
      message.warning('未识别到有效语音内容，请靠近麦克风重试')
    }
  } catch (e: any) {
    message.warning(e?.response?.data?.detail || e?.message || '语音识别失败')
  } finally {
    voiceTranscribing.value = false
    voiceMode.value = null
  }
}

const startTripMediaFallback = async (mode: 'autofill' | 'extra') => {
  try {
    tripWavSession = await startWavRecording()
    voiceMode.value = mode
    voiceRecording.value = true
    tripVoiceAutoStopTimer = setTimeout(() => {
      if (tripWavSession) stopTripVoice()
    }, 30000)
    const tip = mode === 'autofill'
      ? '正在录音（自动填表模式），说完点击「停止录音」（最长30秒）'
      : '正在录音（仅填额外要求），说完点击「停止录音」（最长30秒）'
    message.info(tip)
  } catch (err: any) {
    tripWavSession = null
    voiceRecording.value = false
    voiceMode.value = null
    const isWeChat = /MicroMessenger/i.test(navigator.userAgent)
    message.warning(
      isWeChat
        ? '微信内置浏览器未授予网页麦克风权限，建议点右上角「···」用系统浏览器打开'
        : `无法启动麦克风（${err?.name || err?.message || '权限被拒'}），请在浏览器地址栏允许麦克风权限`,
      5,
    )
  }
}

const toggleTripVoice = async (mode: 'autofill' | 'extra') => {
  if (voiceRecording.value) {
    await stopTripVoice()
    return
  }
  await startTripMediaFallback(mode)
}

type TripFormState = Omit<
  TripFormData,
  | 'start_date'
  | 'end_date'
  | 'origin'
  | 'budget_level'
  | 'price_type'
  | 'food_preference'
  | 'include_hotel'
  | 'include_ticket'
> & {
  start_date: Dayjs | null
  end_date: Dayjs | null
  people_count: number
  origin: string
  budget_level: string
  price_type: string
  food_preference: string
  include_hotel: boolean
  include_ticket: boolean
}

const formData = reactive<TripFormState>({
  city: '',
  start_date: dayjs().add(1, 'day'),
  end_date: dayjs().add(3, 'day'),
  travel_days: 3,
  transportation: '公共交通',
  accommodation: '经济型酒店',
  preferences: [],
  free_text_input: '',
  people_count: 1,
  origin: '',
  budget_level: '舒适',
  price_type: '总价',
  food_preference: '',
  include_hotel: true,
  include_ticket: true
})

const dateRangeText = computed(() => {
  if (formData.start_date && formData.end_date) {
    return `${formData.start_date.format('YYYY-MM-DD')} → ${formData.end_date.format('YYYY-MM-DD')}`
  }
  return '选择开始与结束日期'
})

// 点击右侧预览卡的 Review 链接：滚动到提交按钮
const scrollToSubmit = () => {
  document.querySelector('.submit-button')?.scrollIntoView({ behavior: 'smooth', block: 'center' })
}

// 监听日期变化,自动计算旅行天数
watch([() => formData.start_date, () => formData.end_date], ([start, end]) => {
  if (start && end) {
    const days = end.diff(start, 'day') + 1
    if (days > 0 && days <= 30) {
      formData.travel_days = days
    } else if (days > 30) {
      message.warning('旅行天数不能超过30天')
      formData.end_date = null
    } else {
      message.warning('结束日期不能早于开始日期')
      formData.end_date = null
    }
  }
})

const handleSubmit = async () => {
  if (!formData.start_date || !formData.end_date) {
    message.error('请选择日期')
    return
  }

  loading.value = true
  loadingProgress.value = 6
  loadingStatus.value = '🚀 正在连接多智能体规划引擎...'

  // 轻微心跳推进，防止单阶段等待过久显得卡顿
  const progressInterval = setInterval(() => {
    if (loadingProgress.value < 92) {
      loadingProgress.value += 1
    }
  }, 1500)

  const handleStreamEvent = (ev: TripStreamEvent) => {
    if (ev.message) loadingStatus.value = ev.message
    if (ev.type === 'stage' && ev.step === 'parallel_search') {
      loadingProgress.value = Math.max(loadingProgress.value, 14)
    } else if (ev.type === 'attractions') {
      loadingProgress.value = Math.max(loadingProgress.value, 34)
    } else if (ev.type === 'weather') {
      loadingProgress.value = Math.max(loadingProgress.value, 48)
    } else if (ev.type === 'hotels') {
      loadingProgress.value = Math.max(loadingProgress.value, 60)
    } else if (ev.type === 'stage' && ev.step === 'itinerary') {
      loadingProgress.value = Math.max(loadingProgress.value, 68)
    } else if (ev.type === 'itinerary') {
      loadingProgress.value = Math.max(loadingProgress.value, 84)
    } else if (ev.type === 'stage' && ev.step === 'budget') {
      loadingProgress.value = Math.max(loadingProgress.value, 90)
    } else if (ev.type === 'done') {
      loadingProgress.value = 100
    }
  }

  try {
    const requestData: TripFormData = {
      city: formData.city,
      start_date: formData.start_date.format('YYYY-MM-DD'),
      end_date: formData.end_date.format('YYYY-MM-DD'),
      travel_days: formData.travel_days,
      transportation: formData.transportation,
      accommodation: formData.accommodation,
      preferences: formData.preferences,
      free_text_input: formData.free_text_input,
      people_count: formData.people_count,
      origin: formData.origin.trim(),
      budget_level: formData.budget_level,
      price_type: formData.price_type,
      food_preference: formData.food_preference.trim(),
      include_hotel: formData.include_hotel,
      include_ticket: formData.include_ticket
    }

    let response
    try {
      response = await generateTripPlanStream(requestData, handleStreamEvent)
    } catch (streamErr: any) {
      // 401 或限流错误直接抛出，其余流式异常自动降级到同步接口兜底
      const errText = String(streamErr?.message || '')
      if (errText.includes('登录') || errText.includes('频繁') || errText.includes('429')) {
        throw streamErr
      }
      loadingStatus.value = '🔄 流式连接波动，已自动切换标准通道继续规划...'
      response = await generateTripPlan(requestData)
    }

    clearInterval(progressInterval)
    loadingProgress.value = 100
    loadingStatus.value = '✅ 完成!'

    if (response.success && response.data) {
      // 保存到sessionStorage（plan=当前展示, request=原始请求供修订用, versions=多版本）
      sessionStorage.setItem('tripPlan', JSON.stringify(response.data))
      sessionStorage.setItem('tripRequest', JSON.stringify(requestData))
      sessionStorage.setItem('tripVersions', JSON.stringify({ 1: response.data }))

      // 只写入本次会话数据；生成后不自动持久保存，需在结果页点「确认行程」选择处理方式
      const now = new Date().toISOString()
      sessionStorage.setItem('tripId', generateTripId())
      sessionStorage.removeItem('tripFromHistory')
      sessionStorage.setItem('tripVersionFeedbacks', JSON.stringify({}))
      sessionStorage.setItem('tripVersionTimes', JSON.stringify({ 1: now }))
      sessionStorage.setItem('tripVersionCurrent', '1')

      message.success('旅行计划生成成功!')

      // 短暂延迟后跳转
      setTimeout(() => {
        router.push('/result')
      }, 500)
    } else {
      message.error(response.message || '生成失败')
    }
  } catch (error: any) {
    clearInterval(progressInterval)
    message.error(error.message || '生成旅行计划失败,请稍后重试')
  } finally {
    setTimeout(() => {
      loading.value = false
      loadingProgress.value = 0
      loadingStatus.value = ''
    }, 1000)
  }
}
</script>

<style scoped>
.home-container {
  min-height: 100vh;
  background: transparent;
  position: relative;
}

.home-inner {
  max-width: 1280px;
  margin: 0 auto;
}

/* ============ 页头 ============ */
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 20px;
  flex-wrap: wrap;
  margin-bottom: 24px;
}

.eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--muted);
  text-transform: uppercase;
}

.eyebrow-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--accent-2);
  box-shadow: 0 0 0 4px rgba(134, 211, 160, 0.2);
}

.page-title {
  font-size: 40px;
  font-weight: 800;
  letter-spacing: -0.5px;
  color: var(--text);
  margin: 12px 0 8px;
  line-height: 1.15;
}

.title-mark {
  color: var(--accent-text);
  margin-left: 8px;
}

.page-subtitle {
  margin: 0;
  font-size: 14px;
  color: var(--muted);
  line-height: 1.6;
}

.header-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  border-radius: 999px;
  background: var(--card);
  border: 1px solid var(--line);
  color: var(--text-2);
  font-size: 12px;
  white-space: nowrap;
}

.chip-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--accent-2);
  box-shadow: 0 0 8px rgba(134, 211, 160, 0.6);
}

/* ============ 两栏布局 ============ */
.home-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 360px;
  gap: 20px;
  align-items: start;
}

/* ============ 表单卡片 ============ */
.form-card {
  border-radius: var(--radius-xl) !important;
  background: var(--card) !important;
  animation: fadeInUp 0.5s ease-out;
}

.form-card :deep(.ant-card-body) {
  padding: 24px;
}

.form-section {
  margin-bottom: 18px;
  padding: 18px;
  background: var(--card-2);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  transition: border-color 0.2s ease;
}

.form-section:hover {
  border-color: var(--line-strong);
}

.section-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--line);
}

.section-icon {
  font-size: 16px;
}

.section-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--text);
  letter-spacing: 0.2px;
}

.form-label {
  font-size: 12px;
  font-weight: 500;
  color: var(--muted);
}

/* 输入框微调 */
.custom-input :deep(.ant-input),
.custom-input :deep(.ant-input-affix-wrapper),
.custom-input :deep(.ant-picker),
.custom-input :deep(.ant-input-number),
.custom-select :deep(.ant-select-selector),
.custom-textarea :deep(.ant-input) {
  background: #ffffff !important;
  border-radius: 12px !important;
}

/* 天数胶囊 */
.days-display-compact {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 40px;
  padding: 8px 16px;
  background: var(--accent-soft);
  border: 1px solid rgba(134, 211, 160, 0.38);
  border-radius: 12px;
  color: var(--accent-text);
}

.days-display-compact .days-value {
  font-size: 22px;
  font-weight: 800;
  margin-right: 4px;
  line-height: 1;
}

.days-display-compact .days-unit {
  font-size: 12px;
  opacity: 0.85;
}

/* 偏好标签：做成可勾选的胶囊 */
.preference-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.custom-checkbox-group {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  width: 100%;
}

.preference-tag :deep(.ant-checkbox-wrapper) {
  margin: 0 !important;
  display: inline-flex;
  align-items: center;
  padding: 8px 15px;
  border: 1px solid var(--line-strong);
  border-radius: 999px;
  background: #ffffff;
  color: var(--text-2);
  font-size: 13px;
  line-height: 1.3;
  transition: all 0.18s ease;
  user-select: none;
}

.preference-tag :deep(.ant-checkbox) {
  display: none;
}

.preference-tag :deep(.ant-checkbox-wrapper:hover) {
  border-color: var(--accent-2);
  color: var(--text);
}

.preference-tag :deep(.ant-checkbox-wrapper-checked) {
  background: var(--accent) !important;
  border-color: var(--accent) !important;
  color: var(--accent-ink) !important;
  font-weight: 700;
}

.preference-tag :deep(.ant-checkbox-wrapper-checked:hover) {
  color: var(--accent-ink) !important;
}

/* 预算与计价：分段按钮 + 开关行 */
.budget-radio-group {
  display: flex;
  width: 100%;
}

.budget-radio-group :deep(.ant-radio-button-wrapper) {
  flex: 1;
  height: 40px;
  line-height: 38px;
  text-align: center;
  padding: 0 10px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-2);
  background: #ffffff;
  border-color: var(--line-strong);
}

.budget-radio-group :deep(.ant-radio-button-wrapper:first-child) {
  border-start-start-radius: 12px;
  border-end-start-radius: 12px;
}

.budget-radio-group :deep(.ant-radio-button-wrapper:last-child) {
  border-start-end-radius: 12px;
  border-end-end-radius: 12px;
}

.budget-radio-group :deep(.ant-radio-button-wrapper-checked) {
  background: var(--accent) !important;
  border-color: var(--accent) !important;
  color: var(--accent-ink) !important;
}

.budget-radio-group :deep(.ant-radio-button-wrapper-checked::before) {
  background-color: transparent !important;
}

.budget-switch-row {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 40px;
}

.budget-switch-text {
  font-size: 13px;
  color: var(--text-2);
  line-height: 1.4;
}

/* 提交按钮 */
.submit-button {
  height: 54px;
  border-radius: 999px !important;
  font-size: 16px;
  font-weight: 800;
  letter-spacing: 0.3px;
  background: var(--accent) !important;
  color: var(--accent-ink) !important;
  border: none !important;
  box-shadow: 0 12px 26px rgba(134, 211, 160, 0.32);
  transition: transform 0.18s ease, box-shadow 0.18s ease, background 0.18s ease;
}

.submit-button:hover {
  transform: translateY(-1px);
  background: var(--accent-3) !important;
  color: var(--accent-ink) !important;
  box-shadow: 0 16px 32px rgba(134, 211, 160, 0.4);
}

.submit-button:active {
  transform: translateY(0);
}

.button-icon {
  margin-right: 8px;
  font-size: 18px;
}

.local-save-tip {
  text-align: center;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.7;
  margin: -4px 0 10px;
}

/* 加载进度 */
.loading-container {
  text-align: center;
  padding: 18px;
  background: var(--card-2);
  border-radius: var(--radius);
  border: 1px dashed rgba(134, 211, 160, 0.45);
}

.loading-status {
  margin-top: 12px;
  color: var(--accent-text);
  font-size: 14px;
  font-weight: 600;
}

/* ============ 右侧栏 ============ */
.side-col {
  display: flex;
  flex-direction: column;
  gap: 14px;
  position: sticky;
  top: 20px;
}

/* 白色高亮预览卡 */
.spotlight-card {
  background: linear-gradient(140deg, #e9f9ef 0%, #f1ecff 55%, #ffe9f1 100%);
  border: 1px solid rgba(255, 255, 255, 0.9);
  color: var(--paper-ink);
  border-radius: var(--radius-xl);
  padding: 20px;
  box-shadow: 0 18px 44px rgba(150, 120, 170, 0.18);
  animation: fadeInUp 0.5s ease-out;
}

.spotlight-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}

.pill-lime {
  background: #ffd6e2;
  color: #8a3550;
  padding: 4px 12px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 700;
  line-height: 1.5;
}

.pill-gray {
  background: rgba(255, 255, 255, 0.72);
  color: var(--text-2);
  padding: 4px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.5;
}

.spotlight-title {
  font-size: 26px;
  font-weight: 800;
  letter-spacing: -0.3px;
  line-height: 1.2;
  word-break: break-word;
}

.spotlight-sub {
  font-size: 13px;
  color: var(--paper-muted);
  margin-top: 5px;
}

.spotlight-rows {
  margin: 14px 0;
  padding: 12px 0;
  border-top: 1px solid rgba(125, 116, 137, 0.16);
  border-bottom: 1px solid rgba(125, 116, 137, 0.16);
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.spotlight-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
  font-size: 13px;
}

.row-label {
  color: var(--paper-muted);
  flex-shrink: 0;
}

.row-val {
  font-weight: 700;
  color: var(--paper-ink);
  text-align: right;
  word-break: break-word;
}

.spotlight-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 14px;
}

.mini-tag {
  background: rgba(255, 255, 255, 0.72);
  color: var(--text-2);
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
}

.mini-tag.muted {
  opacity: 0.55;
}

.spotlight-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}

.pill-soft {
  background: rgba(255, 255, 255, 0.72);
  color: var(--text-2);
  padding: 5px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
}

.review-link {
  font-size: 13px;
  font-weight: 700;
  color: var(--text);
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 3px;
  white-space: nowrap;
  transition: color 0.18s ease;
}

.review-link:hover {
  color: var(--accent-text);
}

/* 数据小卡片 */
.stat-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.stat-card {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  padding: 14px 14px 12px;
  display: flex;
  flex-direction: column;
  min-height: 108px;
  box-shadow: 0 4px 16px rgba(150, 122, 172, 0.05);
  transition: border-color 0.18s ease, transform 0.18s ease;
}

.stat-card:hover {
  border-color: var(--line-strong);
  transform: translateY(-1px);
}

.stat-label {
  font-size: 11px;
  color: var(--muted);
  margin-bottom: 10px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.stat-num {
  font-size: 28px;
  font-weight: 800;
  color: var(--text);
  line-height: 1;
  letter-spacing: -0.5px;
}

.stat-sub {
  font-size: 11px;
  color: var(--faint);
  margin-top: 6px;
  letter-spacing: 0.04em;
}

/* AI 分析卡 */
.analysis-card {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  padding: 18px;
}

.analysis-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  font-weight: 700;
  color: var(--text);
  margin-bottom: 12px;
}

.spark {
  color: #d98aa8;
  font-size: 15px;
}

.analysis-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.analysis-list li {
  position: relative;
  padding-left: 16px;
  font-size: 12.5px;
  line-height: 1.55;
  color: var(--muted);
}

.analysis-list li::before {
  content: '◇';
  position: absolute;
  left: 0;
  top: 0;
  color: var(--faint);
  font-size: 10px;
  line-height: 1.9;
}

/* 动画 */
@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(16px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* ============ 响应式 ============ */
@media (max-width: 1100px) {
  .home-grid {
    grid-template-columns: minmax(0, 1fr) 320px;
  }
}

@media (max-width: 992px) {
  .home-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  /* 手机端把预览/数据卡放到表单前，先看概览再填表 */
  .side-col {
    order: -1;
    position: static;
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: 12px;
  }

  .spotlight-card {
    grid-column: 1 / -1;
  }

  .stat-grid {
    grid-column: 1 / -1;
  }

  .analysis-card {
    grid-column: 1 / -1;
  }
}

@media (max-width: 768px) {
  /* 手机端首屏优先展示行程表单，概览统计卡置于表单下方 */
  .side-col {
    order: 2;
  }

  .page-header {
    margin-bottom: 12px;
    gap: 8px;
  }

  .eyebrow {
    font-size: 10.5px;
    padding: 4px 10px;
  }

  .page-title {
    font-size: 24px;
    margin: 6px 0 4px;
  }

  .page-subtitle {
    font-size: 12.5px;
  }

  .header-chip {
    display: none;
  }

  .form-card {
    border-radius: 20px !important;
  }

  .form-card :deep(.ant-card-body) {
    padding: 14px 12px;
  }

  .form-section {
    margin-bottom: 12px;
    padding: 14px 12px;
    border-radius: 14px;
  }

  .section-header {
    margin-bottom: 12px;
  }

  .section-title {
    font-size: 13.5px;
  }

  .form-card :deep(.ant-form-item) {
    margin-bottom: 14px;
  }

  /* 手机端输入框 16px 防 iOS 自动缩放 + 增大触控高度 */
  .form-card :deep(.ant-input),
  .form-card :deep(.ant-picker-input > input),
  .form-card :deep(.ant-input-number-input),
  .form-card :deep(.ant-select-selection-item) {
    font-size: 16px !important;
  }

  .preference-tag :deep(.ant-checkbox-wrapper) {
    padding: 8px 13px;
    font-size: 13px;
    border-radius: 999px;
    touch-action: manipulation;
  }

  .budget-switch-text {
    font-size: 12.5px;
  }

  .budget-radio-group {
    display: flex;
    width: 100%;
  }

  .budget-radio-group :deep(.ant-radio-button-wrapper) {
    flex: 1;
    text-align: center;
    height: 42px;
    line-height: 40px;
    font-size: 14px;
  }

  .submit-button {
    height: 50px;
    font-size: 15.5px;
    border-radius: 14px;
    touch-action: manipulation;
  }

  .local-save-tip {
    font-size: 11.5px;
    margin: -2px 0 8px;
  }

  .spotlight-card {
    padding: 16px;
    border-radius: 18px;
  }

  .spotlight-title {
    font-size: 22px;
  }

  .stat-grid {
    gap: 8px;
  }

  .stat-card {
    min-height: 92px;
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
  }

  .analysis-card {
    padding: 14px;
    border-radius: 14px;
  }
}
</style>
