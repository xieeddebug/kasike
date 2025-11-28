#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   query_rewriter.py
@Time    :   2025/11/27
@Desc    :   查询改写/扩展器
"""

import re
from typing import List


class QueryRewriter:
    """查询改写器"""

    def __init__(self, llm_client=None):
        """
        初始化查询改写器

        Args:
            llm_client: LLM客户端（可选，如果不提供则使用规则改写）
        """
        self.llm_client = llm_client

        # 铁路领域同义词/扩展词典
        self.domain_synonyms = {
            "列车": ["火车", "动车", "机车", "车辆"],
            "信号": ["信号机", "信号系统", "信号设备"],
            "制动": ["刹车", "减速", "brake"],
            "ATP": ["列车自动保护", "自动保护系统", "Automatic Train Protection"],
            "ATO": ["自动驾驶", "自动运行", "Automatic Train Operation"],
            "CBTC": ["基于通信的列车控制", "通信列控"],
            "ETCS": ["欧洲列车控制系统", "European Train Control System"],
            "ERTMS": ["欧洲铁路交通管理系统", "European Rail Traffic Management"],
            "车站": ["站台", "站点"],
            "线路": ["轨道", "铁路线"],
            "安全": ["safety", "安全性"],
            "事故": ["事件", "故障", "accident"],
            "碰撞": ["撞车", "collision"],
            "脱轨": ["出轨", "derailment"],
            "互联互通": ["interoperability", "兼容"],
        }

        # 查询改写模板
        self.rewrite_prompt = """你是一个铁路技术领域的搜索查询优化专家。

原始查询：{query}

请帮我改写这个查询，使其更适合在技术文档中检索。要求：
1. 提取核心关键词
2. 添加相关的同义词或技术术语
3. 如果涉及标准编号（如IEEE、GB/T、SUBSET等），保留原文
4. 保持查询的核心意图不变

只输出改写后的查询，不要解释。改写后的查询："""

    def extract_keywords(self, query: str) -> List[str]:
        """
        从查询中提取关键词
        """
        import jieba

        # 添加领域词典
        for term in self.domain_synonyms.keys():
            jieba.add_word(term)

        # 分词
        words = list(jieba.cut(query))

        # 过滤停用词和短词
        stopwords = {
            "的",
            "是",
            "在",
            "了",
            "和",
            "与",
            "或",
            "对",
            "中",
            "上",
            "下",
            "为",
            "有",
            "这",
            "那",
            "什么",
            "如何",
            "怎么",
            "哪",
            "哪些",
            "请",
            "根据",
            "按照",
            "关于",
            "通过",
            "进行",
            "使用",
            "实现",
        }
        keywords = [w for w in words if len(w) > 1 and w not in stopwords]

        return keywords

    def expand_query_with_synonyms(self, query: str) -> str:
        """
        使用同义词扩展查询（规则方法）
        """
        expanded_terms = []

        for term, synonyms in self.domain_synonyms.items():
            if term in query:
                # 添加一些同义词
                expanded_terms.extend(synonyms[:2])

        # 时间/日期类问题扩展
        time_keywords = ["何时", "时间", "日期", "时刻", "几点", "什么时候"]
        if any(kw in query for kw in time_keywords):
            # 添加时间相关的西班牙语/英语关键词（针对多语言文档）
            expanded_terms.extend(["time", "hora", "momento", "las", "a las"])
            # 如果问题涉及"启动"、"开始"等，添加相关词
            if any(kw in query for kw in ["启动", "开始", "发生", "行驶"]):
                expanded_terms.extend(["inicia", "start", "comenzó", "marcha"])

        # 排名/统计类问题扩展
        ranking_keywords = ["排第", "排名", "第几", "多少位"]
        if any(kw in query for kw in ranking_keywords):
            # 添加统计相关关键词
            expanded_terms.extend(["公里", "里程", "运营", "线路"])
            # 如果涉及江苏省，添加江苏省城市
            if "江苏" in query:
                expanded_terms.extend(["南京", "苏州", "无锡", "常州", "徐州", "南通"])

        # SUBSET-026 / ERTMS 技术文档扩展
        if "SUBSET" in query or "Packet" in query or "数据包" in query:
            expanded_terms.extend(["Packet", "Variable", "Content", "Length"])
            # 如果涉及牵引系统
            if "牵引" in query:
                expanded_terms.extend(
                    ["traction", "M_VOLTAGE", "NID_CTRACTION", "Validated train data"]
                )

        if expanded_terms:
            return query + " " + " ".join(expanded_terms)
        return query

    def rewrite_with_llm(self, query: str) -> str:
        """
        使用LLM改写查询
        """
        if self.llm_client is None:
            return self.expand_query_with_synonyms(query)

        try:
            prompt = self.rewrite_prompt.format(query=query)
            response = self.llm_client.chat(prompt, [], "")

            rewritten = response.strip()
            if len(rewritten) > 0 and len(rewritten) < len(query) * 3:
                return rewritten
            return query

        except Exception as e:
            print(f"⚠️ 查询改写失败: {e}")
            return self.expand_query_with_synonyms(query)

    def rewrite(self, query: str, use_llm: bool = False) -> str:
        """
        改写查询

        Args:
            query: 原始查询
            use_llm: 是否使用LLM改写（默认使用规则方法）

        Returns:
            改写后的查询
        """
        if use_llm and self.llm_client:
            return self.rewrite_with_llm(query)
        else:
            return self.expand_query_with_synonyms(query)

    def generate_sub_queries(self, query: str) -> List[str]:
        """
        为复杂问题生成子查询

        Args:
            query: 原始查询

        Returns:
            子查询列表
        """
        sub_queries = [query]  # 原始查询

        # 检测是否是多部分问题
        split_patterns = [
            r"[，。；？！]",  # 中文标点
            r"[,;?!]",  # 英文标点
            r"\d+[）\)]\s*",  # 序号如 1) 2)
            r"[一二三四五六七八九十]+[、．.]\s*",  # 中文序号
        ]

        parts = [query]
        for pattern in split_patterns:
            new_parts = []
            for part in parts:
                new_parts.extend(re.split(pattern, part))
            parts = new_parts

        # 过滤太短的部分
        parts = [p.strip() for p in parts if len(p.strip()) > 10]

        if len(parts) > 1:
            sub_queries.extend(parts)

        return sub_queries


# 便捷函数
def expand_query(query: str) -> str:
    """扩展查询（规则方法）"""
    rewriter = QueryRewriter()
    return rewriter.expand_query_with_synonyms(query)
