#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   confidence_scorer.py
@Time    :   2025/11/27
@Desc    :   答案置信度评估器
            - 评估答案与文档的一致性
            - 判断答案是否有足够的证据支撑
"""

import re
from typing import Dict, List, Tuple, Optional


class ConfidenceScorer:
    """答案置信度评估器"""

    def __init__(self):
        """初始化评估器"""
        # 高置信度指标词
        self.high_confidence_patterns = [
            r"根据.*文档",
            r"文档.*明确.*指出",
            r"原文.*表述",
            r"数据.*显示",
            r"标准.*规定",
            r"\d+\.?\d*\s*(米|km|%|万|亿|元|年|月|日|秒|分钟|小时)",  # 具体数值
            r"(GB/T|IEEE|SUBSET|EN)\s*\d+",  # 标准编号
        ]

        # 低置信度指标词
        self.low_confidence_patterns = [
            r"可能",
            r"大概",
            r"也许",
            r"推测",
            r"猜测",
            r"不确定",
            r"无法确定",
            r"文档.*未.*提及",
            r"没有.*相关.*信息",
            r"无法.*找到",
        ]

        # 关键信息类型权重
        self.info_type_weights = {
            "数值": 1.0,  # 具体数字
            "日期": 0.9,  # 日期时间
            "标准": 0.95,  # 标准编号
            "术语": 0.8,  # 专业术语
            "引用": 0.85,  # 直接引用
        }

    def _extract_numbers(self, text: str) -> List[str]:
        """提取文本中的数值"""
        pattern = r"\d+\.?\d*\s*(%|万|亿|元|米|km|m|秒|分钟|小时|天|年|月|日)?"
        return re.findall(pattern, text)

    def _extract_standards(self, text: str) -> List[str]:
        """提取标准编号"""
        pattern = r"(GB/T\s*\d+[\.\-]?\d*|IEEE\s*\d+[\.\-]?\d*|SUBSET-\d+|EN\s*\d+)"
        return re.findall(pattern, text, re.IGNORECASE)

    def _check_answer_in_context(self, answer: str, contexts: List[str]) -> float:
        """检查答案中的关键信息是否在上下文中出现"""
        combined_context = " ".join(contexts).lower()

        # 提取答案中的数值
        answer_numbers = self._extract_numbers(answer)
        answer_standards = self._extract_standards(answer)

        if not answer_numbers and not answer_standards:
            return 0.5  # 没有可验证的具体信息

        matched = 0
        total = len(answer_numbers) + len(answer_standards)

        # 检查数值是否在上下文中
        for num in answer_numbers:
            if num and num[0] in combined_context:
                matched += 1

        # 检查标准编号是否在上下文中
        for std in answer_standards:
            if std.lower() in combined_context:
                matched += 1

        return matched / total if total > 0 else 0.5

    def _analyze_language_confidence(self, answer: str) -> float:
        """分析答案语言的置信度"""
        score = 0.5  # 基础分

        # 检查高置信度模式
        for pattern in self.high_confidence_patterns:
            if re.search(pattern, answer):
                score += 0.1

        # 检查低置信度模式
        for pattern in self.low_confidence_patterns:
            if re.search(pattern, answer):
                score -= 0.15

        return max(0.0, min(1.0, score))

    def _calculate_answer_completeness(self, question: str, answer: str) -> float:
        """计算答案完整性"""
        # 检查答案长度
        if len(answer) < 20:
            return 0.2
        if len(answer) < 50:
            return 0.4

        # 检查是否回答了问题的关键点
        question_keywords = set(re.findall(r"[\u4e00-\u9fa5]+", question))
        answer_keywords = set(re.findall(r"[\u4e00-\u9fa5]+", answer))

        if not question_keywords:
            return 0.5

        overlap = len(question_keywords & answer_keywords)
        coverage = overlap / len(question_keywords)

        return min(1.0, coverage + 0.3)

    def score(self, question: str, answer: str, contexts: List[str]) -> Dict:
        """
        评估答案置信度

        Args:
            question: 问题
            answer: 答案
            contexts: 检索到的上下文

        Returns:
            {
                "confidence_score": float (0-1),
                "confidence_level": str (高/中/低),
                "details": {
                    "evidence_score": float,
                    "language_score": float,
                    "completeness_score": float,
                },
                "warnings": List[str]
            }
        """
        # 1. 证据支撑度
        evidence_score = self._check_answer_in_context(answer, contexts)

        # 2. 语言置信度
        language_score = self._analyze_language_confidence(answer)

        # 3. 答案完整性
        completeness_score = self._calculate_answer_completeness(question, answer)

        # 综合评分（加权平均）
        weights = {"evidence": 0.5, "language": 0.3, "completeness": 0.2}
        final_score = (
            evidence_score * weights["evidence"]
            + language_score * weights["language"]
            + completeness_score * weights["completeness"]
        )

        # 确定置信等级
        if final_score >= 0.7:
            level = "高"
        elif final_score >= 0.4:
            level = "中"
        else:
            level = "低"

        # 生成警告
        warnings = []
        if evidence_score < 0.3:
            warnings.append("答案中的关键数据在文档中未找到直接证据")
        if language_score < 0.4:
            warnings.append("答案语言存在不确定性表述")
        if completeness_score < 0.4:
            warnings.append("答案可能不够完整")
        if len(contexts) < 3:
            warnings.append("检索到的相关文档较少")

        return {
            "confidence_score": round(final_score, 2),
            "confidence_level": level,
            "details": {
                "evidence_score": round(evidence_score, 2),
                "language_score": round(language_score, 2),
                "completeness_score": round(completeness_score, 2),
            },
            "warnings": warnings,
        }

    def format_confidence_report(self, score_result: Dict) -> str:
        """格式化置信度报告"""
        level_emoji = {"高": "🟢", "中": "🟡", "低": "🔴"}

        report = f"""
📊 置信度评估
━━━━━━━━━━━━━━━━━━━━
置信度: {level_emoji.get(score_result['confidence_level'], '⚪')} {score_result['confidence_level']} ({score_result['confidence_score']:.0%})

详细分数:
  • 证据支撑: {score_result['details']['evidence_score']:.0%}
  • 语言确定性: {score_result['details']['language_score']:.0%}
  • 答案完整性: {score_result['details']['completeness_score']:.0%}
"""

        if score_result["warnings"]:
            report += "\n⚠️ 警告:\n"
            for w in score_result["warnings"]:
                report += f"  • {w}\n"

        return report


class LLMConfidenceScorer:
    """使用LLM进行置信度评估（更准确但更慢）"""

    def __init__(self, llm_client):
        """
        初始化LLM评估器

        Args:
            llm_client: LLM客户端
        """
        self.llm_client = llm_client

        self.score_prompt = """请评估以下答案的置信度。

问题：{question}

答案：{answer}

参考文档片段：
{context}

请从以下维度评估（每个维度1-5分）：
1. 证据充分性：答案是否有文档中的明确证据支持
2. 准确性：答案中的数据、事实是否与文档一致
3. 完整性：答案是否完整回答了问题

请按以下格式输出：
证据充分性：X分
准确性：X分
完整性：X分
总体评价：高/中/低
简要说明：（一句话说明评估理由）"""

    def score(self, question: str, answer: str, contexts: List[str]) -> Dict:
        """使用LLM评估置信度"""
        try:
            context_text = "\n\n".join(contexts[:5])  # 只用前5个
            prompt = self.score_prompt.format(
                question=question, answer=answer, context=context_text[:3000]
            )

            response = self.llm_client.chat(prompt, [], "")

            # 解析响应
            return self._parse_response(response)

        except Exception as e:
            print(f"⚠️ LLM置信度评估失败: {e}")
            # 回退到规则方法
            basic_scorer = ConfidenceScorer()
            return basic_scorer.score(question, answer, contexts)

    def _parse_response(self, response: str) -> Dict:
        """解析LLM响应"""
        result = {
            "confidence_score": 0.5,
            "confidence_level": "中",
            "details": {},
            "warnings": [],
            "llm_explanation": "",
        }

        # 提取分数
        evidence_match = re.search(r"证据充分性[：:]\s*(\d)", response)
        accuracy_match = re.search(r"准确性[：:]\s*(\d)", response)
        completeness_match = re.search(r"完整性[：:]\s*(\d)", response)
        level_match = re.search(r"总体评价[：:]\s*(高|中|低)", response)
        explanation_match = re.search(r"简要说明[：:]\s*(.+)", response)

        scores = []
        if evidence_match:
            result["details"]["evidence"] = int(evidence_match.group(1))
            scores.append(int(evidence_match.group(1)))
        if accuracy_match:
            result["details"]["accuracy"] = int(accuracy_match.group(1))
            scores.append(int(accuracy_match.group(1)))
        if completeness_match:
            result["details"]["completeness"] = int(completeness_match.group(1))
            scores.append(int(completeness_match.group(1)))

        if scores:
            result["confidence_score"] = sum(scores) / (len(scores) * 5)

        if level_match:
            result["confidence_level"] = level_match.group(1)

        if explanation_match:
            result["llm_explanation"] = explanation_match.group(1).strip()

        return result


# 便捷函数
def evaluate_confidence(question: str, answer: str, contexts: List[str]) -> Dict:
    """评估答案置信度"""
    scorer = ConfidenceScorer()
    return scorer.score(question, answer, contexts)


def print_confidence_report(question: str, answer: str, contexts: List[str]):
    """打印置信度报告"""
    scorer = ConfidenceScorer()
    result = scorer.score(question, answer, contexts)
    print(scorer.format_confidence_report(result))
    return result
