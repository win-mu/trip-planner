// 类型定义

export interface Location {
  longitude: number
  latitude: number
}

export interface Attraction {
  name: string
  address: string
  location: Location
  visit_duration: number
  description: string
  category?: string
  rating?: number
  image_url?: string
  ticket_price?: number
  /** 收费类型：paid=收费 / free=不收费 / partial=含收费（部分区域收费） */
  ticket_type?: 'paid' | 'free' | 'partial' | string
}

export interface Meal {
  type: 'breakfast' | 'lunch' | 'dinner' | 'snack'
  name: string
  address?: string
  location?: Location
  description?: string
  estimated_cost?: number
}

export interface Hotel {
  name: string
  address: string
  location?: Location
  price_range: string
  rating: string
  distance: string
  type: string
  estimated_cost?: number
}

export interface Budget {
  total_attractions: number
  total_hotels: number
  total_meals: number
  total_transportation: number
  total: number
  /** 人均费用 */
  per_person_cost?: number
  /** 按计价口径展示的费用（总价或人均） */
  display_cost?: number
  /** 价格展示口径：总价 / 人均 */
  price_type?: string
}

export interface DayPlan {
  date: string
  day_index: number
  description: string
  transportation: string
  accommodation: string
  hotel?: Hotel
  attractions: Attraction[]
  meals: Meal[]
}

export interface WeatherInfo {
  date: string
  day_weather: string
  night_weather: string
  day_temp: number
  night_temp: number
  wind_direction: string
  wind_power: string
}

export interface TripPlan {
  city: string
  start_date: string
  end_date: string
  days: DayPlan[]
  weather_info: WeatherInfo[]
  overall_suggestions: string
  budget?: Budget
}

export interface TripFormData {
  city: string
  start_date: string
  end_date: string
  travel_days: number
  transportation: string
  accommodation: string
  preferences: string[]
  free_text_input: string
  people_count?: number
  /** 出发地（影响往返交通与预算估算） */
  origin?: string
  /** 预算档位：经济 / 舒适 / 豪华 */
  budget_level?: string
  /** 餐饮偏好 */
  food_preference?: string
  /** 是否把住宿费计入预算 */
  include_hotel?: boolean
  /** 是否把门票计入预算 */
  include_ticket?: boolean
  /** 计价口径：总价 / 人均 */
  price_type?: string
  /** 对上一版行程的不满意点（生成第2~5版时携带） */
  feedback?: string
}

export interface TripPlanResponse {
  success: boolean
  message: string
  data?: TripPlan
}

