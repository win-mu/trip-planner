import type { Attraction, TripPlan } from '@/types'

export type TicketStatus = 'paid' | 'free' | 'partial'

const PAID_VALUES = ['paid', 'charge', '收费']
const FREE_VALUES = ['free', '不收费', '免费']
const PARTIAL_VALUES = ['partial', 'part', '含收费', '部分收费', '部分']

/** 景点收费状态：优先使用后端 ticket_type，缺失时按门票价格兜底 */
export const getTicketStatus = (item: Attraction): TicketStatus => {
  const raw = String(item.ticket_type ?? '').trim().toLowerCase()
  if (PARTIAL_VALUES.includes(raw)) return 'partial'
  if (PAID_VALUES.includes(raw)) return 'paid'
  if (FREE_VALUES.includes(raw)) return 'free'
  return Number(item.ticket_price) > 0 ? 'paid' : 'free'
}

const normType = (value: any): TicketStatus | '' => {
  const raw = String(value ?? '').trim().toLowerCase()
  if (PARTIAL_VALUES.includes(raw)) return 'partial'
  if (PAID_VALUES.includes(raw)) return 'paid'
  if (FREE_VALUES.includes(raw)) return 'free'
  return ''
}

const _PARTIAL_KEYWORDS = ['古城', '古镇', '古街', '老街', '村', '寨', '湖']

const matchDetail = (details: any[], name: string): any | undefined => {
  if (!name) return undefined
  return details.find((d) => {
    const dn = String(d?.name || '').trim()
    return dn && (dn === name || dn.includes(name) || name.includes(dn))
  })
}

/**
 * 旧版历史记录兼容：补齐景点门票价格与收费类型，保证「景点标签」和「门票预算」一致。
 * 规则与后端 budget_estimation_node 的回填逻辑保持同源：
 * 1. 用预算里的 ticket_details 回填缺失的 ticket_type / ticket_price；
 * 2. 标了「不收费」但门票价 > 0 时，按收费处理；
 * 3. 既没 ticket_type 也没价格时，按门票价 / 关键词兜底。
 */
export const reconcileTicketInfo = <T extends TripPlan | undefined | null>(plan: T): T => {
  if (!plan || !Array.isArray(plan.days)) return plan
  const details = Array.isArray((plan.budget as any)?.ticket_details)
    ? ((plan.budget as any).ticket_details as any[])
    : []
  let hasStoredTicketInfo = false

  for (const day of plan.days) {
    for (const a of day.attractions || []) {
      const rawType = String(a.ticket_type ?? '').trim()
      if (rawType || Number(a.ticket_price) > 0) hasStoredTicketInfo = true
      const name = String(a.name || '').trim()
      if (!name) continue
      const detail = matchDetail(details, name)

      const detailPrice = detail ? Number(detail.price) : NaN
      const hasPrice = Number.isFinite(detailPrice) && detailPrice >= 0
      let price = Number(a.ticket_price)
      if (!Number.isFinite(price) || price < 0) price = 0
      if (hasPrice) price = Math.round(detailPrice)

      let tt = normType(a.ticket_type)
      if (!tt && detail) {
        tt = normType(detail.ticket_type ?? detail.fee_type)
      }
      if (tt === 'free' && price > 0) tt = 'paid'
      if (!tt) {
        if (price > 0) tt = 'paid'
        else if (_PARTIAL_KEYWORDS.some((kw) => name.includes(kw))) tt = 'partial'
        else tt = 'free'
      }

      a.ticket_price = price
      a.ticket_type = tt
    }
  }

  // 早期版本记录既没有景点收费类型、也没有门票明细，却带有一笔门票预算：
  // 无法归属到具体景点，按景点标签（全部免费）把门票预算归零，避免「标签不收费但预算收钱」的矛盾。
  if (!hasStoredTicketInfo && !details.length && plan.budget) {
    const oldTicket = Number((plan.budget as any).total_attractions) || 0
    if (oldTicket > 0) {
      ;(plan.budget as any).total_attractions = 0
      const total = Number((plan.budget as any).total)
      if (Number.isFinite(total)) (plan.budget as any).total = Math.max(0, total - oldTicket)
    }
  }
  return plan
}
