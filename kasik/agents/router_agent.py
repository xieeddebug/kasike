#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
路由Agent - 负责判断问题应该路由到哪些文档检索Agent
"""

import os
import sys
import json
import re
from typing import List

# 添加utils目录到路径
base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
utils_dir = os.path.join(base_dir, "utils")
if utils_dir not in sys.path:
    sys.path.insert(0, utils_dir)

from LLM import OpenAIChat
from kasik.config import config
from .models import DocumentCategory


class RouterAgent:
    """分发Agent - 负责判断问题应该路由到哪些文档检索Agent"""

    def __init__(self):
        self.llm_client = OpenAIChat(model=config.MODEL_NAME)

        # 定义各类别的关键词和适用场景
        self.category_patterns = {
            DocumentCategory.ACCIDENT_REPORTS: {
                "keywords": [
                    "事故",
                    "调查",
                    "原因",
                    "碰撞",
                    "追尾",
                    "脱轨",
                    "伤亡",
                    "应急",
                ],
                "description": "铁路和地铁事故调查报告，包含事故原因分析、处置措施",
            },
            DocumentCategory.TECHNICAL_REPORTS: {
                "keywords": [
                    "CBTC技术",
                    "控制系统",
                    "信号系统",
                    "列车控制",
                    "通信",
                    "ATO",
                    "ATP",
                    "联锁",
                ],
                "description": "CBTC系统技术报告、IRSE专业文章、R2DATO项目文档",
            },
            DocumentCategory.SAFETY_STANDARDS: {
                "keywords": [
                    "功能安全",
                    "SIL",
                    "安全完整性",
                    "风险评估",
                    "危害分析",
                    "预期功能安全",
                ],
                "description": "功能安全相关标准（GB/T 20438、GB/T 34590、GB/T 43267）",
            },
            DocumentCategory.CBTC_STANDARDS: {
                "keywords": ["IEEE 1474", "CBTC标准", "性能要求", "功能要求"],
                "description": "CBTC系统标准规范（IEEE 1474系列、城轨CBTC规范）",
            },
            DocumentCategory.AUTOMATION_STANDARDS: {
                "keywords": ["全自动", "无人驾驶", "FAO", "自动运行", "GoA4"],
                "description": "全自动运行系统标准和技术规范",
            },
            DocumentCategory.INTEROP_STANDARDS: {
                "keywords": [
                    "互联互通",
                    "接口",
                    "协议",
                    "车地通信",
                    "应答器",
                    "ZC",
                    "CI",
                    "ATS",
                ],
                "description": "CBTC互联互通系统规范、接口规范、测试规范",
            },
            DocumentCategory.ERTMS_STANDARDS: {
                "keywords": [
                    "ERTMS",
                    "ETCS",
                    "SUBSET-026",
                    "Baseline",
                    "欧洲",
                    "列车牵引",
                ],
                "description": "欧洲铁路交通管理系统（ERTMS/ETCS）标准",
            },
            DocumentCategory.INDUSTRY_REPORTS: {
                "keywords": [
                    "年度",
                    "统计",
                    "市场",
                    "中标",
                    "运营里程",
                    "装备",
                    "规划",
                ],
                "description": "行业统计报告、市场分析、发展规划",
            },
        }

    def route_question(
        self, question: str, max_categories: int = 3
    ) -> List[DocumentCategory]:
        """
        路由问题到合适的文档类别

        Args:
            question: 用户问题
            max_categories: 最多选择的类别数量

        Returns:
            应该查询的文档类别列表
        """
        print(f"\n{'='*80}")
        print(f"🎯 分发Agent正在分析问题...")
        print(f"{'='*80}")

        # 构建路由prompt
        categories_desc = "\n".join(
            [
                f"{i+1}. {cat.value}：{info['description']}"
                for i, (cat, info) in enumerate(self.category_patterns.items())
            ]
        )

        router_prompt = f"""你是一个智能问题路由Agent。请分析用户的问题，判断需要查询哪些文档库。

可用的文档库：
{categories_desc}

用户问题：{question}

请分析这个问题最可能在哪些文档库中找到答案。
返回格式：JSON数组，包含1-{max_categories}个文档库名称（使用中文名称，如"CBTC规范"）

示例：["CBTC规范", "技术报告"]

只返回JSON数组，不要其他说明："""

        try:
            response = self.llm_client.chat(router_prompt, [], "")

            # 解析响应
            json_match = re.search(r"\[.*?\]", response, re.DOTALL)
            if json_match:
                selected_names = json.loads(json_match.group())

                # 转换为枚举
                selected_categories = []
                for name in selected_names:
                    for cat in DocumentCategory:
                        if cat.value == name or name in cat.value:
                            selected_categories.append(cat)
                            break

                if not selected_categories:
                    # 默认选择前3个
                    selected_categories = [
                        DocumentCategory.TECHNICAL_REPORTS,
                        DocumentCategory.CBTC_STANDARDS,
                        DocumentCategory.INTEROP_STANDARDS,
                    ]

                print(f"📍 选择的文档库: {[cat.value for cat in selected_categories]}")
                return selected_categories[:max_categories]

        except Exception as e:
            print(f"⚠️  路由分析出错: {str(e)}")
            # 降级方案：基于关键词匹配
            return self._keyword_based_routing(question, max_categories)

    def _keyword_based_routing(
        self, question: str, max_categories: int
    ) -> List[DocumentCategory]:
        """基于关键词的降级路由方案"""
        scores = {}
        question_lower = question.lower()

        for cat, info in self.category_patterns.items():
            score = sum(1 for keyword in info["keywords"] if keyword in question_lower)
            if score > 0:
                scores[cat] = score

        # 按分数排序，取前N个
        sorted_cats = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        selected = [cat for cat, score in sorted_cats[:max_categories]]

        # 如果没有匹配，返回默认的
        if not selected:
            selected = [
                DocumentCategory.TECHNICAL_REPORTS,
                DocumentCategory.CBTC_STANDARDS,
                DocumentCategory.INTEROP_STANDARDS,
            ]

        print(f"📍 (降级方案) 选择的文档库: {[cat.value for cat in selected]}")
        return selected
