"""缓存服务 - 存储搜索结果，避免重复调用API"""

import json
import os
import time
from pathlib import Path
from typing import Optional, Any

# 缓存文件路径
CACHE_DIR = Path(__file__).parent.parent.parent / "cache"
CACHE_FILE = CACHE_DIR / "search_cache.json"

# 缓存过期时间（秒）
EXPIRE_TIME = 7 * 24 * 3600  # 7天


class CacheService:
    """搜索结果缓存"""

    def __init__(self):
        self._cache = {}
        self._load_cache()

    def _load_cache(self):
        """从文件加载缓存"""
        try:
            if CACHE_FILE.exists():
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    self._cache = json.load(f)
                print(f"[缓存] 加载了 {len(self._cache)} 条缓存记录")
        except Exception as e:
            print(f"[缓存] 加载失败: {e}")
            self._cache = {}

    def _save_cache(self):
        """保存缓存到文件"""
        try:
            CACHE_DIR.mkdir(exist_ok=True)
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(self._cache, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[缓存] 保存失败: {e}")

    def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        if key in self._cache:
            entry = self._cache[key]
            # 检查是否过期
            if time.time() - entry.get("timestamp", 0) < EXPIRE_TIME:
                print(f"[缓存] 命中: {key}")
                return entry["data"]
            else:
                del self._cache[key]
        return None

    def set(self, key: str, data: Any):
        """设置缓存"""
        self._cache[key] = {
            "data": data,
            "timestamp": time.time()
        }
        self._save_cache()
        print(f"[缓存] 保存: {key}")

    def clear(self):
        """清空缓存"""
        self._cache = {}
        self._save_cache()


# 全局缓存实例
_cache_service = None


def get_cache_service() -> CacheService:
    """获取缓存服务实例(单例模式)"""
    global _cache_service

    if _cache_service is None:
        _cache_service = CacheService()

    return _cache_service
