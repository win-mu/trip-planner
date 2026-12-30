"""百度千帆搜索服务"""

import os
import httpx
from typing import Optional
from dotenv import load_dotenv

load_dotenv()


class QianfanService:
    """百度千帆搜索服务（Bearer Token认证）"""

    def __init__(self):
        self.api_key = os.getenv("QIANFAN_API_KEY", "")
        self.base_url = "https://qianfan.baidubce.com"

    def _headers(self) -> dict:
        """构建请求头"""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def search(self, query: str, count: int = 5) -> list:
        """搜索并返回结果"""
        try:
            url = f"{self.base_url}/v2/ai_search"
            payload = {
                "messages": [{"role": "user", "content": query}],
                "search_depth": "basic"
            }

            with httpx.Client(timeout=30, headers=self._headers()) as client:
                resp = client.post(url, json=payload)
                data = resp.json()

                results = []
                for item in data.get("references", [])[:count]:
                    results.append({
                        "title": item.get("title", ""),
                        "content": item.get("content", ""),
                        "url": item.get("url", "")
                    })
                return results

        except Exception as e:
            print(f"[WARN] 百度千帆搜索失败: {e}")
            return []

    def search_ticket_price(self, attraction_name: str, city: str) -> Optional[str]:
        """搜索景点门票价格"""
        query = f"{city}{attraction_name}门票价格 多少钱"
        results = self.search(query, count=3)

        if not results:
            return None

        content = "\n".join([f"{r['title']}: {r['content']}" for r in results])
        return content

    def batch_search_ticket_prices(self, attraction_names: list, city: str) -> str:
        """分批搜索所有景点门票价格（修复原前3个硬截断，接入 24 小时缓存）"""
        if not attraction_names:
            return ""

        from .cache_service import get_cache_service, TTL_TICKET

        cache = get_cache_service()
        # 去重并限制上限（最多 12 个景点，按 3 个一组分批检索）
        cleaned = []
        seen = set()
        for n in attraction_names:
            s = str(n or "").strip()
            if s and s not in seen:
                seen.add(s)
                cleaned.append(s)
        cleaned = cleaned[:12]

        cache_key = f"qianfan:tickets:{city}:{'|'.join(sorted(cleaned))}"
        cached = cache.get(cache_key)
        if isinstance(cached, str) and cached:
            return cached

        all_chunks = []
        for i in range(0, len(cleaned), 3):
            batch = cleaned[i:i + 3]
            names_str = "+".join(batch)
            query = f"{city} {names_str} 门票价格"
            results = self.search(query, count=5)
            for r in results:
                all_chunks.append(f"{r['title']}: {r['content']}")

        content = "\n".join(all_chunks)
        if content:
            cache.set(cache_key, content, ttl=TTL_TICKET)
        return content


# 全局服务实例
_qianfan_service = None


def get_qianfan_service() -> QianfanService:
    """获取百度千帆服务实例(单例模式)"""
    global _qianfan_service

    if _qianfan_service is None:
        _qianfan_service = QianfanService()

    return _qianfan_service
