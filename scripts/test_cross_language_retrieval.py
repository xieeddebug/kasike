#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试跨语言检索功能
"""

import os
import sys

# 添加项目路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(project_root, "kasik"))
sys.path.insert(0, os.path.join(project_root, "utils"))

from qa_engine import QAEngine


def main():
    print("=" * 80)
    print("🧪 测试跨语言检索功能")
    print("=" * 80)

    # 初始化QA引擎
    print("\n🔧 初始化QA引擎...")
    qa = QAEngine()
    qa.initialize()  # 必须调用初始化

    # 测试问题
    query = "在UIC的报告里，根据国际能源署的分析，铁路的市场份额需要增长多少才能在本十年内实现《巴黎协定》的目标？"

    print("\n" + "=" * 80)
    print(f"📝 测试问题: {query}")
    print("=" * 80)

    # 执行问答
    print("\n🔍 执行检索和问答...")
    result = qa.answer_single_question(query, k=20)

    # 分析结果
    print("\n" + "=" * 80)
    print("📋 检索结果分析:")
    print("=" * 80)

    contexts = result.get("retrieved_contexts", [])
    found_answer = False

    for i, doc in enumerate(contexts[:5], 1):
        # 检查是否包含关键信息
        has_40 = "40%" in doc
        has_iea = "International Energy Agency" in doc or "IEA" in doc
        has_market_share = "market share" in doc

        status = "✅" if (has_40 or has_market_share) else "❌"
        print(f"\n{status} 结果 {i}:")
        print(f"   包含40%: {'是' if has_40 else '否'}")
        print(f"   包含IEA: {'是' if has_iea else '否'}")
        print(f"   包含market share: {'是' if has_market_share else '否'}")

        if has_40 and has_market_share:
            found_answer = True
            print("   🎯 找到包含答案的文档片段!")
            if "40%" in doc:
                start = doc.find("40%")
                context = doc[max(0, start - 100) : min(len(doc), start + 150)]
                print(f"   关键内容: ...{context}...")

    print("\n" + "=" * 80)
    print("📝 生成的答案:")
    print("=" * 80)
    print(result.get("answer", "无答案"))

    print("\n" + "=" * 80)
    if found_answer or "40%" in result.get("answer", ""):
        print("✅ 测试通过！跨语言检索成功找到答案")
    else:
        print("⚠️ 可能未找到完整答案，请检查检索参数")
    print("=" * 80)


if __name__ == "__main__":
    main()
