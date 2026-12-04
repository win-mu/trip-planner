#!/bin/bash
# 旅游规划系统一键部署脚本
# 使用方法: bash deploy.sh

set -e

APP_NAME="trip-planner"
APP_DIR="/var/www/$APP_NAME"
REPO_URL="https://github.com/win-mu/trip-planner.git"
PORT=8000

echo "=========================================="
echo "  开始部署 $APP_NAME"
echo "=========================================="

# 1. 安装依赖
echo "[1/6] 安装系统依赖..."
apt-get update -qq
apt-get install -y -qq python3-pip python3-venv nginx git > /dev/null 2>&1

# 2. 克隆代码
echo "[2/6] 拉取代码..."
if [ -d "$APP_DIR" ]; then
    cd "$APP_DIR" && git pull origin master
else
    git clone "$REPO_URL" "$APP_DIR"
    cd "$APP_DIR"
fi

# 3. 配置后端
echo "[3/6] 配置后端..."
cd "$APP_DIR/backend"
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt -q

# 创建.env（如果不存在）
if [ ! -f .env ]; then
    cat > .env << 'ENVEOF'
LLM_API_KEY=你的小米key
LLM_BASE_URL=https://api.xiaomimimo.com/v1
LLM_MODEL_ID=mimo-v2.5
AMAP_API_KEY=你的高德key
CORS_ORIGINS=*
HOST=0.0.0.0
PORT=8000
LOG_LEVEL=info
ENVEOF
    echo "  请编辑 backend/.env 填入真实API Key"
fi

# 4. 配置systemd服务
echo "[4/6] 配置后端服务..."
cat > /etc/systemd/system/$APP_NAME.service << EOF
[Unit]
Description=Trip Planner Backend
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=$APP_DIR/backend
ExecStart=$APP_DIR/backend/venv/bin/uvicorn app.api.main:app --host 0.0.0.0 --port $PORT
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable $APP_NAME
systemctl restart $APP_NAME

# 5. 构建前端
echo "[5/6] 构建前端..."
cd "$APP_DIR/frontend"
npm install --silent
npm run build

# 配置nginx
echo "[6/6] 配置Nginx..."
cat > /etc/nginx/sites-available/$APP_NAME << NGINXEOF
server {
    listen 80;
    server_name _;

    # 前端静态文件
    location / {
        root $APP_DIR/frontend/dist;
        index index.html;
        try_files \$uri \$uri/ /index.html;
    }

    # 后端API反向代理
    location /api/ {
        proxy_pass http://127.0.0.1:$PORT;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_read_timeout 300s;
        proxy_connect_timeout 75s;
    }

    # API文档
    location /docs {
        proxy_pass http://127.0.0.1:$PORT;
        proxy_set_header Host \$host;
    }
    location /redoc {
        proxy_pass http://127.0.0.1:$PORT;
        proxy_set_header Host \$host;
    }
    location /openapi.json {
        proxy_pass http://127.0.0.1:$PORT;
        proxy_set_header Host \$host;
    }
}
NGINXEOF

ln -sf /etc/nginx/sites-available/$APP_NAME /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl restart nginx

echo ""
echo "=========================================="
echo "  部署完成！"
echo "=========================================="
echo "  前端: http://47.112.142.87"
echo "  API:  http://47.112.142.87/api/trip/plan"
echo "  文档: http://47.112.142.87/docs"
echo ""
echo "  下一步: 编辑 $APP_DIR/backend/.env 填入API Key"
echo "  然后: systemctl restart $APP_NAME"
echo "=========================================="
