#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   text_cleaner.py
@Time    :   2025/11/18
@Desc    :   文本清理功能模块，防止特殊字符导致API错误
             V2增强：增加表格结构识别和重建功能
"""

import re
import unicodedata


def clean_table_structure(text):
    """
    尝试识别并重建PDF提取后损坏的表格结构

    Args:
        text (str): 原始文本

    Returns:
        str: 重建后的文本
    """
    if not text:
        return ""

    lines = text.split("\n")
    cleaned_lines = []

    # 用于识别表格行的模式
    # 表格行通常包含：序号 + 公司名称 + 多个数字
    table_row_pattern = re.compile(
        r"^(\d{1,2})\s+"  # 序号
        r"(.+?公司|.+?有限公司|.+?股份)"  # 公司名称
        r"(.*)$"  # 剩余内容（数字等）
    )

    # 识别表头行的关键词
    header_keywords = [
        "序号",
        "企业名称",
        "中标",
        "金额",
        "数量",
        "里程",
        "占比",
        "百分比",
        "市场",
    ]

    current_table_context = None

    for i, line in enumerate(lines):
        line = line.strip()
        if not line:
            cleaned_lines.append("")
            continue

        # 检测是否是表头行
        if any(kw in line for kw in header_keywords):
            current_table_context = line
            cleaned_lines.append(f"【表头】{line}")
            continue

        # 尝试匹配表格数据行
        match = table_row_pattern.match(line)
        if match:
            seq_num = match.group(1)
            company = match.group(2).strip()
            rest = match.group(3).strip()

            # 提取数字（可能是金额、数量、百分比等）
            numbers = re.findall(r"\d+\.?\d*", rest)

            if numbers:
                # 重新格式化为清晰的表格行
                formatted_line = (
                    f"【第{seq_num}行】{company} | 数值: {' | '.join(numbers)}"
                )
                cleaned_lines.append(formatted_line)
                continue

        # 检查是否是纯数字行（可能是表格数据的一部分）
        if re.match(r"^[\d\s.%]+$", line):
            # 这可能是表格数据行的数字部分
            numbers = re.findall(r"\d+\.?\d*", line)
            if numbers and len(cleaned_lines) > 0:
                # 尝试合并到前一行
                prev_line = cleaned_lines[-1]
                if "有限公司" in prev_line or "股份" in prev_line:
                    cleaned_lines[-1] = f"{prev_line} | 数值: {' | '.join(numbers)}"
                    continue

        cleaned_lines.append(line)

    return "\n".join(cleaned_lines)


def extract_company_data(text, company_name):
    """
    从文本中提取指定公司的相关数据

    Args:
        text (str): 文本内容
        company_name (str): 公司名称（可以是部分匹配）

    Returns:
        list: 找到的相关数据行
    """
    if not text or not company_name:
        return []

    results = []
    lines = text.split("\n")

    # 简化公司名称用于匹配
    company_keywords = company_name.replace("股份有限公司", "").replace("有限公司", "")

    for i, line in enumerate(lines):
        if company_keywords in line or company_name in line:
            # 收集当前行及上下文
            context_start = max(0, i - 2)
            context_end = min(len(lines), i + 3)
            context = "\n".join(lines[context_start:context_end])

            # 提取该行及相邻行的所有数字
            numbers = re.findall(r"\d+\.?\d*", context)

            results.append(
                {"line": line, "context": context, "numbers": numbers, "line_index": i}
            )

    return results


def clean_text_for_llm(text):
    """
    清理文本内容，防止特殊字符导致API错误

    Args:
        text (str): 原始文本

    Returns:
        str: 清理后的文本
    """
    if not text:
        return ""

    # 1. 处理unicode控制字符和零宽字符
    # 移除控制字符（除了换行和制表符）
    cleaned_text = "".join(
        char
        for char in text
        if unicodedata.category(char) not in ["Cc", "Cf", "Cs", "Co", "Cn"]
        or char in ["\n", "\t", " "]  # 保留换行、制表符和空格
    )

    # 额外移除零宽字符
    zero_width_chars = ["\u200b", "\u200c", "\u200d", "\ufeff", "\u200e", "\u200f"]
    for zw in zero_width_chars:
        cleaned_text = cleaned_text.replace(zw, "")

    # 2. 移除可能导致API拒绝的符号
    # 版权和商标符号可能导致某些API（如DeepSeek）返回400错误
    cleaned_text = (
        cleaned_text.replace("©", "(C)")  # 版权符号 → (C)
        .replace("®", "(R)")  # 注册商标 → (R)
        .replace("™", "(TM)")  # 商标符号 → (TM)
    )

    # 移除或替换可能触发API审查的IEEE标准文档格式
    # 1. 移除版权声明
    cleaned_text = re.sub(
        r"Copyright\s+\(C\)\s+\d{4}[^\n]*?reserved\.?",
        "",
        cleaned_text,
        flags=re.IGNORECASE,
    )

    # 2. 简化IEEE标准引用格式（避免完整的标准号+年份组合）
    # 将 "IEEE Std 1474.1(TM)-2025" 简化为 "IEEE 1474.1 standard"
    cleaned_text = re.sub(
        r"IEEE\s+Std\s+([\d.]+)\s*\(TM\)\s*-\s*\d{4}", r"IEEE \1 standard", cleaned_text
    )

    # 3. 移除标准文档的完整标题（过长易触发审查）
    cleaned_text = re.sub(
        r"IEEE\s+(Standard|Std)\s+for\s+[^.]{50,}",
        "IEEE Standard document",
        cleaned_text,
        flags=re.IGNORECASE,
    )

    # 3. 标准化unicode（转换不同的引号、破折号等）
    cleaned_text = (
        cleaned_text.replace('"', '"')  # 左双引号 → 普通双引号
        .replace('"', '"')  # 右双引号 → 普通双引号
        .replace("'", "'")  # 左单引号 → 普通单引号
        .replace("'", "'")  # 右单引号 → 普通单引号
        .replace("—", "-")  # em dash → dash
        .replace("–", "-")  # en dash → dash
        .replace("…", "...")  # 省略号
        .replace("═", "=")  # 双横线
        .replace("║", "|")  # 双竖线
        .replace("█", "#")  # 实心块
        .replace("•", "-")  # 项目符号
        .replace("→", "->")  # 箭头
        .replace("←", "<-")  # 箭头
        .replace("↑", "^")  # 上箭头
        .replace("↓", "v")  # 下箭头
    )

    # 4. 移除不可打印的ANSI转义字符
    cleaned_text = re.sub(r"\x1b\[[0-9;]*[mK]", "", cleaned_text)  # ANSI转义序列
    cleaned_text = re.sub(
        r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", cleaned_text
    )  # 其他控制字符（注意方括号构成字符类）

    # 5. 规范化空白字符（不要移除换行符，只移除多余空格）
    # 保留换行符用于分离不同的文档片段
    cleaned_text = re.sub(r"[ \t]+", " ", cleaned_text)  # 多余空格和制表符
    cleaned_text = re.sub(r"[\r\x0c]", "", cleaned_text)  # 回车和换页符
    cleaned_text = re.sub(r"\n\s*\n\s*\n+", "\n\n", cleaned_text)  # 多余的连续换行

    # 6. 清理PDF常见格式问题
    cleaned_text = re.sub(r"([a-z])([A-Z])", r"\1 \2", cleaned_text)  # 单词粘连
    cleaned_text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", cleaned_text)  # 连字号分行

    # 7. 限制每行长度防止溢出
    lines = cleaned_text.split("\n")
    wrapped_lines = []
    for line in lines:
        # 如果单行太长，进行软换行（但尽量保持自然）
        if len(line) > 200:
            # 在标点或合理位置断行
            segments = []
            while len(line) > 160:
                # 查找最近的标点位置
                break_pos = -1
                for i in range(140, 160):
                    if i < len(line) and line[i] in [",", ".", ";", ":", " ", ")", "]"]:
                        break_pos = i + 1
                        break
                if break_pos == -1:
                    break_pos = 150  # 如果没找到，硬切断
                segments.append(line[:break_pos])
                line = line[break_pos:].lstrip()
            segments.append(line)
            wrapped_lines.extend(segments)
        else:
            wrapped_lines.append(line)

    cleaned_text = "\n".join(wrapped_lines)

    # 8. 移除前后空白
    cleaned_text = cleaned_text.strip()

    # 9. 尝试重建表格结构（针对统计类文档）
    # 只对可能包含表格的内容进行处理
    if any(
        kw in cleaned_text for kw in ["中标", "企业", "公司", "金额", "数量", "市场"]
    ):
        cleaned_text = clean_table_structure(cleaned_text)

    return cleaned_text


def clean_documents_for_embedding(documents):
    """
    清理用于embedding的文档，更轻量级的清理

    Args:
        documents (List[str]): 文档列表

    Returns:
        List[str]: 清理后的文档列表
    """
    cleaned_docs = []
    for doc in documents:
        # 只进行基本的清理，保留更多信息用于embedding
        if not doc:
            cleaned_docs.append("")
            continue

        # 移除严重的问题字符，但保留大多数格式
        clean_doc = doc
        clean_doc = re.sub(
            r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", clean_doc
        )  # 控制字符（注意方括号构成字符类）
        clean_doc = re.sub(r"[ \t]+", " ", clean_doc)  # 多余空格
        clean_doc = re.sub(r"\n\s*\n\s*\n+", "\n\n", clean_doc)  # 多余连续换行
        clean_doc = clean_doc.strip()

        cleaned_docs.append(clean_doc)

    return cleaned_docs
