# LangGraph智能旅行助手 🌍✈️

> **前端|公网**: http://47.112.142.87

```
cd D:\python\BYSJ\pythonProject1\trip-planner\backend
uvicorn app.api.main:app --reload --host 0.0.0.0 --port 8000

cd D:\python\BYSJ\pythonProject1\trip-planner\frontend
npm run dev
```

基于LangGraph框架构建的智能旅行规划多智能体系统,集成高德地图API,提供个性化的旅行计划生成。

## ✨ 功能特点

- 🤖 **LangGraph状态机**: 基于StateGraph的显式节点+边结构,清晰的工作流编排
- 🗺️ **高德地图集成**: 直接调用高德REST API,支持景点搜索、天气查询、路线规划
- 🔄 **多智能体协作**: 景点搜索→天气查询→酒店搜索→行程生成的流水线架构
- 🧠 **小米mimo模型**: 集成小米mimo-v2.5作为默认LLM
- 📱 **完整功能**: 包含住宿、交通、餐饮和景点游览时间推荐

## 🏗️ 技术栈

### 后端
- **框架**: LangGraph (StateGraph状态机)
- **API**: FastAPI
- **地图服务**: 高德地图 REST API
- **LLM**: 小米mimo-v2.5 (可配置其他模型)

### 前端
- **框架**: Vue 3 + TypeScript
- **构建工具**: Vite
- **UI组件库**: Ant Design Vue
- **地图服务**: 高德地图 JavaScript API

## 📁 项目结构

```
helloagents-trip-planner/
├── backend/                    # 后端服务
│   ├── app/
│   │   ├── agents/            # LangGraph Agent
│   │   │   └── trip_planner_agent.py  # StateGraph定义
│   │   ├── api/               # FastAPI路由
│   │   │   ├── main.py
│   │   │   └── routes/
│   │   ├── services/          # 服务层
│   │   │   ├── amap_service.py      # 高德地图API
│   │   │   └── llm_service.py       # LLM服务
│   │   ├── models/            # 数据模型
│   │   │   └── schemas.py
│   │   └── config.py          # 配置管理
│   ├── requirements.txt
│   ├── .env.example
│   └── .env                   # 环境变量配置
├── .venv/                     # Python虚拟环境
└── README.md
```

## 🚀 快速开始

### 前提条件

- Python 3.10+
- 高德地图API密钥 (Web服务API)
- 小米API密钥 (或其他LLM API)

### 安装步骤

1. 进入项目目录
```bash
cd trip-planner
```

2. 激活虚拟环境
```bash
# Windows
.venv\Scripts\activate

# Linux/Mac
source .venv/bin/activate
```

3. 配置环境变量
```bash
cp backend/.env.example backend/.env
# 编辑 backend/.env 文件,填入API密钥
```

4. 启动后端服务
```bash
cd backend
uvicorn app.api.main:app --reload --host 0.0.0.0 --port 8000
```

## 📝 环境变量配置

编辑 `backend/.env`:

```env
# LLM配置 - 小米mimo模型
LLM_API_KEY=你的小米API密钥
LLM_BASE_URL=https://api.xiaomimimo.com/anthropic
LLM_MODEL_ID=mimo-v2.5

# 高德地图API
AMAP_API_KEY=你的高德地图密钥

# 服务器配置
HOST=0.0.0.0
PORT=8000
```

## 🔄 LangGraph架构

### 状态定义

```python
class TripState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], "对话消息"]
    current_step: str
    city: str
    start_date: str
    end_date: str
    travel_days: int
    attractions: list
    weather_info: list
    hotels: list
    itinerary: dict
    ...
```

### 节点定义

```python
# 景点搜索节点
def attraction_search_node(state: TripState) -> dict:
    amap = get_amap_service()
    pois = amap.search_poi(preferences, city)
    return {"attractions": [...], "current_step": "weather_query"}

# 天气查询节点
def weather_query_node(state: TripState) -> dict:
    amap = get_amap_service()
    weather_list = amap.get_weather(city)
    return {"weather_info": [...], "current_step": "hotel_search"}

# 酒店搜索节点
def hotel_search_node(state: TripState) -> dict:
    amap = get_amap_service()
    pois = amap.search_poi("酒店", city)
    return {"hotels": [...], "current_step": "itinerary_generation"}

# 行程生成节点
def itinerary_generation_node(state: TripState) -> dict:
    # 整合所有信息生成行程
    return {"itinerary": {...}, "current_step": "final_output"}
```

### 状态图构建

```python
# 创建StateGraph
workflow = StateGraph(TripState)

# 添加节点
workflow.add_node("attraction_search", attraction_search_node)
workflow.add_node("weather_query", weather_query_node)
workflow.add_node("hotel_search", hotel_search_node)
workflow.add_node("itinerary_generation", itinerary_generation_node)
workflow.add_node("final_output", final_output_node)

# 设置入口
workflow.set_entry_point("attraction_search")

# 添加条件边
workflow.add_conditional_edges("attraction_search", should_continue, {...})
workflow.add_conditional_edges("weather_query", should_continue, {...})
workflow.add_conditional_edges("hotel_search", should_continue, {...})
workflow.add_conditional_edges("itinerary_generation", should_continue, {...})
workflow.add_edge("final_output", END)

# 编译图
graph = workflow.compile(checkpointer=MemorySaver())
```

### 工作流程

```
┌─────────────────┐
│ attraction_search│ ← 入口点
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  weather_query  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   hotel_search  │
└────────┬────────┘
         │
         ▼
┌─────────────────────┐
│ itinerary_generation│
└────────┬────────────┘
         │
         ▼
┌─────────────────┐
│  final_output   │
└────────┬────────┘
         │
         ▼
        END
```

## 📄 API文档

启动服务后访问: `http://localhost:8000/docs`

主要端点:
- `POST /api/trip/plan` - 生成旅行计划
- `GET /api/trip/health` - 健康检查

## 🔧 核心实现

### 高德地图服务

```python
from backend.app.services.amap_service import get_amap_service

amap = get_amap_service()

# 搜索景点
pois = amap.search_poi("历史文化", "北京")

# 查询天气
weather = amap.get_weather("北京")

# 规划路线
route = amap.plan_route("起点地址", "终点地址", route_type="walking")
```

### LangGraph调用

```python
from backend.app.agents.trip_planner_agent import trip_graph

# 初始状态
initial_state = {
    "city": "北京",
    "start_date": "2025-06-01",
    "end_date": "2025-06-03",
    "travel_days": 3,
    ...
}

# 运行状态图
result = trip_graph.invoke(initial_state)

# 获取行程
itinerary = result["itinerary"]
```

## 🤝 贡献指南

欢迎提交Pull Request或Issue!

## 📜 开源协议

CC BY-NC-SA 4.0

## 🙏 致谢

- [LangGraph](https://github.com/langchain-ai/langgraph) - 状态机框架
- [LangChain](https://github.com/langchain-ai/langchain) - LLM应用框架
- [高德地图开放平台](https://lbs.amap.com/) - 地图服务
- [小米大模型](https://api.xiaomimimo.com/) - LLM服务

---

**LangGraph智能旅行助手** - 让旅行计划变得简单而智能 🌈
