#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
总结Agent - 负责汇总各个检索Agent的答案
"""

import os
import sys
from typing import List

# 添加utils目录到路径
base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
utils_dir = os.path.join(base_dir, "utils")
if utils_dir not in sys.path:
    sys.path.insert(0, utils_dir)

from LLM import OpenAIChat
from kasik.config import config
from .models import AgentResponse


class SummarizerAgent:
    """总结Agent - 负责汇总各个检索Agent的答案"""

    def __init__(self):
        self.llm_client = OpenAIChat(model=config.MODEL_NAME)

    def summarize(self, question: str, agent_responses: List[AgentResponse]) -> str:
        """
        汇总多个Agent的响应，生成最终答案

        Args:
            question: 用户问题
            agent_responses: 各个Agent的响应列表

        Returns:
            最终答案
        """
        print(f"\n{'='*80}")
        print(f"📝 总结Agent正在汇总答案...")
        print(f"{'='*80}")

        # 过滤有效响应
        valid_responses = [r for r in agent_responses if r.confidence > 0.3]

        if not valid_responses:
            return "抱歉，在所有文档库中都未找到相关信息。"

        # 构建总结prompt
        sources_info = []
        for resp in valid_responses:
            sources_info.append(
                f"""
【{resp.agent_name}】
置信度: {resp.confidence:.2f}
检索到的信息:
{resp.content[:1000]}  # 限制长度
"""
            )

        summary_prompt = f"""你是一个专业的信息总结Agent。现在有多个文档检索Agent分别从不同的文档库中检索了信息。
请综合这些信息，给出一个完整、准确的答案。

用户问题：
{question}

各Agent检索的信息：
{'='*80}
{''.join(sources_info)}

请要求：
1. 综合所有来源的信息，给出完整答案


请给出最终答案："""
        # 2. 如果不同来源有矛盾，请指出
        # 3. 标注信息来自哪个文档库
        # 4. 使用专业术语，条理清晰
        # 5. 如果信息不足，明确指出

        try:
            answer = self.llm_client.chat(summary_prompt, [], "")
            print(f"✅ 总结完成")
            return answer

        except Exception as e:
            print(f"❌ 总结失败: {str(e)}")
            # 降级方案：直接拼接
            return self._simple_concatenation(question, valid_responses)

    def _simple_concatenation(
        self, question: str, responses: List[AgentResponse]
    ) -> str:
        """简单拼接方案（降级）"""
        answer_parts = [f"根据多个文档库的检索结果，回答如下：\n"]

        for resp in responses:
            answer_parts.append(f"\n【来自{resp.category.value}】")
            answer_parts.append(resp.content[:500])

        return "\n".join(answer_parts)
