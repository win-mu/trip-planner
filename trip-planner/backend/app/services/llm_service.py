"""LLM服务模块 - 基于LangChain"""

import os
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 全局LLM实例
_llm_instance = None


def get_llm() -> BaseChatModel:
    """
    获取LLM实例(单例模式)

    Returns:
        LangChain ChatModel实例
    """
    global _llm_instance

    if _llm_instance is None:
        # 直接从环境变量读取
        api_key = os.getenv("LLM_API_KEY")
        base_url = os.getenv("LLM_BASE_URL", "https://api.xiaomimimo.com/v1")
        model_name = os.getenv("LLM_MODEL_ID", "mimo-v2.5")

        print(f"LLM配置: base_url={base_url}, model={model_name}")

        if not api_key:
            raise ValueError("未配置API密钥，请检查.env文件中的LLM_API_KEY")

        _llm_instance = ChatOpenAI(
            model=model_name,
            temperature=0.7,
            max_tokens=4096,
            timeout=60,
            max_retries=2,
            api_key=api_key,
            base_url=base_url,
        )

        print(f"LLM服务初始化成功")

    return _llm_instance


def reset_llm():
    """重置LLM实例(用于测试或重新配置)"""
    global _llm_instance
    _llm_instance = None
