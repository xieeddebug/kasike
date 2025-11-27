#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   context_compressor.py
@Time    :   2025/11/27
@Desc    :   上下文压缩器
            - 提取与问题最相关的句子/段落
            - 减少传递给LLM的上下文长度
            - 去除冗余和无关内容
"""

import re
from typing import List, Tuple, Optional
from collections import Counter


class ContextCompressor:
    """上下文压缩器"""

    def __init__(self, max_sentences_per_chunk: int = 10, min_relevance_score: float = 0.1):
        """
        初始化压缩器

        Args:
            max_sentences_per_chunk: 每个文档块最多保留的句子数
            min_relevance_score: 最低相关性分数阈值
        """
        self.max_sentences_per_chunk = max_sentences_per_chunk
        self.min_relevance_score = min_relevance_score
        
        # 句子分隔符
        self.sentence_splitters = re.compile(r'[。！？；\n]+|(?<=[.!?])\s+')
        
        # 停用词
        self.stopwords = {
            "的", "是", "在", "了", "和", "与", "或", "对", "中", "上", "下",
            "为", "有", "这", "那", "什么", "如何", "怎么", "哪", "哪些",
            "请", "根据", "按照", "关于", "通过", "进行", "使用", "实现",
            "a", "an", "the", "is", "are", "was", "were", "be", "been",
            "to", "of", "and", "in", "on", "at", "for", "with", "by",
        }

    def _tokenize(self, text: str) -> List[str]:
        """简单分词"""
        import jieba
        words = list(jieba.cut(text.lower()))
        return [w for w in words if len(w) > 1 and w not in self.stopwords]

    def _split_sentences(self, text: str) -> List[str]:
        """分割句子"""
        sentences = self.sentence_splitters.split(text)
        # 过滤太短的句子
        return [s.strip() for s in sentences if len(s.strip()) > 10]

    def _calculate_relevance(self, sentence: str, query_terms: set) -> float:
        """
        计算句子与查询的相关性分数
        
        基于词重叠度计算
        """
        sentence_terms = set(self._tokenize(sentence))
        if not sentence_terms:
            return 0.0
        
        overlap = len(query_terms & sentence_terms)
        # 归一化分数
        score = overlap / (len(query_terms) + 1)
        
        # 如果句子包含数字、标准编号等，给予额外分数
        if re.search(r'\d+\.?\d*', sentence):
            score += 0.1
        if re.search(r'(GB/T|IEEE|SUBSET|标准|规范)', sentence):
            score += 0.1
            
        return min(score, 1.0)

    def compress_chunk(self, chunk: str, query: str, max_length: int = 500) -> str:
        """
        压缩单个文档块

        Args:
            chunk: 文档块内容
            query: 查询问题
            max_length: 压缩后的最大字符长度

        Returns:
            压缩后的内容
        """
        # 如果块本身就很短，直接返回
        if len(chunk) <= max_length:
            return chunk

        # 提取查询关键词
        query_terms = set(self._tokenize(query))
        
        # 分割句子
        sentences = self._split_sentences(chunk)
        if not sentences:
            return chunk[:max_length]

        # 计算每个句子的相关性分数
        scored_sentences = []
        for i, sentence in enumerate(sentences):
            score = self._calculate_relevance(sentence, query_terms)
            # 位置权重：开头和结尾的句子更重要
            position_weight = 1.0
            if i < 2:  # 开头
                position_weight = 1.2
            elif i >= len(sentences) - 2:  # 结尾
                position_weight = 1.1
            
            final_score = score * position_weight
            if final_score >= self.min_relevance_score or i < 2:  # 始终保留开头
                scored_sentences.append((sentence, final_score, i))

        # 按分数排序，取top句子
        scored_sentences.sort(key=lambda x: x[1], reverse=True)
        
        # 选择句子直到达到长度限制
        selected = []
        current_length = 0
        for sentence, score, idx in scored_sentences[:self.max_sentences_per_chunk]:
            if current_length + len(sentence) > max_length and selected:
                break
            selected.append((sentence, idx))
            current_length += len(sentence) + 1

        # 按原始顺序排列
        selected.sort(key=lambda x: x[1])
        
        # 组合结果
        result = "。".join([s[0] for s in selected])
        
        # 如果结果为空，返回原文开头
        if not result:
            return chunk[:max_length]
            
        return result

    def compress_chunks(
        self, 
        chunks: List[str], 
        query: str, 
        target_total_length: int = 10000,
        preserve_top_k: int = 5
    ) -> List[str]:
        """
        压缩多个文档块

        Args:
            chunks: 文档块列表
            query: 查询问题
            target_total_length: 目标总长度
            preserve_top_k: 前k个块保持完整（通常是最相关的）

        Returns:
            压缩后的文档块列表
        """
        if not chunks:
            return chunks

        # 计算当前总长度
        total_length = sum(len(c) for c in chunks)
        
        # 如果已经在目标范围内，不需要压缩
        if total_length <= target_total_length:
            return chunks

        # 计算每个块的压缩目标长度
        avg_length_per_chunk = target_total_length // len(chunks)
        
        compressed = []
        for i, chunk in enumerate(chunks):
            if i < preserve_top_k:
                # 保持前k个块完整（或只轻微压缩）
                max_len = max(len(chunk), avg_length_per_chunk * 2)
            else:
                # 其他块更激进地压缩
                max_len = avg_length_per_chunk

            compressed_chunk = self.compress_chunk(chunk, query, max_length=max_len)
            compressed.append(compressed_chunk)

        # 打印压缩统计
        new_total = sum(len(c) for c in compressed)
        if new_total < total_length:
            ratio = (1 - new_total / total_length) * 100
            print(f"📦 上下文压缩: {total_length:,} -> {new_total:,} 字符 (减少 {ratio:.1f}%)")

        return compressed

    def extract_key_sentences(
        self, 
        text: str, 
        query: str, 
        top_k: int = 5
    ) -> List[Tuple[str, float]]:
        """
        提取文本中与查询最相关的关键句子

        Args:
            text: 文本内容
            query: 查询问题
            top_k: 返回的句子数量

        Returns:
            (句子, 分数) 的列表
        """
        query_terms = set(self._tokenize(query))
        sentences = self._split_sentences(text)
        
        scored = []
        for sentence in sentences:
            score = self._calculate_relevance(sentence, query_terms)
            if score > 0:
                scored.append((sentence, score))
        
        # 排序并返回top-k
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]


class LLMContextCompressor:
    """使用LLM进行上下文压缩（更精确但更慢）"""

    def __init__(self, llm_client):
        """
        初始化LLM压缩器

        Args:
            llm_client: LLM客户端
        """
        self.llm_client = llm_client
        
        self.compress_prompt = """请从以下文档片段中提取与问题最相关的信息。

问题：{query}

文档片段：
{chunk}

请只输出与问题直接相关的关键句子和数据，不要添加任何解释。如果没有相关信息，输出"无相关信息"。

相关内容："""

    def compress(self, chunk: str, query: str) -> str:
        """
        使用LLM压缩单个文档块
        """
        if len(chunk) < 200:
            return chunk
            
        try:
            prompt = self.compress_prompt.format(query=query, chunk=chunk[:2000])
            response = self.llm_client.chat(prompt, [], "")
            
            result = response.strip()
            if result and "无相关信息" not in result:
                return result
            return ""
            
        except Exception as e:
            print(f"⚠️ LLM压缩失败: {e}")
            return chunk


# 便捷函数
def compress_context(chunks: List[str], query: str, target_length: int = 10000) -> List[str]:
    """压缩上下文"""
    compressor = ContextCompressor()
    return compressor.compress_chunks(chunks, query, target_total_length=target_length)


def extract_relevant_sentences(text: str, query: str, top_k: int = 5) -> List[str]:
    """提取相关句子"""
    compressor = ContextCompressor()
    results = compressor.extract_key_sentences(text, query, top_k)
    return [s for s, _ in results]

