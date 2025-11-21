#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
文档检索Agent - 负责从特定向量库检索信息
"""

from .models import DocumentCategory, AgentResponse


class DocumentRetrieverAgent:
    """文档检索Agent - 负责从特定向量库检索信息"""

    def __init__(self, category: DocumentCategory, vector_db, embedding_model):
        self.category = category
        self.vector_db = vector_db
        self.embedding_model = embedding_model
        self.name = f"{category.value}检索Agent"

    def retrieve(self, question: str, k: int = 10) -> AgentResponse:
        """
        从向量库检索相关文档

        Args:
            question: 用户问题
            k: 检索数量

        Returns:
            Agent响应
        """
        print(f"\n📚 [{self.name}] 正在检索...")

        try:
            # 从向量库检索
            contexts = self.vector_db.query(
                question, EmbeddingModel=self.embedding_model, k=k
            )

            if not contexts:
                print(f"   ⚠️  未找到相关文档")
                return AgentResponse(
                    agent_name=self.name,
                    category=self.category,
                    content="未找到相关信息",
                    context_docs=[],
                    confidence=0.0,
                    metadata={"retrieved_count": 0},
                )

            # 简单合并上下文
            combined_content = "\n\n".join(
                [
                    f"[文档片段{i+1}]\n{ctx}"
                    for i, ctx in enumerate(contexts[:5])  # 只取前5个
                ]
            )

            print(f"   ✅ 检索到 {len(contexts)} 个相关片段")

            return AgentResponse(
                agent_name=self.name,
                category=self.category,
                content=combined_content,
                context_docs=contexts,
                confidence=0.8 if len(contexts) >= 3 else 0.5,
                metadata={
                    "retrieved_count": len(contexts),
                    "used_count": min(5, len(contexts)),
                },
            )

        except Exception as e:
            print(f"   ❌ 检索失败: {str(e)}")
            return AgentResponse(
                agent_name=self.name,
                category=self.category,
                content=f"检索出错: {str(e)}",
                context_docs=[],
                confidence=0.0,
                metadata={"error": str(e)},
            )
