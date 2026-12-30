#!/usr/bin/env bash
# 默认端口登录页「维修中」开关：on 开启 / off 关闭 / status 查看
set -e
FILE=/var/www/portal/maintenance.json
case "${1:-status}" in
  on|1|true|open)
    printf '{"maintenance": true, "updated_at": "%s"}\n' "$(date --iso-8601=seconds)" > "$FILE"
    chmod 644 "$FILE"
    echo "维修中：已开启（默认端口登录/注册框显示维修中）"
    ;;
  off|0|false|close)
    printf '{"maintenance": false, "updated_at": "%s"}\n' "$(date --iso-8601=seconds)" > "$FILE"
    chmod 644 "$FILE"
    echo "维修中：已关闭（默认端口恢复登录/注册）"
    ;;
  status)
    cat "$FILE" 2>/dev/null || echo "状态文件不存在"
    ;;
  *)
    echo "用法: $0 on|off|status"
    exit 1
    ;;
esac
