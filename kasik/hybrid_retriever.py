#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   hybrid_retriever_v2.py
@Time    :   2025/11/26
@Desc    :   混合检索模块V2：向量检索 + BM25关键词检索（优化版）
            - 扩充技术术语词典
            - 动态权重调整
            - Rerank重排序机制
"""

import re
import jieba
import math
from typing import List, Dict, Tuple, Optional
from collections import Counter, defaultdict

# --- Reranker 依赖 ---
try:
    from sentence_transformers import CrossEncoder

    RERANKER_AVAILABLE = True
except ImportError:
    RERANKER_AVAILABLE = False
    CrossEncoder = None


class Reranker:
    """重排序器：使用交叉编码器对检索结果进行精细重排序"""

    # 支持的模型列表
    SUPPORTED_MODELS = {
        "bge-reranker-large": "BAAI/bge-reranker-large",  # 中文优化
        "bge-reranker-v2-m3": "BAAI/bge-reranker-v2-m3",  # 多语言
        "ms-marco": "cross-encoder/ms-marco-MiniLM-L-6-v2",  # 英文
    }

    def __init__(self, model_name: str = "bge-reranker-large", device: str = None):
        """
        初始化重排序器

        Args:
            model_name: 模型名称（支持简写或完整HuggingFace路径）
            device: 运行设备（cuda/cpu/mps，默认自动检测）
        """
        if not RERANKER_AVAILABLE:
            raise ImportError(
                "需要安装 sentence-transformers: pip install sentence-transformers"
            )

        # 解析模型名称
        if model_name in self.SUPPORTED_MODELS:
            model_path = self.SUPPORTED_MODELS[model_name]
        else:
            model_path = model_name

        # 自动检测设备
        if device is None:
            import torch

            if torch.cuda.is_available():
                device = "cuda"
            elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
                device = "mps"
            else:
                device = "cpu"

        print(f"🔧 初始化Reranker: {model_path} (设备: {device})")
        # 使用本地缓存（环境变量已在main_runner.py中设置）
        self.model = CrossEncoder(model_path, device=device)
        self.model_name = model_name
        print(f"✅ Reranker加载完成")

    def rerank(
        self,
        query: str,
        documents: List[str],
        top_k: int = None,
        return_scores: bool = False,
        score_threshold: float = None,
    ) -> List[str]:
        """
        对文档进行重排序

        Args:
            query: 查询文本
            documents: 待排序的文档列表
            top_k: 返回的文档数量（默认返回全部）
            return_scores: 是否返回分数
            score_threshold: 分数阈值，低于此值的文档将被过滤

        Returns:
            重排序后的文档列表（或文档和分数的元组列表）
        """
        if not documents:
            return [] if not return_scores else []

        # 构建 query-document 对
        pairs = [(query, doc) for doc in documents]

        # 计算相关性分数
        scores = self.model.predict(pairs, show_progress_bar=False)

        # 按分数排序
        doc_scores = list(zip(documents, scores))
        doc_scores.sort(key=lambda x: x[1], reverse=True)

        # 分数阈值过滤
        if score_threshold is not None:
            original_count = len(doc_scores)
            doc_scores = [
                (doc, score) for doc, score in doc_scores if score >= score_threshold
            ]
            filtered_count = original_count - len(doc_scores)
            if filtered_count > 0:
                print(
                    f"   - 阈值过滤: {filtered_count} 个文档 (分数 < {score_threshold})"
                )

        # 取 top-k
        if top_k is not None:
            doc_scores = doc_scores[:top_k]

        if return_scores:
            return doc_scores
        else:
            return [doc for doc, _ in doc_scores]


class KeywordExtractor:
    """关键词提取器 - 支持跨语言扩展"""

    def __init__(self):
        # 【新增】中英文术语翻译字典 - 用于跨语言检索
        self.cn_en_translation = {
            # 机构名称
            "国际能源署": "International Energy Agency IEA",
            "能源署": "Energy Agency IEA",
            "欧洲铁路局": "European Union Agency for Railways ERA",
            "欧盟铁路局": "European Union Agency for Railways ERA",
            "国际铁路联盟": "International Union of Railways UIC",
            "铁路联盟": "Union of Railways UIC",
            # 协议/政策
            "巴黎协定": "Paris Agreement",
            "巴黎协议": "Paris Agreement",
            # 核心概念
            "市场份额": "market share",
            "模态转移": "modal shift",
            "碳排放": "carbon emissions",
            "可持续": "sustainable sustainability",
            "脱碳": "decarbonisation decarbonization",
            "气候": "climate",
            "增长": "grow growth increase",
            "目标": "target objective goal",
            "十年": "decade",
            # 铁路术语
            "铁路": "railway rail railroad",
            "高铁": "high-speed rail HSR",
            "城轨": "urban rail transit metro",
            "地铁": "metro subway",
            "轻轨": "light rail",
            "货运": "freight cargo",
            "客运": "passenger",
            "运营": "operation operations",
            "基础设施": "infrastructure",
            "互操作性": "interoperability",
            "信号系统": "signalling system signal",
            "列控系统": "train control system",
            "自动驾驶": "autonomous automated driving",
            "全自动运行": "full automatic operation FAO",
            # 技术标准
            "知识图谱": "knowledge graph",
            "注册系统": "registers registration system",
            "迁移": "migration migrate",
            "数字化": "digitalisation digitalization digital",
            # 组织/文件
            "工作计划": "Work Programme program",
            "规划文件": "programming document plan",
            "单一规划": "Single Programming Document SPD",
            "年度报告": "annual report",
            # 时间相关
            "年底": "end of year",
            "百分比": "percent percentage",
            # 地区/省份（用于排名统计类问题）
            "江苏省": "南京 苏州 无锡 常州 徐州 南通",
            "广东省": "广州 深圳 佛山 东莞",
            "浙江省": "杭州 宁波 温州 绍兴",
            # SUBSET-026 / ERTMS 技术术语
            "牵引系统": "traction system M_VOLTAGE NID_CTRACTION",
            "牵引": "traction M_VOLTAGE",
            "数据包": "Packet packet",
            "变量": "Variable variable",
            "列车数据": "train data Validated",
        }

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

        # 技术领域关键词（会被提升权重）- V2扩充版
        self.technical_keywords = {
            # 信号系统
            "CBTC",
            "ERTMS",
            "ETCS",
            "ATO",
            "ATP",
            "ATS",
            "CTCS",
            "GSM-R",
            "LTE",
            "LTE-M",
            "5G",
            "车地通信",
            "列控",
            "信号",
            "联锁",
            "闭塞",
            "区间",
            "进路",
            "RBC",
            "LEU",
            "BTM",
            "应答器",
            "轨道电路",
            "移动闭塞",
            "准移动闭塞",
            "固定闭塞",
            # 车辆与制动
            "制动",
            "牵引",
            "转向架",
            "受电弓",
            "车钩",
            "空气制动",
            "电制动",
            "再生制动",
            "紧急制动",
            "EB",
            "SB",
            "FSB",
            # 安全相关
            "安全",
            "SIL",
            "RAMS",
            "MTBF",
            "MTTR",
            "故障",
            "冗余",
            "热备",
            "冷备",
            "降级",
            "风险",
            "危害",
            "事故",
            "脱轨",
            "追尾",
            "碰撞",
            # 标准规范
            "IEEE",
            "IEC",
            "EN",
            "GB",
            "UIC",
            "ERA",
            "Baseline",
            "TSI",
            "CENELEC",
            "1474",
            "62278",
            "62279",
            "62280",
            "62425",
            # 运营相关
            "互联互通",
            "全自动",
            "无人驾驶",
            "GOA",
            "正线",
            "车辆段",
            "停车场",
            "折返",
            "调度",
            "OCC",
            "ISCS",
            # 技术概念
            "接口",
            "协议",
            "测试",
            "验证",
            "仿真",
            "联调",
            "可靠性",
            "可用性",
            "可维护性",
            # SUBSET-026 相关变量名
            "Packet",
            "packet",
            "M_VOLTAGE",
            "NID_CTRACTION",
            "Validated",
            "train",
            "data",
            "N_ITER",
            "NC_TRAIN",
            "traction",
            # 具体线路/事故
            "郑州",
            "昌平线",
            "甬温线",
            "7.20",
            "7.23",
            "12.14",
            # 时间/年份
            "2024",
            "2025",
            "2023",
            "2022",
            "2021",
            "2020",
            "2011",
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

    def expand_with_translation(self, query: str) -> str:
        """
        【新增】将查询中的中文术语扩展为英文翻译

        Args:
            query: 原始查询文本

        Returns:
            扩展后的查询文本（原文 + 英文翻译）
        """
        translations = []

        # 遍历翻译字典，查找匹配的术语
        for cn_term, en_terms in self.cn_en_translation.items():
            if cn_term in query:
                translations.append(en_terms)

        if translations:
            # 将英文翻译添加到查询后面
            expanded_query = query + " " + " ".join(translations)
            return expanded_query

        return query

    def get_translations(self, text: str) -> List[str]:
        """
        【新增】获取文本中匹配的术语翻译列表

        Args:
            text: 输入文本

        Returns:
            匹配到的英文翻译列表
        """
        translations = []
        for cn_term, en_terms in self.cn_en_translation.items():
            if cn_term in text:
                translations.extend(en_terms.split())
        return list(set(translations))  # 去重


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


class HybridRetrieverV2:
    """混合检索器V2：融合向量检索和BM25检索（优化版）

    优化内容：
    1. 扩充技术术语词典（铁路领域专业词汇）
    2. 动态权重调整（根据问题类型自动调整向量/BM25权重）
    3. Rerank重排序机制（可选）
    """

    def __init__(
        self,
        vector_db,
        embedding_model,
        alpha: float = 0.6,
        enable_rerank: bool = False,
        rerank_model: str = "bge-reranker-large",
        rerank_score_threshold: float = None,
        enable_chunk_merge: bool = True,
        enable_query_expand: bool = True,
    ):
        """
        初始化混合检索器

        Args:
            vector_db: 向量数据库
            embedding_model: embedding模型
            alpha: 默认向量检索权重（0-1之间，越大越倾向向量检索）
            enable_rerank: 是否启用Rerank重排序
            rerank_model: Rerank模型名称
            rerank_score_threshold: Rerank分数阈值，低于此值的文档将被过滤
            enable_chunk_merge: 是否启用相邻块合并
            enable_query_expand: 是否启用查询扩展
        """
        self.vector_db = vector_db
        self.embedding_model = embedding_model
        self.default_alpha = alpha  # 默认向量检索权重
        self.rerank_score_threshold = rerank_score_threshold

        # 初始化关键词提取器
        self.keyword_extractor = KeywordExtractor()

        # 初始化BM25检索器
        documents = (
            vector_db.document_chunk_list
            if hasattr(vector_db, "document_chunk_list")
            else vector_db.document
        )
        self.bm25_retriever = BM25Retriever(documents)

        # 初始化检索增强器
        self.enable_chunk_merge = enable_chunk_merge
        self.enable_query_expand = enable_query_expand
        try:
            from chunk_merger import ChunkMerger
            from query_rewriter import QueryRewriter

            self.chunk_merger = ChunkMerger() if enable_chunk_merge else None
            self.query_rewriter = QueryRewriter() if enable_query_expand else None
        except ImportError:
            self.chunk_merger = None
            self.query_rewriter = None

        # 初始化Reranker（可选）
        self.reranker = None
        self.enable_rerank = enable_rerank
        if enable_rerank:
            if RERANKER_AVAILABLE:
                try:
                    self.reranker = Reranker(model_name=rerank_model)
                except Exception as e:
                    print(f"⚠️  Reranker初始化失败: {str(e)}")
                    self.enable_rerank = False
            else:
                print("⚠️  Reranker不可用，需要安装: pip install sentence-transformers")
                self.enable_rerank = False

        print(f"✅ 混合检索器V2初始化完成")
        print(f"   - 默认向量检索权重: {self.default_alpha:.2f}")
        print(f"   - 默认BM25检索权重: {1 - self.default_alpha:.2f}")
        print(f"   - 文档数量: {len(documents)}")
        print(f"   - 动态权重调整: ✓")
        print(f"   - Rerank重排序: {'✓' if self.enable_rerank else '✗'}")
        print(f"   - 相邻块合并: {'✓' if self.chunk_merger else '✗'}")
        print(f"   - 查询扩展: {'✓' if self.query_rewriter else '✗'}")

    def _get_dynamic_alpha(self, query: str) -> float:
        """
        根据问题类型动态调整向量/BM25权重

        Args:
            query: 查询文本

        Returns:
            动态调整后的alpha值
        """
        # 【新增】公司名称 + 数值类查询 → 极高BM25权重
        # 这类查询需要精确匹配公司名称
        company_suffixes = ["股份有限公司", "有限公司", "公司", "集团"]
        numeric_keywords = ["金额", "数量", "里程", "占比", "百分比", "多少"]

        has_company = any(suffix in query for suffix in company_suffixes)
        has_numeric = any(kw in query for kw in numeric_keywords)
        has_year = bool(re.search(r"\d{4}年", query))

        # 年份 + 公司名 + 数值查询：最高BM25权重
        if has_year and has_company and has_numeric:
            print(f"   📊 检测到精确数值查询（年份+公司+数值），使用高BM25权重")
            return 0.25  # 75% BM25权重，精确匹配最重要

        # 年份 + 公司名：较高BM25权重
        if has_year and has_company:
            print(f"   📊 检测到公司数据查询（年份+公司），使用较高BM25权重")
            return 0.35  # 65% BM25权重

        # 包含具体数字、标准号、年份 → 提高BM25权重
        specific_patterns = [
            r"\d{4}年",  # 年份
            r"IEEE\s*\d+",  # IEEE标准号
            r"GB/?T?\s*\d+",  # 国标
            r"IEC\s*\d+",  # IEC标准
            r"\d+\.\d+",  # 版本号或小数
            r"第\d+[条款章节]",  # 具体条款
            r"SIL\s*\d",  # 安全等级
            r"GOA\s*\d",  # 自动化等级
        ]

        for pattern in specific_patterns:
            if re.search(pattern, query):
                return 0.4  # 更多BM25（精确匹配更重要）

        # 概念性问题 → 提高向量权重
        conceptual_keywords = [
            "什么是",
            "如何",
            "为什么",
            "原理",
            "机制",
            "作用",
            "区别",
            "比较",
        ]
        for kw in conceptual_keywords:
            if kw in query:
                return 0.7  # 更多向量（语义理解更重要）

        # 事故分析类问题 → 平衡权重
        if any(kw in query for kw in ["事故", "原因", "教训", "分析"]):
            return 0.5

        # 【新增】时间/日期类问题 → 提高BM25权重（精确匹配时间表达更重要）
        time_keywords = ["何时", "时间", "日期", "时刻", "几点", "什么时候"]
        if any(kw in query for kw in time_keywords):
            print(f"   📅 检测到时间类查询，使用高BM25权重")
            return 0.35  # 65% BM25权重

        # 【新增】排名/统计类问题 → 提高BM25权重
        ranking_keywords = ["排第", "排名", "第几", "多少位", "哪些城市", "几个城市"]
        if any(kw in query for kw in ranking_keywords):
            print(f"   📊 检测到排名统计类查询，使用高BM25权重")
            return 0.35  # 65% BM25权重

        return self.default_alpha  # 默认权重

    def retrieve(
        self,
        query: str,
        k: int = 20,
        use_keyword_boost: bool = True,
        use_rerank: bool = None,
        rerank_top_k: int = None,
        use_query_expand: bool = None,
        use_chunk_merge: bool = None,
    ) -> List[str]:
        """
        混合检索

        Args:
            query: 查询文本
            k: 返回的文档数量
            use_keyword_boost: 是否使用关键词提升
            use_rerank: 是否使用Rerank（None表示使用默认设置）
            rerank_top_k: Rerank时考虑的候选数量（默认为k*2）
            use_query_expand: 是否使用查询扩展（None表示使用默认设置）
            use_chunk_merge: 是否使用块合并（None表示使用默认设置）

        Returns:
            检索到的文档列表
        """
        # 查询扩展
        should_expand = (
            use_query_expand
            if use_query_expand is not None
            else (self.query_rewriter is not None)
        )
        if should_expand and self.query_rewriter:
            expanded_query = self.query_rewriter.expand_query_with_synonyms(query)
            if expanded_query != query:
                print(f"🔄 查询扩展: {query[:50]}... -> {expanded_query[:80]}...")
                # 使用扩展后的查询进行BM25检索，原始查询用于向量检索
                bm25_query = expanded_query
            else:
                bm25_query = query
        else:
            bm25_query = query

        # 确定是否使用Rerank
        should_rerank = use_rerank if use_rerank is not None else self.enable_rerank

        # 确定是否使用块合并
        should_merge = (
            use_chunk_merge
            if use_chunk_merge is not None
            else (self.chunk_merger is not None)
        )

        # 如果启用Rerank，需要多召回一些候选
        if should_rerank and self.reranker:
            retrieve_k = rerank_top_k if rerank_top_k else k * 2
        else:
            retrieve_k = k

        # 动态调整权重
        alpha = self._get_dynamic_alpha(query)
        beta = 1 - alpha

        # 1. 向量检索（获取更多候选）
        vector_k = min(retrieve_k * 2, len(self.bm25_retriever.documents))
        vector_results = self.vector_db.query(
            query, EmbeddingModel=self.embedding_model, k=vector_k
        )

        # 2. 如果使用关键词提升，进行BM25检索
        if use_keyword_boost:
            # 提取关键词（使用原始查询）
            keywords = self.keyword_extractor.extract(query, top_k=5)
            print(f"🔑 提取的关键词: {', '.join(keywords)}")

            # 【新增】跨语言扩展：将中文术语翻译为英文
            translations = self.keyword_extractor.get_translations(query)
            if translations:
                print(
                    f"🌐 跨语言扩展: {', '.join(translations[:8])}{'...' if len(translations) > 8 else ''}"
                )
                # 将英文翻译添加到BM25查询中
                bm25_query = bm25_query + " " + " ".join(translations)

            # BM25检索（使用扩展后的查询）
            bm25_results = self.bm25_retriever.retrieve(bm25_query, k=vector_k)
            bm25_doc_ids = {doc_id for doc_id, _ in bm25_results}

            # 3. 融合结果：向量检索 + BM25检索
            doc_to_idx = {}
            documents = self.bm25_retriever.documents
            for i, doc in enumerate(documents):
                doc_to_idx[doc] = i

            # 计算混合得分
            hybrid_scores = {}

            # 向量检索得分
            for rank, doc in enumerate(vector_results):
                idx = doc_to_idx.get(doc)
                if idx is not None:
                    vector_score = 1.0 / (rank + 1)
                    hybrid_scores[idx] = alpha * vector_score

            # BM25得分
            if bm25_results:
                max_bm25_score = max(score for _, score in bm25_results)
                if max_bm25_score > 0:
                    for doc_id, score in bm25_results:
                        normalized_score = score / max_bm25_score
                        if doc_id in hybrid_scores:
                            hybrid_scores[doc_id] += beta * normalized_score
                        else:
                            hybrid_scores[doc_id] = beta * normalized_score

            # 按混合得分排序
            sorted_docs = sorted(
                hybrid_scores.items(), key=lambda x: x[1], reverse=True
            )

            # 取出候选文档
            candidate_docs = [
                documents[doc_id] for doc_id, _ in sorted_docs[:retrieve_k]
            ]

            # 统计信息
            vector_only = len(set(range(len(vector_results))) - bm25_doc_ids)
            bm25_only = len(bm25_doc_ids - set(range(len(vector_results))))
            both = len(bm25_doc_ids & set(range(len(vector_results))))

            print(f"📊 检索统计 (V2):")
            print(f"   - 动态权重: 向量={alpha:.2f}, BM25={beta:.2f}")
            print(f"   - 仅向量检索: {vector_only} 个")
            print(f"   - 仅BM25检索: {bm25_only} 个")
            print(f"   - 两者都有: {both} 个")
            print(f"   - 初步候选: {len(candidate_docs)} 个")

        else:
            # 仅使用向量检索
            candidate_docs = vector_results[:retrieve_k]
            print(f"📊 向量检索: {len(candidate_docs)} 个候选")

        # 4. Rerank重排序（如果启用）
        if should_rerank and self.reranker and len(candidate_docs) > 0:
            print(f"🔄 正在进行Rerank重排序...")
            reranked_docs = self.reranker.rerank(
                query=query,
                documents=candidate_docs,
                top_k=k,
                return_scores=False,
                score_threshold=self.rerank_score_threshold,
            )
            print(f"   - Rerank完成: {len(candidate_docs)} -> {len(reranked_docs)} 个")
            result_docs = reranked_docs
        else:
            # 不使用Rerank，直接返回top-k
            result_docs = candidate_docs[:k]
            print(f"   - 最终返回: {len(result_docs)} 个")

        # 5. 相邻块合并（如果启用）
        if should_merge and self.chunk_merger and len(result_docs) > 1:
            result_docs = self.chunk_merger.merge_adjacent_chunks(result_docs)

        return result_docs

    def set_rerank(self, enable: bool, model_name: str = None):
        """
        动态启用/禁用Rerank

        Args:
            enable: 是否启用
            model_name: 模型名称（可选，仅在首次启用时需要）
        """
        if enable and self.reranker is None:
            if not RERANKER_AVAILABLE:
                print("⚠️  Reranker不可用，需要安装: pip install sentence-transformers")
                return False
            try:
                model = model_name or "bge-reranker-large"
                self.reranker = Reranker(model_name=model)
                self.enable_rerank = True
                return True
            except Exception as e:
                print(f"⚠️  Reranker初始化失败: {str(e)}")
                return False

        self.enable_rerank = enable
        print(f"🔄 Rerank已{'启用' if enable else '禁用'}")
        return True


# 别名，方便替换
HybridRetriever = HybridRetrieverV2
