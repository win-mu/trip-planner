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
        """批量搜索多个景点门票价格（只调用一次API）"""
        if not attraction_names:
            return ""

        names_str = "+".join(attraction_names[:3])
        query = f"{city} {names_str} 门票价格"
        results = self.search(query, count=5)

        if not results:
            return ""

        content = "\n".join([f"{r['title']}: {r['content']}" for r in results])
        return content


# 全局服务实例
_qianfan_service = None


def get_qianfan_service() -> QianfanService:
    """获取百度千帆服务实例(单例模式)"""
    global _qianfan_service

    if _qianfan_service is None:
        _qianfan_service = QianfanService()

    return _qianfan_service
