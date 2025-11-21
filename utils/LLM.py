#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   LLM.py
@Time    :   2025/11/10
@Ref   :   不要葱姜蒜
"""
import os
import sys
from typing import Dict, List, Optional, Tuple, Union
from openai import OpenAI
from langchain_openai import ChatOpenAI
from langchain_core.messages.human import HumanMessage
from langchain_core.callbacks import StdOutCallbackHandler
from dotenv import load_dotenv, find_dotenv

_ = load_dotenv(find_dotenv())

# 导入prompt加载器
prompts_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts")
sys.path.insert(0, prompts_dir)

try:
    from prompt_loader import load_prompt, PromptNames

    RAG_PROMPT_TEMPLATE = load_prompt(PromptNames.BASIC_RAG)
except Exception as e:
    print(f"⚠️  加载prompt失败，使用默认模板: {str(e)}")
    # 保留默认模板作为后备
    RAG_PROMPT_TEMPLATE = """
使用以上下文来回答用户的问题。如果你不知道答案，就说你不知道。总是使用中文回答。

用户提问：{question}

参考文档内容：
{context}


请基于以上文档回答：
"""


class BaseModel:
    def __init__(self, model) -> None:
        self.model = model

    def chat(self, prompt: str, history: List[dict], content: str) -> str:
        pass

    def load_model(self):
        pass


class OpenAIChat(BaseModel):
    def __init__(self, model: str = "deepseek") -> None:
        self.model = model

    def chat(self, prompt: str, history: List[dict], content: str) -> str:
        """
        统一封装的聊天调用：
        - 模型名优先级：CLOUD_MODEL > OPENAI_API_MODEL > self.model
        - Key / Base URL 优先级：CLOUD_* > OPENAI_*
        这样你既可以用 CLOUD_*，也可以直接沿用 OPENAI_* 的配置。
        """
        # 选择模型名称
        model_name = (
            os.getenv("CLOUD_MODEL") or os.getenv("OPENAI_API_MODEL") or self.model
        )
        if not isinstance(model_name, str) or not model_name.strip():
            raise ValueError(
                "未配置可用的模型名称，请设置环境变量 CLOUD_MODEL 或 OPENAI_API_MODEL，"
                "或在 OpenAIChat(model=...) 中传入模型名。"
            )

        # 选择 API Key 和 Base URL
        api_key = os.getenv("CLOUD_API_KEY") or os.getenv("OPENAI_API_KEY")
        api_base = os.getenv("CLOUD_BASE_URL") or os.getenv("OPENAI_BASE_URL")

        llm = ChatOpenAI(
            model_name=model_name,
            openai_api_key=api_key,
            openai_api_base=api_base,
            callbacks=[StdOutCallbackHandler()],  # 实时打印生成内容
            temperature=0.7,
            max_tokens=4096,  # 输出上限，远低于上下文 128k
            streaming=False,  # 非流式输出，更稳定
        )

        # 构造最终要发送给模型的内容
        final_content = RAG_PROMPT_TEMPLATE.format(question=prompt, context=content)

        # 如果上层传了 history，就保留兼容；否则只发单轮消息，避免不必要的复杂度
        if history:
            messages = [HumanMessage(content=msg["content"]) for msg in history] + [
                HumanMessage(content=final_content)
            ]
        else:
            messages = [HumanMessage(content=final_content)]

        try:
            # 使用LangChain进行对话
            response = llm.invoke(messages)
            return response.content
        except Exception as e:
            # 增强错误日志，方便排查 400 等问题
            err_prefix = "LLM 调用异常: " + repr(e)[:300]
            print("\n❌", err_prefix)

            # 如果是带有 response 的 HTTP 异常，尽量打印状态码和部分响应体
            resp = getattr(e, "response", None)
            status = getattr(resp, "status_code", None)
            text = None
            try:
                if resp is not None and hasattr(resp, "text"):
                    text = resp.text[:500]
            except Exception:
                text = None

            if status is not None:
                print(f"⚠️  HTTP 状态码: {status}")
            if text:
                print(f"⚠️  响应内容片段: {text}")

            # 继续向上抛出，让上层重试/缩短上下文的逻辑生效
            raise


if __name__ == "__main__":
    model = OpenAIChat()
    response = model.chat("中国的首都是哪里？", [], "中国的首都是北京。")
    print(response)
