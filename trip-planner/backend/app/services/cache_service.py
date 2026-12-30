"""缓存服务 - 线程安全 + Redis 优先（自动降级本地原子文件缓存）+ 分类型 TTL"""

import json
import logging
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

# 缓存文件路径
CACHE_DIR = Path(__file__).parent.parent.parent / "cache"
CACHE_FILE = CACHE_DIR / "search_cache.json"

# 默认分类型 TTL（秒）
TTL_POI = 7 * 24 * 3600       # POI / 景点 / 酒店元数据：7 天
TTL_ROUTE = 7 * 24 * 3600     # 路线规划腿：7 天
TTL_TICKET = 24 * 3600        # 门票搜索：24 小时
TTL_WEATHER = 2 * 3600        # 天气预报：2 小时
EXPIRE_TIME = TTL_POI         # 向后兼容默认 7 天


class CacheService:
    """线程安全缓存：优先使用 Redis（配置 REDIS_URL 时），不可用自动降级内存 + 原子文件持久化"""

    def __init__(self):
        self._lock = threading.Lock()
        self._cache: dict = {}
        self._redis = None
        self._redis_checked = False
        self._load_cache()

    def _get_redis(self):
        if self._redis_checked:
            return self._redis
        self._redis_checked = True
        url = os.getenv("REDIS_URL", "").strip()
        if not url:
            return None
        try:
            import redis as redis_lib
            client = redis_lib.Redis.from_url(
                url,
                socket_connect_timeout=1,
                socket_timeout=1,
                decode_responses=True,
                protocol=2,
            )
            client.ping()
            self._redis = client
            logger.info("[缓存] 已连接 Redis: %s", url)
        except Exception as e:
            logger.warning("[缓存] Redis 不可用，降级本地缓存: %s", e)
            self._redis = None
        return self._redis

    def _load_cache(self):
        """从文件加载缓存"""
        try:
            if CACHE_FILE.exists():
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self._cache = data
                    logger.info("[缓存] 加载了 %d 条本地缓存记录", len(self._cache))
        except Exception as e:
            logger.warning("[缓存] 加载失败: %s", e)
            self._cache = {}

    def _save_cache(self):
        """原子写入本地文件缓存（先写临时文件再 replace，防并发写坏 JSON）"""
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            fd, tmp_path = tempfile.mkstemp(dir=str(CACHE_DIR), suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(self._cache, f, ensure_ascii=False)
                os.replace(tmp_path, CACHE_FILE)
            except Exception:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
                raise
        except Exception as e:
            logger.warning("[缓存] 保存失败: %s", e)

    def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        r = self._get_redis()
        if r is not None:
            try:
                raw = r.get(f"trip:{key}")
                if raw is not None:
                    return json.loads(raw)
            except Exception as e:
                logger.warning("[缓存] Redis 读取失败(%s): %s", key, e)

        now = time.time()
        with self._lock:
            entry = self._cache.get(key)
            if not entry:
                return None
            ttl = entry.get("ttl", EXPIRE_TIME)
            if now - entry.get("timestamp", 0) < ttl:
                return entry.get("data")
            self._cache.pop(key, None)
        return None

    def set(self, key: str, data: Any, ttl: int = EXPIRE_TIME):
        """设置缓存（支持按数据类型指定 TTL）"""
        r = self._get_redis()
        if r is not None:
            try:
                r.setex(f"trip:{key}", ttl, json.dumps(data, ensure_ascii=False, default=str))
                return
            except Exception as e:
                logger.warning("[缓存] Redis 写入失败(%s): %s", key, e)

        with self._lock:
            # 防止本地缓存无限膨胀
            if len(self._cache) > 2000:
                now = time.time()
                self._cache = {
                    k: v for k, v in self._cache.items()
                    if now - v.get("timestamp", 0) < v.get("ttl", EXPIRE_TIME)
                }
            self._cache[key] = {
                "data": data,
                "timestamp": time.time(),
                "ttl": ttl,
            }
            self._save_cache()

    def clear(self):
        """清空本地缓存"""
        with self._lock:
            self._cache = {}
            self._save_cache()


# 全局缓存实例
_cache_service: Optional[CacheService] = None
_cache_init_lock = threading.Lock()


def get_cache_service() -> CacheService:
    """获取缓存服务实例(线程安全单例)"""
    global _cache_service
    if _cache_service is None:
        with _cache_init_lock:
            if _cache_service is None:
                _cache_service = CacheService()
    return _cache_service
