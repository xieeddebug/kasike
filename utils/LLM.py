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
    def __init__(
        self,
        model: str = None,
        max_retries: int = None,
        retry_delay: float = None,
        temperature: float = None,
        max_tokens: int = None,
        request_timeout: int = None,
    ) -> None:
        # 尝试从 config 加载默认值
        try:
            kasik_dir = os.path.join(
                os.path.dirname(os.path.dirname(__file__)), "kasik"
            )
            if kasik_dir not in sys.path:
                sys.path.insert(0, kasik_dir)
            from config import config

            self.model = model or config.MODEL_NAME
            self.max_retries = (
                max_retries if max_retries is not None else config.LLM_MAX_RETRIES
            )
            self.retry_delay = (
                retry_delay if retry_delay is not None else config.LLM_RETRY_DELAY
            )
            self.temperature = (
                temperature if temperature is not None else config.TEMPERATURE
            )
            self.max_tokens = (
                max_tokens if max_tokens is not None else config.MAX_TOKENS
            )
            self.request_timeout = (
                request_timeout
                if request_timeout is not None
                else config.REQUEST_TIMEOUT
            )
        except ImportError:
            # 如果无法导入 config，使用默认值
            self.model = model or "deepseek"
            self.max_retries = max_retries if max_retries is not None else 3
            self.retry_delay = retry_delay if retry_delay is not None else 5.0
            self.temperature = temperature if temperature is not None else 0.2
            self.max_tokens = max_tokens if max_tokens is not None else 4096
            self.request_timeout = (
                request_timeout if request_timeout is not None else 120
            )

    def chat(
        self, prompt: str, history: List[dict], content: str, use_template: bool = True
    ) -> str:
        """
        统一封装的聊天调用（带重试机制）：
        - 模型名优先级：CLOUD_MODEL > OPENAI_API_MODEL > self.model
        - Key / Base URL 优先级：CLOUD_* > OPENAI_*
        - 支持自动重试（针对 502/503/504 等服务器错误）

        Args:
            prompt: 提示词或完整消息
            history: 历史对话
            content: 上下文内容
            use_template: 是否使用内部模板包装（默认True）。
                          设为False时直接使用prompt作为消息内容。
        """
        import time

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
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            streaming=False,  # 非流式输出，更稳定
            request_timeout=self.request_timeout,
        )

        # 构造最终要发送给模型的内容
        if use_template:
            # 使用内部模板包装
            final_content = RAG_PROMPT_TEMPLATE.format(question=prompt, context=content)
        else:
            # 直接使用传入的prompt（已经是完整消息）
            final_content = prompt

        # 如果上层传了 history，就保留兼容；否则只发单轮消息，避免不必要的复杂度
        if history:
            messages = [HumanMessage(content=msg["content"]) for msg in history] + [
                HumanMessage(content=final_content)
            ]
        else:
            messages = [HumanMessage(content=final_content)]

        last_exception = None

        for attempt in range(self.max_retries):
            try:
                # 使用LangChain进行对话
                response = llm.invoke(messages)
                return response.content

            except Exception as e:
                last_exception = e

                # 获取HTTP状态码
                resp = getattr(e, "response", None)
                status = getattr(resp, "status_code", None)

                # 判断是否是可重试的错误（502/503/504/超时等）
                is_retryable = False
                error_str = str(e).lower()
                if status in [502, 503, 504]:
                    is_retryable = True
                elif "timeout" in error_str or "time-out" in error_str:
                    is_retryable = True
                elif "connection" in error_str:
                    is_retryable = True

                if is_retryable and attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (attempt + 1)  # 递增等待时间
                    print(
                        f"\n⚠️  服务器错误 (HTTP {status or '超时'})，{wait_time:.0f}秒后重试 ({attempt + 1}/{self.max_retries})..."
                    )
                    time.sleep(wait_time)
                    continue

                # 不可重试或已达最大重试次数，打印错误信息
                err_prefix = "LLM 调用异常: " + repr(e)[:300]
                print("\n❌", err_prefix)

                # 如果是带有 response 的 HTTP 异常，尽量打印状态码和部分响应体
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

        # 如果所有重试都失败了
        if last_exception:
            raise last_exception


if __name__ == "__main__":
    model = OpenAIChat()
    response = model.chat("中国的首都是哪里？", [], "中国的首都是北京。")
    print(response)
