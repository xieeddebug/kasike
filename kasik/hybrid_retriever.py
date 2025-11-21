#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   hybrid_retriever.py
@Time    :   2025/11/21
@Desc    :   混合检索模块：向量检索 + BM25关键词检索
"""

import re
import jieba
import math
from typing import List, Dict, Tuple
from collections import Counter, defaultdict


class KeywordExtractor:
    """关键词提取器"""

    def __init__(self):
        # 停用词列表
        self.stopwords = set(
            [
                "的",
                "了",
                "在",
                "是",
                "我",
                "有",
                "和",
                "就",
                "不",
                "人",
                "都",
                "一",
                "一个",
                "上",
                "也",
                "很",
                "到",
                "说",
                "要",
                "去",
                "你",
                "会",
                "着",
                "没有",
                "看",
                "好",
                "自己",
                "这",
                "那",
                "什么",
                "哪些",
                "如何",
                "为什么",
                "吗",
                "呢",
                "、",
                "。",
                "，",
                "？",
                "！",
                "；",
                "：",
                "（",
                "）",
                "【",
                "】",
                '"',
                '"',
                """, """,
                "...",
                "......",
                "——",
                "—",
                "《",
                "》",
                "〈",
                "〉",
                "·",
                "…",
            ]
        )

        # 技术领域关键词（会被提升权重）
        self.technical_keywords = {
            # 系统相关
            "CBTC",
            "ERTMS",
            "ETCS",
            "ATO",
            "ATP",
            "ATS",
            "GSM-R",
            "LTE",
            "列控",
            "信号",
            "制动",
            "联锁",
            "闭塞",
            "RBC",
            "LEU",
            # 标准规范
            "IEEE",
            "IEC",
            "EN",
            "GB",
            "UIC",
            "Baseline",
            # 技术概念
            "互联互通",
            "全自动",
            "无人驾驶",
            "车地通信",
            "安全",
            "可靠性",
            "牵引",
            "制动",
            "接口",
            "协议",
            "测试",
            "验证",
            "仿真",
            # 时间/年份（会被保留）
            "2024",
            "2025",
            "2023",
            "2022",
        }

    def extract(self, text: str, top_k: int = 10) -> List[str]:
        """
        提取关键词

        Args:
            text: 输入文本
            top_k: 返回的关键词数量

        Returns:
            关键词列表
        """
        # 先提取技术术语（英文大写词、数字等）
        technical_terms = re.findall(r"[A-Z]{2,}(?:/[A-Z]+)*|\d+(?:\.\d+)?", text)

        # 中文分词
        words = jieba.cut(text)

        # 统计词频，并给技术关键词加权
        word_freq = Counter()
        for word in words:
            word = word.strip()
            if len(word) < 2:  # 过滤单字
                continue
            if word in self.stopwords:
                continue

            # 技术关键词权重x3
            weight = 3 if word in self.technical_keywords else 1
            word_freq[word] += weight

        # 添加技术术语（高权重）
        for term in technical_terms:
            if term and len(term) >= 2:
                word_freq[term] += 5

        # 返回top-k关键词
        keywords = [word for word, _ in word_freq.most_common(top_k)]
        return keywords


class BM25Retriever:
    """BM25检索器"""

    def __init__(self, documents: List[str], k1: float = 1.5, b: float = 0.75):
        """
        初始化BM25检索器

        Args:
            documents: 文档列表
            k1: BM25参数k1（控制词频饱和度）
            b: BM25参数b（控制文档长度归一化）
        """
        self.documents = documents
        self.k1 = k1
        self.b = b

        # 文档预处理
        self.doc_tokens = [list(jieba.cut(doc)) for doc in documents]
        self.doc_lengths = [len(tokens) for tokens in self.doc_tokens]
        self.avg_doc_length = (
            sum(self.doc_lengths) / len(self.doc_lengths) if self.doc_lengths else 0
        )

        # 构建倒排索引
        self.inverted_index = defaultdict(list)
        for doc_id, tokens in enumerate(self.doc_tokens):
            for token in set(tokens):
                self.inverted_index[token].append(doc_id)

        # 计算IDF
        self.idf = {}
        N = len(documents)
        for term, doc_ids in self.inverted_index.items():
            df = len(doc_ids)
            self.idf[term] = math.log((N - df + 0.5) / (df + 0.5) + 1)

    def score(self, query: str, doc_id: int) -> float:
        """
        计算BM25得分

        Args:
            query: 查询文本
            doc_id: 文档ID

        Returns:
            BM25得分
        """
        query_tokens = list(jieba.cut(query))
        doc_tokens = self.doc_tokens[doc_id]
        doc_length = self.doc_lengths[doc_id]

        score = 0.0
        token_freq = Counter(doc_tokens)

        for token in query_tokens:
            if token not in self.idf:
                continue

            tf = token_freq[token]
            idf = self.idf[token]

            # BM25公式
            numerator = tf * (self.k1 + 1)
            denominator = tf + self.k1 * (
                1 - self.b + self.b * doc_length / self.avg_doc_length
            )
            score += idf * numerator / denominator

        return score

    def retrieve(self, query: str, k: int = 10) -> List[Tuple[int, float]]:
        """
        检索文档

        Args:
            query: 查询文本
            k: 返回的文档数量

        Returns:
            (文档ID, 得分) 列表
        """
        # 找到包含查询词的候选文档
        query_tokens = list(jieba.cut(query))
        candidate_docs = set()
        for token in query_tokens:
            if token in self.inverted_index:
                candidate_docs.update(self.inverted_index[token])

        # 计算得分
        scores = [(doc_id, self.score(query, doc_id)) for doc_id in candidate_docs]

        # 排序并返回top-k
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores[:k]


class HybridRetriever:
    """混合检索器：融合向量检索和BM25检索"""

    def __init__(self, vector_db, embedding_model, alpha: float = 0.6):
        """
        初始化混合检索器

        Args:
            vector_db: 向量数据库
            embedding_model: embedding模型
            alpha: 向量检索权重（0-1之间，越大越倾向向量检索）
        """
        self.vector_db = vector_db
        self.embedding_model = embedding_model
        self.alpha = alpha  # 向量检索权重
        self.beta = 1 - alpha  # BM25权重

        # 初始化关键词提取器
        self.keyword_extractor = KeywordExtractor()

        # 初始化BM25检索器
        documents = (
            vector_db.document_chunk_list
            if hasattr(vector_db, "document_chunk_list")
            else vector_db.document
        )
        self.bm25_retriever = BM25Retriever(documents)

        print(f"✅ 混合检索器初始化完成")
        print(f"   - 向量检索权重: {self.alpha:.2f}")
        print(f"   - BM25检索权重: {self.beta:.2f}")
        print(f"   - 文档数量: {len(documents)}")

    def retrieve(
        self, query: str, k: int = 20, use_keyword_boost: bool = True
    ) -> List[str]:
        """
        混合检索

        Args:
            query: 查询文本
            k: 返回的文档数量
            use_keyword_boost: 是否使用关键词提升

        Returns:
            检索到的文档列表
        """
        # 1. 向量检索（获取2*k个候选，为融合留出空间）
        vector_k = min(k * 2, len(self.bm25_retriever.documents))
        vector_results = self.vector_db.query(
            query, EmbeddingModel=self.embedding_model, k=vector_k
        )

        # 2. 如果使用关键词提升，进行BM25检索
        if use_keyword_boost:
            # 提取关键词
            keywords = self.keyword_extractor.extract(query, top_k=5)
            print(f"🔑 提取的关键词: {', '.join(keywords)}")

            # BM25检索
            bm25_results = self.bm25_retriever.retrieve(query, k=vector_k)
            bm25_doc_ids = {doc_id for doc_id, _ in bm25_results}

            # 3. 融合结果：向量检索 + BM25检索
            # 创建文档到索引的映射
            doc_to_idx = {}
            documents = self.bm25_retriever.documents
            for i, doc in enumerate(documents):
                doc_to_idx[doc] = i

            # 计算混合得分
            hybrid_scores = {}

            # 向量检索得分（归一化到0-1）
            for rank, doc in enumerate(vector_results):
                idx = doc_to_idx.get(doc)
                if idx is not None:
                    # 使用倒数排名作为得分（排名越前，得分越高）
                    vector_score = 1.0 / (rank + 1)
                    hybrid_scores[idx] = self.alpha * vector_score

            # BM25得分（归一化到0-1）
            if bm25_results:
                max_bm25_score = max(score for _, score in bm25_results)
                if max_bm25_score > 0:
                    for doc_id, score in bm25_results:
                        normalized_score = score / max_bm25_score
                        if doc_id in hybrid_scores:
                            hybrid_scores[doc_id] += self.beta * normalized_score
                        else:
                            hybrid_scores[doc_id] = self.beta * normalized_score

            # 按混合得分排序
            sorted_docs = sorted(
                hybrid_scores.items(), key=lambda x: x[1], reverse=True
            )

            # 返回top-k文档
            result_docs = [documents[doc_id] for doc_id, _ in sorted_docs[:k]]

            # 统计信息
            vector_only = len(set(range(len(vector_results))) - bm25_doc_ids)
            bm25_only = len(bm25_doc_ids - set(range(len(vector_results))))
            both = len(bm25_doc_ids & set(range(len(vector_results))))

            print(f"📊 检索统计:")
            print(f"   - 仅向量检索: {vector_only} 个")
            print(f"   - 仅BM25检索: {bm25_only} 个")
            print(f"   - 两者都有: {both} 个")
            print(f"   - 最终返回: {len(result_docs)} 个")

            return result_docs
        else:
            # 仅使用向量检索
            return vector_results[:k]
