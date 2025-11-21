#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
多Agent协调器 - 整体流程控制
"""

from typing import Dict, Any, Optional

from .models import DocumentCategory
from .router_agent import RouterAgent
from .retriever_agent import DocumentRetrieverAgent
from .summarizer_agent import SummarizerAgent


class MultiAgentOrchestrator:
    """多Agent协调器 - 整体流程控制"""

    def __init__(self, vector_dbs: Dict[DocumentCategory, Any], embedding_model):
        """
        初始化协调器

        Args:
            vector_dbs: 各类别的向量数据库字典
            embedding_model: embedding模型
        """
        self.vector_dbs = vector_dbs
        self.embedding_model = embedding_model

        # 初始化各个Agent
        self.router_agent = RouterAgent()
        self.summarizer_agent = SummarizerAgent()

        # 初始化文档检索Agents
        self.retriever_agents = {}
        for category, vector_db in vector_dbs.items():
            self.retriever_agents[category] = DocumentRetrieverAgent(
                category, vector_db, embedding_model
            )

        print("✅ 多Agent系统初始化完成")
        print(f"   - 可用文档库: {len(vector_dbs)}")
        print(f"   - 检索Agent数: {len(self.retriever_agents)}")

    def answer_question(
        self, question: str, max_categories: int = 3, k_per_agent: int = 10
    ) -> Dict[str, Any]:
        """
        使用多Agent系统回答问题

        Args:
            question: 用户问题
            max_categories: 最多查询的类别数
            k_per_agent: 每个Agent检索的文档数

        Returns:
            包含答案和详细信息的字典
        """
        print(f"\n{'='*80}")
        print(f"🚀 多Agent系统开始处理问题")
        print(f"{'='*80}")
        print(f"问题: {question}\n")

        # 步骤1: 路由问题
        selected_categories = self.router_agent.route_question(question, max_categories)

        # 步骤2: 并行检索
        agent_responses = []
        for category in selected_categories:
            if category in self.retriever_agents:
                response = self.retriever_agents[category].retrieve(
                    question, k_per_agent
                )
                agent_responses.append(response)

        # 步骤3: 总结答案
        final_answer = self.summarizer_agent.summarize(question, agent_responses)

        # 构建完整响应
        result = {
            "question": question,
            "answer": final_answer,
            "selected_categories": [cat.value for cat in selected_categories],
            "agent_responses": [
                {
                    "agent": resp.agent_name,
                    "category": resp.category.value,
                    "confidence": resp.confidence,
                    "retrieved_count": resp.metadata.get("retrieved_count", 0),
                }
                for resp in agent_responses
            ],
            "total_retrieved": sum(len(resp.context_docs) for resp in agent_responses),
        }

        print(f"\n{'='*80}")
        print(f"✅ 多Agent系统处理完成")
        print(f"{'='*80}")

        return result


# 全局多Agent系统实例
multi_agent_system: Optional[MultiAgentOrchestrator] = None


def get_multi_agent_system(vector_dbs: Dict[DocumentCategory, Any], embedding_model):
    """获取或创建多Agent系统实例"""
    global multi_agent_system

    if multi_agent_system is None:
        multi_agent_system = MultiAgentOrchestrator(vector_dbs, embedding_model)

    return multi_agent_system
