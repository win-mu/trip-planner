# 部署指南

## 方案：Railway（后端） + Vercel（前端）

两个平台都免费，面试官可以直接访问。

---

## 第一步：部署后端到 Railway

1. 打开 https://railway.app ，用 GitHub 账号登录
2. 点 **New Project** → **Deploy from GitHub repo**
3. 选择你的仓库，Railway 会自动识别 `backend/` 目录
4. 进入项目 → **Variables** 标签，添加以下环境变量：

```
LLM_API_KEY=你的小米mimo密钥
LLM_BASE_URL=https://api.xiaomimimo.com/v1
LLM_MODEL_ID=mimo-v2.5
AMAP_API_KEY=你的高德密钥
CORS_ORIGINS=*
```

5. Railway 会自动构建并给你一个域名，类似：
   `https://trip-planner-xxxx.up.railway.app`

---

## 第二步：部署前端到 Vercel

1. 打开 https://vercel.com ，用 GitHub 账号登录
2. 点 **Add New** → **Project**
3. 选择你的仓库，Verceral 会自动识别 Vite 项目
4. 在 **Environment Variables** 里添加：

```
VITE_API_BASE_URL=https://trip-planner-xxxx.up.railway.app
```

5. 点 **Deploy**，等1分钟，给你一个域名：
   `https://trip-planner-xxxx.vercel.app`

---

## 第三步：测试

打开 Vercel 给的链接，填个目的地试试规划。

---

## 注意事项

- Railway 免费版闲置5分钟会休眠，第一次访问要等几秒唤醒
- Vercel 部署是静态的，改代码要重新 push 触发部署
- 环境变量里的 API Key 不要提交到代码里，只在平台配置
