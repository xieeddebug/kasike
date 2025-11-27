#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   retrieval_enhancer.py
@Time    :   2025/11/27
@Desc    :   检索增强模块 - 整合入口
"""

from typing import List

# 导入子模块
from chunk_merger import ChunkMerger, merge_chunks
from query_rewriter import QueryRewriter, expand_query


class RetrievalEnhancer:
    """检索增强器：整合所有增强功能"""

    def __init__(
        self, llm_client=None, enable_merge: bool = True, enable_rewrite: bool = True
    ):
        """
        初始化检索增强器

        Args:
            llm_client: LLM客户端（用于查询改写）
            enable_merge: 是否启用块合并
            enable_rewrite: 是否启用查询改写
        """
        self.chunk_merger = ChunkMerger()
        self.query_rewriter = QueryRewriter(llm_client)
        self.enable_merge = enable_merge
        self.enable_rewrite = enable_rewrite

    def enhance_query(self, query: str, use_llm: bool = False) -> str:
        """增强查询"""
        if not self.enable_rewrite:
            return query
        return self.query_rewriter.rewrite(query, use_llm=use_llm)

    def enhance_results(self, chunks: List[str]) -> List[str]:
        """增强检索结果（合并相邻块）"""
        if not self.enable_merge:
            return chunks
        return self.chunk_merger.merge_adjacent_chunks(chunks)

    def get_sub_queries(self, query: str) -> List[str]:
        """获取子查询"""
        return self.query_rewriter.generate_sub_queries(query)


# 导出所有类和函数
__all__ = [
    "ChunkMerger",
    "QueryRewriter",
    "RetrievalEnhancer",
    "merge_chunks",
    "expand_query",
]
