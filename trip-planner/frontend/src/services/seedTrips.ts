// 内置示例行程种子（仅用于本地历史为空/补充展示，不写入用户历史存储）
// 用户自己保存的历史始终排在种子之前；种子可被删除/清空隐藏。
import type {
  Attraction,
  Budget,
  DayPlan,
  Hotel,
  Meal,
  TripFormData,
  TripPlan,
  WeatherInfo
} from '@/types'
import type { TripHistoryRecord } from './history'

export const SEED_ID_PREFIX = 'seed_trip_'

type SeedSpot = {
  name: string
  address: string
  lng: number
  lat: number
  duration: number
  desc: string
  price: number
  ticket: 'paid' | 'free' | 'partial'
  rating: number
}

type SeedMeal = { type: Meal['type']; name: string; desc: string; cost: number }

type SeedHotel = {
  name: string
  address: string
  lng: number
  lat: number
  priceRange: string
  rating: string
  distance: string
  type: string
  nightly: number
}

type SeedWeather = {
  day: string
  night: string
  dayTemp: number
  nightTemp: number
  wind: string
  power: string
}

type SeedDay = {
  desc: string
  transport: string
  accommodation: string
  hotel?: SeedHotel
  spots: SeedSpot[]
  meals: SeedMeal[]
  weather: SeedWeather
}

type SeedTrip = {
  id: string
  city: string
  startDate: string
  origin: string
  transportMode: string
  stayPreference: string
  preferences: string[]
  foodPreference: string
  budgetLevel: string
  people: number
  transportCost: number
  suggestion: string
  days: SeedDay[]
}

const addDays = (iso: string, n: number): string => {
  const [y, m, d] = iso.split('-').map(Number)
  const dt = new Date(Date.UTC(y, m - 1, d + n))
  return dt.toISOString().slice(0, 10)
}

const isoTime = (date: string, time: string): string =>
  new Date(`${date}T${time}:00+08:00`).toISOString()

const SEED_TRIPS: SeedTrip[] = [
  {
    id: `${SEED_ID_PREFIX}beijing_4d`,
    city: '北京',
    startDate: '2026-09-12',
    origin: '上海',
    transportMode: '公共交通',
    stayPreference: '舒适型酒店',
    preferences: ['历史文化', '美食'],
    foodPreference: '当地特色',
    budgetLevel: '舒适',
    people: 2,
    transportCost: 1100,
    suggestion: '北京景点预约需提前 7 天；故宫、国博周一闭馆，建议错峰。早晚温差大，带一件薄外套；地铁高峰较挤，景点之间优先地铁+步行。',
    days: [
      {
        desc: '抵达北京，下午游览天安门广场与故宫中轴线，傍晚登景山俯瞰紫禁城全景。',
        transport: '地铁1号线 + 步行',
        accommodation: '王府井附近舒适型酒店',
        hotel: {
          name: '北京王府井安缦悦居酒店',
          address: '北京市东城区王府井大街88号',
          lng: 116.4105,
          lat: 39.9145,
          priceRange: '¥650-850/晚',
          rating: '4.7',
          distance: '距故宫约1.2公里',
          type: '舒适型酒店',
          nightly: 750
        },
        spots: [
          {
            name: '天安门广场',
            address: '北京市东城区东长安街',
            lng: 116.3975,
            lat: 39.9087,
            duration: 60,
            desc: '世界上最大的城市广场之一，需提前实名预约，清晨可看升旗仪式。',
            price: 0,
            ticket: 'free',
            rating: 4.8
          },
          {
            name: '故宫博物院',
            address: '北京市东城区景山前街4号',
            lng: 116.397,
            lat: 39.9163,
            duration: 180,
            desc: '明清两代皇家宫殿，沿中轴线游览太和殿、乾清宫与御花园，珍宝馆值得单看。',
            price: 60,
            ticket: 'paid',
            rating: 4.9
          },
          {
            name: '景山公园',
            address: '北京市西城区景山西街44号',
            lng: 116.396,
            lat: 39.925,
            duration: 75,
            desc: '登万春亭俯瞰故宫金色屋顶与中轴线全景，是拍摄紫禁城的最佳机位。',
            price: 2,
            ticket: 'paid',
            rating: 4.7
          }
        ],
        meals: [
          { type: 'breakfast', name: '高铁早餐', desc: '车上简餐', cost: 25 },
          { type: 'lunch', name: '四季民福烤鸭店（故宫店）', desc: '酥香烤鸭配荷叶饼，窗边可望角楼', cost: 160 },
          { type: 'dinner', name: '王府井小吃街', desc: '爆肚、豆汁儿、驴打滚一站式尝鲜', cost: 90 }
        ],
        weather: { day: '晴', night: '晴', dayTemp: 26, nightTemp: 15, wind: '西北风', power: '3级' }
      },
      {
        desc: '上午游颐和园昆明湖与长廊，下午前往圆明园遗址，傍晚在未名湖周边散步。',
        transport: '地铁4号线 + 公交',
        accommodation: '王府井附近舒适型酒店',
        hotel: {
          name: '北京王府井安缦悦居酒店',
          address: '北京市东城区王府井大街88号',
          lng: 116.4105,
          lat: 39.9145,
          priceRange: '¥650-850/晚',
          rating: '4.7',
          distance: '距颐和园约14公里',
          type: '舒适型酒店',
          nightly: 750
        },
        spots: [
          {
            name: '颐和园',
            address: '北京市海淀区新建宫门路19号',
            lng: 116.2755,
            lat: 39.9999,
            duration: 210,
            desc: '清代皇家园林，昆明湖泛舟、长廊彩画与佛香阁是必看三景。',
            price: 30,
            ticket: 'partial',
            rating: 4.8
          },
          {
            name: '圆明园遗址公园',
            address: '北京市海淀区清华西路28号',
            lng: 116.298,
            lat: 40.008,
            duration: 120,
            desc: '西洋楼遗址与福海景区，历史厚重，园内面积大建议租代步车。',
            price: 10,
            ticket: 'paid',
            rating: 4.6
          },
          {
            name: '北京大学未名湖',
            address: '北京市海淀区颐和园路5号',
            lng: 116.31,
            lat: 39.993,
            duration: 60,
            desc: '博雅塔与未名湖相映成趣，校园需提前预约入校。',
            price: 0,
            ticket: 'free',
            rating: 4.7
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店自助早餐', desc: '中西式自助', cost: 40 },
          { type: 'lunch', name: '颐和园听鹂馆', desc: '宫廷菜与京味小炒', cost: 120 },
          { type: 'dinner', name: '五道口枣糕王周边小馆', desc: '家常京菜，分量足', cost: 80 }
        ],
        weather: { day: '多云', night: '晴', dayTemp: 24, nightTemp: 14, wind: '北风', power: '2级' }
      },
      {
        desc: '全天游览八达岭长城，下午返程途中参观奥林匹克公园鸟巢、水立方夜景。',
        transport: '市郊铁路 + 地铁8号线',
        accommodation: '王府井附近舒适型酒店',
        hotel: {
          name: '北京王府井安缦悦居酒店',
          address: '北京市东城区王府井大街88号',
          lng: 116.4105,
          lat: 39.9145,
          priceRange: '¥650-850/晚',
          rating: '4.7',
          distance: '距八达岭约70公里',
          type: '舒适型酒店',
          nightly: 750
        },
        spots: [
          {
            name: '八达岭长城',
            address: '北京市延庆区军都山关沟古道北口',
            lng: 116.02,
            lat: 40.356,
            duration: 240,
            desc: '明长城精华段，北八楼视野开阔；建议早班车前往避开人流。',
            price: 40,
            ticket: 'paid',
            rating: 4.9
          },
          {
            name: '奥林匹克公园',
            address: '北京市朝阳区北辰东路15号',
            lng: 116.397,
            lat: 39.9928,
            duration: 90,
            desc: '鸟巢与水立方夜景灯光璀璨，广场适合散步拍照。',
            price: 0,
            ticket: 'free',
            rating: 4.6
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '早起出发前用餐', cost: 40 },
          { type: 'lunch', name: '长城脚下农家菜', desc: '虹鳟鱼与山野菜', cost: 100 },
          { type: 'dinner', name: '奥林匹克公园附近京菜馆', desc: '炸酱面、京酱肉丝', cost: 95 }
        ],
        weather: { day: '晴', night: '多云', dayTemp: 23, nightTemp: 12, wind: '西北风', power: '3级' }
      },
      {
        desc: '上午逛天坛公园看祈年殿，午后前门大街与南锣鼓巷采购伴手礼后返程。',
        transport: '地铁5号线 + 步行',
        accommodation: '返程（无住宿）',
        spots: [
          {
            name: '天坛公园',
            address: '北京市东城区天坛东里甲1号',
            lng: 116.4109,
            lat: 39.8812,
            duration: 120,
            desc: '明清皇帝祭天场所，祈年殿与回音壁体现古代建筑声学智慧。',
            price: 15,
            ticket: 'partial',
            rating: 4.8
          },
          {
            name: '前门大街',
            address: '北京市东城区前门大街',
            lng: 116.397,
            lat: 39.899,
            duration: 90,
            desc: '百年商业街，铛铛车穿行其间，老字号林立。',
            price: 0,
            ticket: 'free',
            rating: 4.4
          },
          {
            name: '南锣鼓巷',
            address: '北京市东城区南锣鼓巷',
            lng: 116.403,
            lat: 39.937,
            duration: 75,
            desc: '元明清胡同格局保存完好，两侧特色小店与咖啡馆密集。',
            price: 0,
            ticket: 'free',
            rating: 4.3
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '退房前用餐', cost: 40 },
          { type: 'lunch', name: '前门都一处烧麦', desc: '百年烧麦老字号', cost: 85 },
          { type: 'dinner', name: '北京南站简餐', desc: '候车晚餐', cost: 45 }
        ],
        weather: { day: '晴', night: '晴', dayTemp: 25, nightTemp: 14, wind: '南风', power: '2级' }
      }
    ]
  },
  {
    id: `${SEED_ID_PREFIX}chengdu_3d`,
    city: '成都',
    startDate: '2026-10-03',
    origin: '重庆',
    transportMode: '公共交通',
    stayPreference: '市中心精品酒店',
    preferences: ['美食', '休闲'],
    foodPreference: '麻辣鲜香',
    budgetLevel: '经济',
    people: 2,
    transportCost: 320,
    suggestion: '国庆期间热门餐馆排队久，建议 16:30 前取号；熊猫基地务必早上 8 点前入园。成都多雨，随身带折叠伞。',
    days: [
      {
        desc: '中午抵达成都，下午逛宽窄巷子与人民公园喝盖碗茶，晚上春熙路太古里看夜景。',
        transport: '地铁2号线 + 步行',
        accommodation: '春熙路附近精品酒店',
        hotel: {
          name: '成都春熙路云栖精品酒店',
          address: '成都市锦江区红星路三段18号',
          lng: 104.081,
          lat: 30.655,
          priceRange: '¥380-520/晚',
          rating: '4.6',
          distance: '距太古里约400米',
          type: '精品酒店',
          nightly: 450
        },
        spots: [
          {
            name: '宽窄巷子',
            address: '成都市青羊区金河路口宽窄巷子',
            lng: 104.059,
            lat: 30.669,
            duration: 120,
            desc: '清代川西民居街区，宽巷子看院落、窄巷子尝小吃、井巷子看砖墙文化。',
            price: 0,
            ticket: 'free',
            rating: 4.5
          },
          {
            name: '人民公园',
            address: '成都市青羊区少城路12号',
            lng: 104.057,
            lat: 30.657,
            duration: 90,
            desc: '鹤鸣茶社竹椅盖碗茶，体验最地道的成都慢生活。',
            price: 0,
            ticket: 'free',
            rating: 4.6
          },
          {
            name: '春熙路太古里',
            address: '成都市锦江区中纱帽街8号',
            lng: 104.083,
            lat: 30.654,
            duration: 90,
            desc: '川西风格坡屋顶与现代商业融合，IFS 爬墙熊猫是打卡地标。',
            price: 0,
            ticket: 'free',
            rating: 4.7
          }
        ],
        meals: [
          { type: 'breakfast', name: '动车简餐', desc: '车上早餐', cost: 20 },
          { type: 'lunch', name: '双流老妈兔头（春熙路店）', desc: '麻辣兔头配豌杂面', cost: 75 },
          { type: 'dinner', name: '蜀大侠火锅', desc: '牛油锅底配鲜毛肚黄喉', cost: 140 }
        ],
        weather: { day: '阴', night: '小雨', dayTemp: 22, nightTemp: 16, wind: '东北风', power: '1级' }
      },
      {
        desc: '清晨前往大熊猫繁育研究基地，下午游杜甫草堂，晚上锦里古街与武侯祠夜游。',
        transport: '地铁3号线 + 景区直通车',
        accommodation: '春熙路附近精品酒店',
        hotel: {
          name: '成都春熙路云栖精品酒店',
          address: '成都市锦江区红星路三段18号',
          lng: 104.081,
          lat: 30.655,
          priceRange: '¥380-520/晚',
          rating: '4.6',
          distance: '距熊猫基地约12公里',
          type: '精品酒店',
          nightly: 450
        },
        spots: [
          {
            name: '成都大熊猫繁育研究基地',
            address: '成都市成华区熊猫大道1375号',
            lng: 104.145,
            lat: 30.735,
            duration: 180,
            desc: '看大熊猫幼崽与亚成年熊猫进食，月亮产房与太阳产房是重点。',
            price: 55,
            ticket: 'paid',
            rating: 4.8
          },
          {
            name: '杜甫草堂',
            address: '成都市青羊区青华路37号',
            lng: 104.028,
            lat: 30.66,
            duration: 105,
            desc: '诗圣杜甫流寓成都时的故居，园林清幽，茅屋与花径复原完好。',
            price: 50,
            ticket: 'paid',
            rating: 4.7
          },
          {
            name: '锦里古街',
            address: '成都市武侯区武侯祠大街231号附1号',
            lng: 104.048,
            lat: 30.645,
            duration: 120,
            desc: '川西古镇风格美食街，灯笼夜景出片，三大炮与糖油果子必吃。',
            price: 0,
            ticket: 'free',
            rating: 4.5
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '提前出发简餐', cost: 25 },
          { type: 'lunch', name: '陈麻婆豆腐（青华路店）', desc: '麻婆豆腐、夫妻肺片', cost: 80 },
          { type: 'dinner', name: '锦里小吃街', desc: '钵钵鸡、三大炮、凉粉', cost: 70 }
        ],
        weather: { day: '多云', night: '阴', dayTemp: 24, nightTemp: 17, wind: '南风', power: '2级' }
      },
      {
        desc: '上午文殊院静心喝茶，中午文殊坊吃素斋与甜水面，下午返程。',
        transport: '地铁1号线 + 步行',
        accommodation: '返程（无住宿）',
        spots: [
          {
            name: '文殊院',
            address: '成都市青羊区文殊院街66号',
            lng: 104.074,
            lat: 30.676,
            duration: 120,
            desc: '川西著名禅林，红墙竹影幽静，可参观藏经楼并体验素斋。',
            price: 0,
            ticket: 'free',
            rating: 4.7
          },
          {
            name: '文殊坊',
            address: '成都市青羊区文殊院街',
            lng: 104.072,
            lat: 30.674,
            duration: 90,
            desc: '仿古街区，可选购蜀绣、竹编等成都手信。',
            price: 0,
            ticket: 'free',
            rating: 4.3
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '退房前用餐', cost: 25 },
          { type: 'lunch', name: '文殊院香园素斋', desc: '罗汉斋与甜水面', cost: 60 },
          { type: 'dinner', name: '成都东站简餐', desc: '候车晚餐', cost: 35 }
        ],
        weather: { day: '晴', night: '多云', dayTemp: 25, nightTemp: 16, wind: '东南风', power: '2级' }
      }
    ]
  },
  {
    id: `${SEED_ID_PREFIX}hangzhou_3d`,
    city: '杭州',
    startDate: '2026-08-15',
    origin: '上海',
    transportMode: '公共交通',
    stayPreference: '西湖湖滨酒店',
    preferences: ['自然风光', '休闲'],
    foodPreference: '杭帮菜',
    budgetLevel: '舒适',
    people: 2,
    transportCost: 420,
    suggestion: '8 月杭州湿热，正午尽量安排室内或茶馆休息；西湖景区周末限行，推荐地铁+骑共享单车环湖。',
    days: [
      {
        desc: '上午抵达后游西湖断桥、白堤，午后泛舟湖上，傍晚湖滨步行街看音乐喷泉。',
        transport: '地铁1号线 + 共享单车',
        accommodation: '湖滨商圈酒店',
        hotel: {
          name: '杭州湖滨银泰亚朵酒店',
          address: '杭州市上城区延安路98号',
          lng: 120.163,
          lat: 30.254,
          priceRange: '¥550-720/晚',
          rating: '4.7',
          distance: '距断桥约900米',
          type: '舒适型酒店',
          nightly: 620
        },
        spots: [
          {
            name: '断桥残雪',
            address: '杭州市西湖区白堤东端',
            lng: 120.148,
            lat: 30.259,
            duration: 60,
            desc: '西湖十景之一，白堤起点，夏日荷花环绕，远眺宝石山。',
            price: 0,
            ticket: 'free',
            rating: 4.7
          },
          {
            name: '苏堤春晓',
            address: '杭州市西湖区苏堤',
            lng: 120.143,
            lat: 30.24,
            duration: 90,
            desc: '苏轼疏浚西湖所筑长堤，六桥烟柳，骑行或步行皆宜。',
            price: 0,
            ticket: 'free',
            rating: 4.8
          },
          {
            name: '雷峰塔',
            address: '杭州市西湖区南山路15号',
            lng: 120.148,
            lat: 30.231,
            duration: 75,
            desc: '登塔俯瞰西湖全景与夕照，塔内有白蛇传文化展陈。',
            price: 40,
            ticket: 'paid',
            rating: 4.6
          }
        ],
        meals: [
          { type: 'breakfast', name: '高铁早餐', desc: '车上简餐', cost: 25 },
          { type: 'lunch', name: '楼外楼（孤山店）', desc: '西湖醋鱼、龙井虾仁', cost: 150 },
          { type: 'dinner', name: '湖滨知味观', desc: '小笼包、片儿川、猫耳朵', cost: 90 }
        ],
        weather: { day: '多云', night: '晴', dayTemp: 33, nightTemp: 26, wind: '东南风', power: '2级' }
      },
      {
        desc: '上午灵隐寺与飞来峰，下午龙井村茶园品茶，傍晚河坊街觅食。',
        transport: '公交7路 + 打车',
        accommodation: '湖滨商圈酒店',
        hotel: {
          name: '杭州湖滨银泰亚朵酒店',
          address: '杭州市上城区延安路98号',
          lng: 120.163,
          lat: 30.254,
          priceRange: '¥550-720/晚',
          rating: '4.7',
          distance: '距灵隐寺约8公里',
          type: '舒适型酒店',
          nightly: 620
        },
        spots: [
          {
            name: '灵隐寺',
            address: '杭州市西湖区法云弄1号',
            lng: 120.102,
            lat: 30.241,
            duration: 150,
            desc: '江南著名古刹，飞来峰石窟造像与大殿礼佛，需先购飞来峰景区票。',
            price: 75,
            ticket: 'partial',
            rating: 4.8
          },
          {
            name: '龙井村',
            address: '杭州市西湖区龙井路',
            lng: 120.115,
            lat: 30.225,
            duration: 120,
            desc: '龙井茶核心产区，层层茶山间可体验采茶、炒茶与品茶。',
            price: 0,
            ticket: 'free',
            rating: 4.5
          },
          {
            name: '河坊街',
            address: '杭州市上城区河坊街',
            lng: 120.17,
            lat: 30.24,
            duration: 100,
            desc: '杭州历史文化街区，胡庆余堂、王星记扇庄等老字号云集。',
            price: 0,
            ticket: 'free',
            rating: 4.4
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '自助早餐', cost: 35 },
          { type: 'lunch', name: '灵隐寺素面馆', desc: '罗汉面与素鹅', cost: 55 },
          { type: 'dinner', name: '河坊街状元馆', desc: '杭帮家常菜', cost: 85 }
        ],
        weather: { day: '晴', night: '多云', dayTemp: 35, nightTemp: 27, wind: '南风', power: '3级' }
      },
      {
        desc: '上午西溪湿地摇橹船穿行芦苇荡，下午返程。',
        transport: '地铁5号线 + 景区电瓶船',
        accommodation: '返程（无住宿）',
        spots: [
          {
            name: '西溪国家湿地公园',
            address: '杭州市西湖区天目山路518号',
            lng: 120.07,
            lat: 30.27,
            duration: 180,
            desc: '城市湿地，水网密布，乘摇橹船可深入芦苇与柿林深处。',
            price: 80,
            ticket: 'paid',
            rating: 4.6
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '退房前用餐', cost: 35 },
          { type: 'lunch', name: '西溪湿地蒋村集市', desc: '湿地鱼头与农家时蔬', cost: 80 },
          { type: 'dinner', name: '杭州东站简餐', desc: '候车晚餐', cost: 40 }
        ],
        weather: { day: '阵雨', night: '多云', dayTemp: 31, nightTemp: 25, wind: '东风', power: '2级' }
      }
    ]
  },
  {
    id: `${SEED_ID_PREFIX}xian_4d`,
    city: '西安',
    startDate: '2026-11-07',
    origin: '北京',
    transportMode: '公共交通',
    stayPreference: '钟楼附近酒店',
    preferences: ['历史文化', '美食'],
    foodPreference: '面食与小吃',
    budgetLevel: '舒适',
    people: 2,
    transportCost: 1280,
    suggestion: '11 月西安早晚偏冷需带厚外套；陕历博与兵马俑需提前预约，建议请讲解提升体验。回民街偏游客化，洒金桥更地道。',
    days: [
      {
        desc: '中午抵达西安，下午登西安城墙骑行，傍晚钟鼓楼广场看夜景。',
        transport: '地铁2号线 + 步行',
        accommodation: '钟楼附近酒店',
        hotel: {
          name: '西安钟楼美居酒店',
          address: '西安市碑林区南大街6号',
          lng: 108.947,
          lat: 34.259,
          priceRange: '¥420-600/晚',
          rating: '4.6',
          distance: '距钟楼约300米',
          type: '舒适型酒店',
          nightly: 500
        },
        spots: [
          {
            name: '西安城墙',
            address: '西安市碑林区南大街2号（永宁门）',
            lng: 108.947,
            lat: 34.252,
            duration: 150,
            desc: '中国现存最完整的古代城垣，可租自行车环骑一圈，永宁门日落尤美。',
            price: 54,
            ticket: 'paid',
            rating: 4.8
          },
          {
            name: '钟楼',
            address: '西安市莲湖区东西南北四条大街交汇处',
            lng: 108.947,
            lat: 34.261,
            duration: 45,
            desc: '明代地标建筑，夜景灯光金碧辉煌，登楼可俯瞰四条大街。',
            price: 30,
            ticket: 'paid',
            rating: 4.7
          },
          {
            name: '回民街',
            address: '西安市莲湖区北院门',
            lng: 108.944,
            lat: 34.265,
            duration: 90,
            desc: '西安著名美食街区，肉夹馍、羊肉泡馍、镜糕香气四溢。',
            price: 0,
            ticket: 'free',
            rating: 4.2
          }
        ],
        meals: [
          { type: 'breakfast', name: '高铁早餐', desc: '车上简餐', cost: 25 },
          { type: 'lunch', name: '老孙家泡馍（钟楼店）', desc: '手掰羊肉泡馍配糖蒜', cost: 75 },
          { type: 'dinner', name: '回民街小吃', desc: '肉夹馍、甑糕、酸梅汤', cost: 85 }
        ],
        weather: { day: '晴', night: '晴', dayTemp: 15, nightTemp: 4, wind: '北风', power: '3级' }
      },
      {
        desc: '全天东线：上午华清宫，下午秦始皇兵马俑博物馆，晚上返回市区看《长恨歌》演出可选。',
        transport: '地铁9号线 + 景区直通车',
        accommodation: '钟楼附近酒店',
        hotel: {
          name: '西安钟楼美居酒店',
          address: '西安市碑林区南大街6号',
          lng: 108.947,
          lat: 34.259,
          priceRange: '¥420-600/晚',
          rating: '4.6',
          distance: '距兵马俑约40公里',
          type: '舒适型酒店',
          nightly: 500
        },
        spots: [
          {
            name: '华清宫',
            address: '西安市临潼区华清路38号',
            lng: 109.217,
            lat: 34.367,
            duration: 120,
            desc: '唐代皇家温泉行宫，唐御汤遗址与骊山兵谏亭见证历史风云。',
            price: 120,
            ticket: 'paid',
            rating: 4.6
          },
          {
            name: '秦始皇兵马俑博物馆',
            address: '西安市临潼区秦陵北路',
            lng: 109.273,
            lat: 34.385,
            duration: 210,
            desc: '世界第八大奇迹，一号坑千人军阵震撼，建议预约人工讲解。',
            price: 120,
            ticket: 'paid',
            rating: 4.9
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '自助早餐', cost: 35 },
          { type: 'lunch', name: '临潼石榴农家乐', desc: '葫芦鸡与油泼面', cost: 80 },
          { type: 'dinner', name: '洒金桥美食街', desc: '胡辣汤、腊牛肉夹馍', cost: 70 }
        ],
        weather: { day: '多云', night: '阴', dayTemp: 13, nightTemp: 3, wind: '东风', power: '2级' }
      },
      {
        desc: '上午陕西历史博物馆，下午大雁塔与大唐不夜城，晚上看灯光演出。',
        transport: '地铁2号线转4号线',
        accommodation: '钟楼附近酒店',
        hotel: {
          name: '西安钟楼美居酒店',
          address: '西安市碑林区南大街6号',
          lng: 108.947,
          lat: 34.259,
          priceRange: '¥420-600/晚',
          rating: '4.6',
          distance: '距大雁塔约5公里',
          type: '舒适型酒店',
          nightly: 500
        },
        spots: [
          {
            name: '陕西历史博物馆',
            address: '西安市雁塔区小寨东路91号',
            lng: 108.952,
            lat: 34.228,
            duration: 180,
            desc: '周秦汉唐文物宝库，镶金兽首玛瑙杯与唐三彩不容错过。',
            price: 0,
            ticket: 'free',
            rating: 4.9
          },
          {
            name: '大雁塔',
            address: '西安市雁塔区慈恩路1号',
            lng: 108.964,
            lat: 34.219,
            duration: 90,
            desc: '玄奘法师主持修建的唐代佛塔，北广场音乐喷泉规模宏大。',
            price: 50,
            ticket: 'paid',
            rating: 4.7
          },
          {
            name: '大唐不夜城',
            address: '西安市雁塔区慈恩路',
            lng: 108.968,
            lat: 34.213,
            duration: 100,
            desc: '盛唐主题步行街，夜间灯光璀璨，不倒翁小姐姐等演出人气高。',
            price: 0,
            ticket: 'free',
            rating: 4.6
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '自助早餐', cost: 35 },
          { type: 'lunch', name: '小寨赛格长安大排档', desc: '葫芦鸡、毛笔酥', cost: 90 },
          { type: 'dinner', name: '大唐不夜城周边陕菜馆', desc: '油泼扯面与凉皮', cost: 75 }
        ],
        weather: { day: '晴', night: '多云', dayTemp: 14, nightTemp: 4, wind: '南风', power: '2级' }
      },
      {
        desc: '上午小雁塔与西安博物院，午后永兴坊尝小吃后返程。',
        transport: '地铁2号线转1号线',
        accommodation: '返程（无住宿）',
        spots: [
          {
            name: '小雁塔',
            address: '西安市碑林区友谊西路72号',
            lng: 108.947,
            lat: 34.241,
            duration: 90,
            desc: '唐代荐福寺古塔，环境清幽，园区内西安博物院藏品丰富。',
            price: 0,
            ticket: 'free',
            rating: 4.6
          },
          {
            name: '永兴坊',
            address: '西安市新城区东新街中山门里',
            lng: 108.967,
            lat: 34.264,
            duration: 90,
            desc: '非遗美食街区，摔碗酒与各地陕味小吃聚集。',
            price: 0,
            ticket: 'free',
            rating: 4.3
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '退房前用餐', cost: 35 },
          { type: 'lunch', name: '永兴坊小吃', desc: 'biangbiang面、子长煎饼', cost: 70 },
          { type: 'dinner', name: '西安北站简餐', desc: '候车晚餐', cost: 45 }
        ],
        weather: { day: '晴', night: '晴', dayTemp: 14, nightTemp: 2, wind: '西北风', power: '3级' }
      }
    ]
  },
  {
    id: `${SEED_ID_PREFIX}xiamen_2d`,
    city: '厦门',
    startDate: '2026-09-26',
    origin: '广州',
    transportMode: '公共交通',
    stayPreference: '中山路附近酒店',
    preferences: ['海岛', '美食', '亲子'],
    foodPreference: '海鲜与闽南小吃',
    budgetLevel: '经济',
    people: 2,
    transportCost: 760,
    suggestion: '鼓浪屿船票需提前在官方小程序实名购买，建议买最早一班船避开人流；9 月仍有台风可能，出发前关注天气与停航通知。',
    days: [
      {
        desc: '上午乘轮渡登鼓浪屿，游日光岩与菽庄花园，傍晚返回中山路逛吃。',
        transport: '轮渡 + 步行',
        accommodation: '中山路附近酒店',
        hotel: {
          name: '厦门中山路步行街轻居酒店',
          address: '厦门市思明区中山路122号',
          lng: 118.076,
          lat: 24.457,
          priceRange: '¥320-450/晚',
          rating: '4.5',
          distance: '距轮渡码头约600米',
          type: '经济型酒店',
          nightly: 380
        },
        spots: [
          {
            name: '鼓浪屿',
            address: '厦门市思明区鼓浪屿',
            lng: 118.067,
            lat: 24.447,
            duration: 300,
            desc: '世界文化遗产小岛，万国建筑与琴声交织，小巷纵横适合漫游。',
            price: 35,
            ticket: 'paid',
            rating: 4.7
          },
          {
            name: '日光岩',
            address: '厦门市思明区晃岩路62号',
            lng: 118.067,
            lat: 24.444,
            duration: 75,
            desc: '鼓浪屿最高点，登顶俯瞰全岛红瓦与厦门湾海景。',
            price: 50,
            ticket: 'paid',
            rating: 4.6
          },
          {
            name: '中山路步行街',
            address: '厦门市思明区中山路',
            lng: 118.076,
            lat: 24.456,
            duration: 90,
            desc: '南洋骑楼老街，沙茶面、土笋冻、花生汤老店集中。',
            price: 0,
            ticket: 'free',
            rating: 4.5
          }
        ],
        meals: [
          { type: 'breakfast', name: '高铁早餐', desc: '车上简餐', cost: 25 },
          { type: 'lunch', name: '鼓浪屿龙头路小吃', desc: '海蛎煎、鱼丸汤', cost: 75 },
          { type: 'dinner', name: '中山路黄则和花生汤', desc: '花生汤配沙茶面', cost: 60 }
        ],
        weather: { day: '多云', night: '晴', dayTemp: 30, nightTemp: 24, wind: '东北风', power: '3级' }
      },
      {
        desc: '上午南普陀寺与厦门大学，下午环岛路骑行至曾厝垵，傍晚返程。',
        transport: '公交 + 共享单车',
        accommodation: '返程（无住宿）',
        spots: [
          {
            name: '南普陀寺',
            address: '厦门市思明区思明南路515号',
            lng: 118.098,
            lat: 24.441,
            duration: 90,
            desc: '闽南名刹，背靠五老峰，素饼与素斋口碑极佳。',
            price: 0,
            ticket: 'free',
            rating: 4.7
          },
          {
            name: '厦门大学',
            address: '厦门市思明区思明南路422号',
            lng: 118.096,
            lat: 24.438,
            duration: 120,
            desc: '嘉庚建筑与芙蓉湖相映，芙蓉隧道涂鸦墙是必打卡点（需预约）。',
            price: 0,
            ticket: 'free',
            rating: 4.7
          },
          {
            name: '曾厝垵',
            address: '厦门市思明区曾厝垵社',
            lng: 118.126,
            lat: 24.429,
            duration: 105,
            desc: '文艺渔村改造的美食文创街区，紧邻环岛路海滩。',
            price: 0,
            ticket: 'free',
            rating: 4.2
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '自助早餐', cost: 25 },
          { type: 'lunch', name: '南普陀素斋馆', desc: '南海金莲、素饼', cost: 65 },
          { type: 'dinner', name: '曾厝垵海鲜大排档', desc: '白灼虾、清蒸石斑', cost: 95 }
        ],
        weather: { day: '晴', night: '多云', dayTemp: 31, nightTemp: 25, wind: '东北风', power: '3级' }
      }
    ]
  },
  {
    id: `${SEED_ID_PREFIX}qingdao_3d`,
    city: '青岛',
    startDate: '2026-08-22',
    origin: '济南',
    transportMode: '公共交通',
    stayPreference: '栈桥附近海景酒店',
    preferences: ['海滨', '美食', '摄影'],
    foodPreference: '海鲜与啤酒',
    budgetLevel: '经济',
    people: 2,
    transportCost: 360,
    suggestion: '8 月是青岛旅游旺季，海边酒店与啤酒屋需提前预订；海边紫外线强注意防晒。崂山景区较大，建议安排一整天并穿舒适运动鞋。',
    days: [
      {
        desc: '上午抵达青岛，游栈桥与天主教堂，下午八大关漫步，晚上啤酒街畅饮。',
        transport: '地铁3号线 + 步行',
        accommodation: '栈桥附近酒店',
        hotel: {
          name: '青岛栈桥海景亚朵轻居',
          address: '青岛市市南区太平路31号',
          lng: 120.319,
          lat: 36.059,
          priceRange: '¥400-560/晚',
          rating: '4.6',
          distance: '距栈桥约200米',
          type: '海景酒店',
          nightly: 460
        },
        spots: [
          {
            name: '栈桥',
            address: '青岛市市南区太平路12号',
            lng: 120.32,
            lat: 36.06,
            duration: 60,
            desc: '青岛标志性海上长廊，尽头回澜阁可远眺小青岛。',
            price: 0,
            ticket: 'free',
            rating: 4.6
          },
          {
            name: '圣弥厄尔天主教堂',
            address: '青岛市市南区浙江路15号',
            lng: 120.322,
            lat: 36.068,
            duration: 45,
            desc: '哥特式双塔教堂，广场常有人拍婚纱照，内部彩窗精美。',
            price: 10,
            ticket: 'paid',
            rating: 4.5
          },
          {
            name: '八大关',
            address: '青岛市市南区八大关风景区',
            lng: 120.34,
            lat: 36.053,
            duration: 120,
            desc: '万国建筑博览区，花石楼与公主楼掩映在绿树间，适合慢走拍照。',
            price: 0,
            ticket: 'free',
            rating: 4.7
          }
        ],
        meals: [
          { type: 'breakfast', name: '高铁早餐', desc: '车上简餐', cost: 20 },
          { type: 'lunch', name: '中山路春和楼', desc: '香酥鸡、蒸饺老字号', cost: 85 },
          { type: 'dinner', name: '登州路啤酒街', desc: '原浆啤酒配辣炒蛤蜊', cost: 110 }
        ],
        weather: { day: '晴', night: '多云', dayTemp: 28, nightTemp: 22, wind: '东南风', power: '3级' }
      },
      {
        desc: '全天崂山风景区，上午仰口看海，下午太清宫访道观。',
        transport: '旅游专线大巴 + 景区观光车',
        accommodation: '栈桥附近酒店',
        hotel: {
          name: '青岛栈桥海景亚朵轻居',
          address: '青岛市市南区太平路31号',
          lng: 120.319,
          lat: 36.059,
          priceRange: '¥400-560/晚',
          rating: '4.6',
          distance: '距崂山约45公里',
          type: '海景酒店',
          nightly: 460
        },
        spots: [
          {
            name: '崂山风景区',
            address: '青岛市崂山区梅岭路29号',
            lng: 120.62,
            lat: 36.19,
            duration: 240,
            desc: '海上名山第一，仰口觅天洞与太清宫海湾栈道景色绝佳。',
            price: 90,
            ticket: 'partial',
            rating: 4.7
          },
          {
            name: '太清宫',
            address: '青岛市崂山区崂山风景区太清游览区',
            lng: 120.66,
            lat: 36.135,
            duration: 100,
            desc: '道教全真派名观，古树参天，面朝大海环境清幽。',
            price: 27,
            ticket: 'paid',
            rating: 4.5
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '自助早餐', cost: 30 },
          { type: 'lunch', name: '崂山农家宴', desc: '崂山菇炖鸡、海菜凉粉', cost: 95 },
          { type: 'dinner', name: '台东步行街小吃', desc: '烤鱿鱼、海胆蒸蛋', cost: 80 }
        ],
        weather: { day: '多云', night: '晴', dayTemp: 27, nightTemp: 21, wind: '东风', power: '3级' }
      },
      {
        desc: '上午青岛啤酒博物馆，午后五四广场与奥帆中心，傍晚返程。',
        transport: '地铁2号线 + 步行',
        accommodation: '返程（无住宿）',
        spots: [
          {
            name: '青岛啤酒博物馆',
            address: '青岛市市北区登州路56号',
            lng: 120.345,
            lat: 36.08,
            duration: 100,
            desc: '百年老厂房改造，可参观酿造线并品尝原浆与纯生。',
            price: 60,
            ticket: 'paid',
            rating: 4.6
          },
          {
            name: '五四广场',
            address: '青岛市市南区东海西路',
            lng: 120.384,
            lat: 36.062,
            duration: 60,
            desc: '标志性红色雕塑“五月的风”，海滨步道视野开阔。',
            price: 0,
            ticket: 'free',
            rating: 4.5
          },
          {
            name: '奥帆中心',
            address: '青岛市市南区燕儿岛路1号',
            lng: 120.39,
            lat: 36.058,
            duration: 75,
            desc: '2008 年奥运帆船比赛场地，情人坝与灯塔是看日落好去处。',
            price: 0,
            ticket: 'free',
            rating: 4.6
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '退房前用餐', cost: 30 },
          { type: 'lunch', name: '云霄路美食街', desc: '鲅鱼水饺、葱烧海参', cost: 110 },
          { type: 'dinner', name: '青岛北站简餐', desc: '候车晚餐', cost: 40 }
        ],
        weather: { day: '晴', night: '晴', dayTemp: 28, nightTemp: 22, wind: '南风', power: '2级' }
      }
    ]
  },
  {
    id: `${SEED_ID_PREFIX}nanjing_3d`,
    city: '南京',
    startDate: '2026-10-18',
    origin: '苏州',
    transportMode: '公共交通',
    stayPreference: '新街口附近酒店',
    preferences: ['历史文化', '美食'],
    foodPreference: '金陵小吃',
    budgetLevel: '舒适',
    people: 2,
    transportCost: 280,
    suggestion: '10 月南京秋高气爽，中山陵与明孝陵需提前预约，建议早上前往避开团队客流；夫子庙夜游建议乘画舫体验秦淮灯影。',
    days: [
      {
        desc: '上午抵达后游总统府，下午南京博物院看历史馆与民国馆，晚上新街口觅食。',
        transport: '地铁2号线 + 步行',
        accommodation: '新街口商圈酒店',
        hotel: {
          name: '南京新街口金陵精选酒店',
          address: '南京市秦淮区中山南路88号',
          lng: 118.784,
          lat: 32.041,
          priceRange: '¥480-650/晚',
          rating: '4.7',
          distance: '距总统府约1.5公里',
          type: '舒适型酒店',
          nightly: 540
        },
        spots: [
          {
            name: '总统府',
            address: '南京市玄武区长江路292号',
            lng: 118.797,
            lat: 32.045,
            duration: 120,
            desc: '近代史遗址博物馆，煦园与子超楼中西合璧。',
            price: 35,
            ticket: 'paid',
            rating: 4.6
          },
          {
            name: '南京博物院',
            address: '南京市玄武区中山东路321号',
            lng: 118.83,
            lat: 32.04,
            duration: 180,
            desc: '中国三大博物馆之一，历史馆与民国馆极具代入感，免费需预约。',
            price: 0,
            ticket: 'free',
            rating: 4.8
          }
        ],
        meals: [
          { type: 'breakfast', name: '高铁早餐', desc: '车上简餐', cost: 25 },
          { type: 'lunch', name: '南京大牌档（新街口店）', desc: '盐水鸭、天王烤鸭包', cost: 90 },
          { type: 'dinner', name: '新街口小吃', desc: '鸭血粉丝汤、牛肉锅贴', cost: 65 }
        ],
        weather: { day: '晴', night: '多云', dayTemp: 22, nightTemp: 12, wind: '东北风', power: '2级' }
      },
      {
        desc: '全天钟山风景区：上午中山陵与明孝陵石象路，下午灵谷寺，傍晚返回市区。',
        transport: '地铁2号线 + 景区观光车',
        accommodation: '新街口商圈酒店',
        hotel: {
          name: '南京新街口金陵精选酒店',
          address: '南京市秦淮区中山南路88号',
          lng: 118.784,
          lat: 32.041,
          priceRange: '¥480-650/晚',
          rating: '4.7',
          distance: '距中山陵约6公里',
          type: '舒适型酒店',
          nightly: 540
        },
        spots: [
          {
            name: '中山陵',
            address: '南京市玄武区石象路7号',
            lng: 118.85,
            lat: 32.06,
            duration: 150,
            desc: '孙中山先生陵寝，392 级台阶拾级而上，博爱坊庄严肃穆。',
            price: 0,
            ticket: 'free',
            rating: 4.8
          },
          {
            name: '明孝陵',
            address: '南京市玄武区石象路7号',
            lng: 118.84,
            lat: 32.055,
            duration: 150,
            desc: '明太祖朱元璋与马皇后合葬陵，神道石象路秋色绝美。',
            price: 70,
            ticket: 'paid',
            rating: 4.7
          },
          {
            name: '灵谷寺',
            address: '南京市玄武区灵谷寺路2号',
            lng: 118.86,
            lat: 32.058,
            duration: 90,
            desc: '钟山南麓千年古刹，无梁殿与灵谷塔可登高远眺。',
            price: 35,
            ticket: 'paid',
            rating: 4.5
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '自助早餐', cost: 35 },
          { type: 'lunch', name: '中山陵景区江南味道', desc: '松鼠桂鱼、清炒时蔬', cost: 105 },
          { type: 'dinner', name: '新街口金陵小馆', desc: '美龄粥、桂花糖芋苗', cost: 80 }
        ],
        weather: { day: '多云', night: '晴', dayTemp: 21, nightTemp: 11, wind: '东风', power: '2级' }
      },
      {
        desc: '上午夫子庙与老门东，午后玄武湖散步，傍晚返程。',
        transport: '地铁3号线 + 步行',
        accommodation: '返程（无住宿）',
        spots: [
          {
            name: '夫子庙',
            address: '南京市秦淮区秦淮河北岸贡院街',
            lng: 118.79,
            lat: 32.02,
            duration: 90,
            desc: '供奉孔子的古建筑群，江南贡院可了解古代科举文化。',
            price: 0,
            ticket: 'free',
            rating: 4.5
          },
          {
            name: '老门东',
            address: '南京市秦淮区剪子巷54号',
            lng: 118.79,
            lat: 32.01,
            duration: 100,
            desc: '明清老城南街巷，青砖小瓦马头墙，小吃与手作店丰富。',
            price: 0,
            ticket: 'free',
            rating: 4.6
          },
          {
            name: '玄武湖',
            address: '南京市玄武区玄武巷1号',
            lng: 118.8,
            lat: 32.07,
            duration: 90,
            desc: '江南三大名湖之一，环湖步道可远眺明城墙与紫金山。',
            price: 0,
            ticket: 'free',
            rating: 4.6
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '退房前用餐', cost: 35 },
          { type: 'lunch', name: '老门东蒋有记锅贴', desc: '牛肉锅贴、鸭血粉丝', cost: 70 },
          { type: 'dinner', name: '南京南站简餐', desc: '候车晚餐', cost: 40 }
        ],
        weather: { day: '晴', night: '晴', dayTemp: 22, nightTemp: 12, wind: '北风', power: '2级' }
      }
    ]
  },
  {
    id: `${SEED_ID_PREFIX}changsha_2d`,
    city: '长沙',
    startDate: '2026-11-21',
    origin: '武汉',
    transportMode: '公共交通',
    stayPreference: '五一广场附近酒店',
    preferences: ['美食', '夜生活'],
    foodPreference: '湘菜与小吃',
    budgetLevel: '经济',
    people: 2,
    transportCost: 300,
    suggestion: '长沙美食偏辣，点菜可备注微辣；茶颜悦色与黑色经典几乎处处排队，错峰前往更快。橘子洲节假日有烟花，注意提前查公告。',
    days: [
      {
        desc: '中午抵达长沙，下午游橘子洲，晚上五一广场与太平老街逛吃夜宵。',
        transport: '地铁2号线 + 步行',
        accommodation: '五一广场附近酒店',
        hotel: {
          name: '长沙五一广场悦居酒店',
          address: '长沙市芙蓉区五一大道389号',
          lng: 112.977,
          lat: 28.196,
          priceRange: '¥300-420/晚',
          rating: '4.5',
          distance: '距太平老街约600米',
          type: '经济型酒店',
          nightly: 360
        },
        spots: [
          {
            name: '橘子洲',
            address: '长沙市岳麓区橘子洲头2号',
            lng: 112.96,
            lat: 28.19,
            duration: 150,
            desc: '湘江江心洲，青年毛泽东艺术雕塑气势磅礴，可乘观光小火车。',
            price: 0,
            ticket: 'free',
            rating: 4.7
          },
          {
            name: '太平老街',
            address: '长沙市天心区太平街',
            lng: 112.97,
            lat: 28.195,
            duration: 90,
            desc: '长沙保存最完整的古街区之一，贾谊故居与各色小吃店密布。',
            price: 0,
            ticket: 'free',
            rating: 4.5
          },
          {
            name: '五一广场',
            address: '长沙市芙蓉区五一大道',
            lng: 112.976,
            lat: 28.196,
            duration: 60,
            desc: '长沙夜生活核心区，IFS 国金中心与黄兴路步行街人流如织。',
            price: 0,
            ticket: 'free',
            rating: 4.5
          }
        ],
        meals: [
          { type: 'breakfast', name: '高铁早餐', desc: '车上简餐', cost: 20 },
          { type: 'lunch', name: '费大厨辣椒炒肉', desc: '招牌辣椒炒肉配米饭', cost: 80 },
          { type: 'dinner', name: '太平老街小吃', desc: '黑色经典臭豆腐、糖油粑粑', cost: 60 }
        ],
        weather: { day: '阴', night: '多云', dayTemp: 17, nightTemp: 10, wind: '北风', power: '2级' }
      },
      {
        desc: '上午岳麓山与岳麓书院，下午湖南省博物馆看马王堆，傍晚返程。',
        transport: '地铁4号线 + 公交',
        accommodation: '返程（无住宿）',
        spots: [
          {
            name: '岳麓山',
            address: '长沙市岳麓区登高路58号',
            lng: 112.94,
            lat: 28.18,
            duration: 150,
            desc: '南岳衡山七十二峰之一，爱晚亭红叶与麓山寺古韵相映。',
            price: 0,
            ticket: 'free',
            rating: 4.7
          },
          {
            name: '岳麓书院',
            address: '长沙市岳麓区湖南大学内',
            lng: 112.94,
            lat: 28.183,
            duration: 90,
            desc: '千年学府，惟楚有材于斯为盛，讲堂与御书楼古意盎然。',
            price: 40,
            ticket: 'paid',
            rating: 4.8
          },
          {
            name: '湖南博物院',
            address: '长沙市开福区东风路50号',
            lng: 112.99,
            lat: 28.21,
            duration: 150,
            desc: '马王堆汉墓陈列震撼，素纱襌衣与 T 型帛画必看，免费需预约。',
            price: 0,
            ticket: 'free',
            rating: 4.9
          }
        ],
        meals: [
          { type: 'breakfast', name: '酒店早餐', desc: '自助早餐', cost: 25 },
          { type: 'lunch', name: '岳麓山下湘菜馆', desc: '剁椒鱼头、小炒黄牛肉', cost: 95 },
          { type: 'dinner', name: '长沙南站简餐', desc: '候车晚餐', cost: 35 }
        ],
        weather: { day: '多云', night: '晴', dayTemp: 18, nightTemp: 9, wind: '北风', power: '3级' }
      }
    ]
  }
]

const buildRecord = (trip: SeedTrip): TripHistoryRecord => {
  const people = trip.people || 2
  const days: DayPlan[] = []
  const weather: WeatherInfo[] = []
  let totalAttractions = 0
  let totalMeals = 0
  let totalHotels = 0

  trip.days.forEach((d, idx) => {
    const date = addDays(trip.startDate, idx)
    const attractions: Attraction[] = d.spots.map((s) => {
      totalAttractions += s.price * people
      return {
        name: s.name,
        address: s.address,
        location: { longitude: s.lng, latitude: s.lat },
        visit_duration: s.duration,
        description: s.desc,
        category: '景点',
        rating: s.rating,
        ticket_price: s.price,
        ticket_type: s.ticket
      }
    })
    const meals: Meal[] = d.meals.map((m) => {
      totalMeals += m.cost * people
      return {
        type: m.type,
        name: m.name,
        description: m.desc,
        estimated_cost: m.cost
      }
    })
    let hotel: Hotel | undefined
    if (d.hotel) {
      totalHotels += d.hotel.nightly
      hotel = {
        name: d.hotel.name,
        address: d.hotel.address,
        location: { longitude: d.hotel.lng, latitude: d.hotel.lat },
        price_range: d.hotel.priceRange,
        rating: d.hotel.rating,
        distance: d.hotel.distance,
        type: d.hotel.type,
        estimated_cost: d.hotel.nightly
      }
    }
    days.push({
      date,
      day_index: idx,
      description: d.desc,
      transportation: d.transport,
      accommodation: d.accommodation,
      hotel,
      attractions,
      meals
    })
    weather.push({
      date,
      day_weather: d.weather.day,
      night_weather: d.weather.night,
      day_temp: d.weather.dayTemp,
      night_temp: d.weather.nightTemp,
      wind_direction: d.weather.wind,
      wind_power: d.weather.power
    })
  })

  const total = totalAttractions + totalHotels + totalMeals + trip.transportCost
  const budget: Budget = {
    total_attractions: totalAttractions,
    total_hotels: totalHotels,
    total_meals: totalMeals,
    total_transportation: trip.transportCost,
    total,
    per_person_cost: Math.round(total / people),
    display_cost: total,
    price_type: '总价'
  }

  const startDate = trip.startDate
  const endDate = addDays(trip.startDate, days.length - 1)
  const request: TripFormData = {
    city: trip.city,
    start_date: startDate,
    end_date: endDate,
    travel_days: days.length,
    transportation: trip.transportMode,
    accommodation: trip.stayPreference,
    preferences: trip.preferences,
    free_text_input: '',
    people_count: people,
    origin: trip.origin,
    budget_level: trip.budgetLevel,
    food_preference: trip.foodPreference,
    include_hotel: true,
    include_ticket: true,
    price_type: '总价'
  }

  const plan: TripPlan = {
    city: trip.city,
    start_date: startDate,
    end_date: endDate,
    days,
    weather_info: weather,
    overall_suggestions: trip.suggestion,
    budget
  }

  const createdAt = isoTime(addDays(startDate, -1), '20:00')
  const updatedAt = isoTime(endDate, '21:30')

  return {
    id: trip.id,
    title: `${trip.city} · ${days.length}天 · ${startDate} ~ ${endDate}`,
    request,
    versions: [
      {
        no: 1,
        plan,
        feedback: '',
        createdAt
      }
    ],
    currentVersion: 1,
    createdAt,
    updatedAt
  }
}

export const SEED_TRIP_RECORDS: TripHistoryRecord[] = SEED_TRIPS.map(buildRecord)
