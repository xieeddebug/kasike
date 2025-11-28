#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   table_aware_processor.py
@Time    :   2025/11/28
@Desc    :   表格感知的上下文处理器
             解决PDF表格提取后格式混乱的问题
"""

import re
from typing import List, Dict, Tuple, Optional


class TableAwareProcessor:
    """表格感知的上下文处理器"""

    def __init__(self):
        # 常见的数值类关键词
        self.numeric_keywords = [
            "金额",
            "数量",
            "里程",
            "占比",
            "百分比",
            "比例",
            "多少",
            "几",
            "多大",
            "多长",
            "多远",
        ]

        # 表头关键词
        self.header_keywords = [
            "序号",
            "企业名称",
            "公司名称",
            "中标企业",
            "制造企业",
            "中标金额",
            "中标数量",
            "中标辆数",
            "市场占比",
            "份额",
        ]

        # 公司名称的常见后缀
        self.company_suffixes = [
            "股份有限公司",
            "有限公司",
            "有限责任公司",
            "集团",
            "公司",
            "企业",
        ]

    def is_numeric_query(self, query: str) -> bool:
        """判断是否是数值类查询"""
        # 包含数值关键词
        if any(kw in query for kw in self.numeric_keywords):
            return True
        # 包含年份 + 公司名
        if re.search(r"\d{4}年", query) and any(
            s in query for s in self.company_suffixes
        ):
            return True
        return False

    def extract_entity_from_query(self, query: str) -> Optional[str]:
        """从查询中提取实体（如公司名称）"""
        # 匹配公司名称
        patterns = [
            r"([^，,。\s]+(?:股份有限公司|有限公司|有限责任公司|集团公司))",
            r"([^，,。\s]+公司)",
        ]

        for pattern in patterns:
            match = re.search(pattern, query)
            if match:
                return match.group(1)

        return None

    def extract_year_from_query(self, query: str) -> Optional[str]:
        """从查询中提取年份"""
        match = re.search(r"(\d{4})年", query)
        if match:
            return match.group(1)
        return None

    def find_entity_data_in_context(
        self, contexts: List[str], entity: str, year: Optional[str] = None
    ) -> List[Dict]:
        """
        在上下文中查找实体相关的数据

        Args:
            contexts: 上下文列表
            entity: 要查找的实体（如公司名称）
            year: 可选的年份过滤

        Returns:
            找到的数据列表
        """
        results = []

        # 简化实体名称用于模糊匹配
        entity_keywords = self._simplify_entity(entity)

        for ctx_idx, context in enumerate(contexts):
            lines = context.split("\n")

            for line_idx, line in enumerate(lines):
                # 检查是否包含实体
                if not self._line_contains_entity(line, entity_keywords):
                    continue

                # 检查年份（如果指定）
                if year and year not in context:
                    continue

                # 提取该行及周围的数字
                data = self._extract_line_data(lines, line_idx, context)
                if data:
                    data["context_index"] = ctx_idx
                    data["line_index"] = line_idx
                    results.append(data)

        return results

    def _simplify_entity(self, entity: str) -> List[str]:
        """简化实体名称，生成多个匹配关键词"""
        keywords = [entity]

        # 去除常见后缀
        simplified = entity
        for suffix in self.company_suffixes:
            simplified = simplified.replace(suffix, "")

        if simplified and simplified != entity:
            keywords.append(simplified)

        # 提取核心词（如"株洲中车时代电气"）
        # 对于长公司名，取前几个主要词
        if len(simplified) > 4:
            keywords.append(simplified[:6])  # 取前6个字符

        return keywords

    def _line_contains_entity(self, line: str, keywords: List[str]) -> bool:
        """检查行是否包含实体关键词"""
        for kw in keywords:
            if kw in line:
                return True
        return False

    def _extract_line_data(
        self, lines: List[str], target_idx: int, full_context: str
    ) -> Optional[Dict]:
        """从行及其上下文中提取数据"""
        target_line = lines[target_idx]

        # 收集上下文行
        context_start = max(0, target_idx - 3)
        context_end = min(len(lines), target_idx + 4)
        context_lines = lines[context_start:context_end]

        # 提取目标行的数字
        line_numbers = re.findall(r"\d+\.?\d*", target_line)

        # 如果目标行数字不足，查看相邻行
        all_numbers = []
        for line in context_lines:
            nums = re.findall(r"\d+\.?\d*", line)
            all_numbers.extend(nums)

        # 过滤掉明显不是数据的数字（如年份、页码等）
        filtered_numbers = self._filter_meaningful_numbers(all_numbers)

        if not filtered_numbers and not line_numbers:
            return None

        # 尝试识别表头信息
        header_info = self._find_header_info(lines, target_idx)

        return {
            "line": target_line,
            "line_numbers": line_numbers,
            "context_numbers": filtered_numbers,
            "context_lines": context_lines,
            "header_info": header_info,
        }

    def _filter_meaningful_numbers(self, numbers: List[str]) -> List[str]:
        """过滤出有意义的数字（去除年份、页码等）"""
        result = []
        for num in numbers:
            try:
                val = float(num)
                # 过滤年份（2000-2030）
                if 2000 <= val <= 2030 and "." not in num:
                    continue
                # 过滤可能的序号（1-50的整数，除非是小数）
                if val <= 50 and "." not in num and val == int(val):
                    continue
                result.append(num)
            except ValueError:
                continue
        return result

    def _find_header_info(self, lines: List[str], target_idx: int) -> Optional[str]:
        """在目标行之前查找表头信息"""
        # 向前搜索表头
        for i in range(target_idx - 1, max(0, target_idx - 10), -1):
            line = lines[i]
            if any(kw in line for kw in self.header_keywords):
                return line
        return None

    def format_extracted_data(self, data: Dict, query: str) -> str:
        """将提取的数据格式化为易于理解的文本"""
        parts = []

        if data.get("header_info"):
            parts.append(f"表头信息: {data['header_info']}")

        parts.append(f"匹配行: {data['line']}")

        if data.get("line_numbers"):
            parts.append(f"行内数值: {', '.join(data['line_numbers'])}")

        if data.get("context_numbers"):
            parts.append(
                f"相关数值: {', '.join(data['context_numbers'][:5])}"
            )  # 只取前5个

        return "\n".join(parts)

    def enhance_context_for_query(
        self, contexts: List[str], query: str
    ) -> Tuple[List[str], Optional[str]]:
        """
        根据查询类型增强上下文

        Args:
            contexts: 原始上下文列表
            query: 用户查询

        Returns:
            (增强后的上下文列表, 提取的关键数据摘要)
        """
        # 判断是否是数值类查询
        if not self.is_numeric_query(query):
            return contexts, None

        # 提取实体和年份
        entity = self.extract_entity_from_query(query)
        year = self.extract_year_from_query(query)

        if not entity:
            return contexts, None

        print(
            f"🔍 表格感知处理: 查找实体 '{entity}'"
            + (f", 年份 '{year}'" if year else "")
        )

        # 在上下文中查找实体数据
        found_data = self.find_entity_data_in_context(contexts, entity, year)

        if not found_data:
            print(f"   ⚠️ 未在上下文中找到 '{entity}' 的相关数据")
            return contexts, None

        print(f"   ✅ 找到 {len(found_data)} 条相关数据")

        # 生成数据摘要
        summary_parts = [f"【数据提取摘要 - {entity}】"]
        for i, data in enumerate(found_data[:3]):  # 只取前3条
            summary_parts.append(f"\n匹配{i+1}:")
            summary_parts.append(self.format_extracted_data(data, query))

        summary = "\n".join(summary_parts)

        # 将摘要添加到上下文开头
        enhanced_contexts = [summary] + contexts

        return enhanced_contexts, summary


# 便捷函数
def process_contexts_for_table_data(
    contexts: List[str], query: str
) -> Tuple[List[str], Optional[str]]:
    """
    处理上下文，增强表格数据的识别

    Args:
        contexts: 检索到的上下文列表
        query: 用户查询

    Returns:
        (增强后的上下文, 提取的数据摘要)
    """
    processor = TableAwareProcessor()
    return processor.enhance_context_for_query(contexts, query)
