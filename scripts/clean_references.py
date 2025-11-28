#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
清理答案中的参考文献部分
"""

import json
import re
import sys


def clean_answer(answer: str) -> str:
    """
    清理答案中的参考文献引用

    Args:
        answer: 原始答案

    Returns:
        清理后的答案
    """
    if not answer:
        return answer

    # 要删除的模式
    patterns = [
        # 文档片段引用
        r"[（(]?文档片段\d+[）)]?",
        r"[（(]?片段\d+[）)]?",
        # 注释引用
        r"[（(]?注[:：].*?[）)]",
        # 来源引用
        r"[（(]?来源[:：].*?[）)]",
        r"[（(]?出处[:：].*?[）)]",
        r"[（(]?参考[:：].*?[）)]",
        r"[（(]?参见[:：].*?[）)]",
        # 具体数据来源
        r"具体数据来源如下[:：]?",
        r"数据来源[:：]?.*?。",
        # **文档片段X**格式
        r"\*\*文档片段\d+\*\*",
        r"\*\*片段\d+\*\*",
        # 和/与连接的文档片段
        r"[和与、,，]?\s*文档片段\d+",
        # 原文/文档表述
        r"原文.*?表述[如为是]?[:：]?",
        # 清理多余的标点
        r"[，,]\s*[，,]",
        r"[。.]\s*[。.]",
    ]

    cleaned = answer

    for pattern in patterns:
        cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)

    # 清理多余的空格和换行
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    cleaned = re.sub(r"  +", " ", cleaned)
    cleaned = cleaned.strip()

    return cleaned


def process_file(input_path: str, output_path: str = None):
    """
    处理JSON文件

    Args:
        input_path: 输入文件路径
        output_path: 输出文件路径（默认覆盖原文件）
    """
    if output_path is None:
        output_path = input_path

    print(f"📂 读取文件: {input_path}")

    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 处理每个答案
    items = data.get("items", [])
    cleaned_count = 0

    for item in items:
        if "answer" in item:
            original = item["answer"]
            cleaned = clean_answer(original)
            if cleaned != original:
                item["answer"] = cleaned
                cleaned_count += 1

    print(f"✅ 清理了 {cleaned_count} 个答案")

    # 保存
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"💾 保存到: {output_path}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python clean_references.py <输入文件> [输出文件]")
        sys.exit(1)

    input_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else None

    process_file(input_file, output_file)

